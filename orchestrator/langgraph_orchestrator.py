"""
Module: langgraph_orchestrator
Purpose: Implement stateful multi-agent workflow orchestration with directed graph execution model
Responsibilities: Agent lifecycle management, task decomposition, state persistence, workflow execution, error recovery
Key Dependencies: langgraph>=0.2.0, langchain>=0.3.0, asyncio, redis, prometheus_client
Interfaces: LangGraphOrchestrator class exposing execute_workflow(), register_agent(), get_state() methods
Invariants: Workflow graphs must be acyclic, state transitions must be atomic, agent failures must not cascade
Assumptions: Redis available for state management, agents implement standardized communication protocol
Known Limitations: Maximum 100 concurrent workflows, 50 agents per workflow, 10MB state size limit
"""

import asyncio
import json
import logging
import time
import uuid
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Callable, Union, Tuple
from enum import Enum
from dataclasses import dataclass, asdict
import redis.asyncio as redis
from prometheus_client import Counter, Histogram, Gauge, CollectorRegistry

# LangGraph and LangChain imports
try:
    from langgraph.graph import StateGraph, START, END
    from langgraph.checkpoint.redis import RedisSaver
    from langgraph.prebuilt import ToolNode
    from langchain_core.messages import BaseMessage, HumanMessage, AIMessage
    from langchain_core.runnables import RunnableConfig
except ImportError as e:
    logging.error(f"Required dependencies not available: {e}")
    raise ImportError("Install langgraph>=0.2.0, langchain>=0.3.0")


class WorkflowStatus(Enum):
    """Workflow execution status enumeration"""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    PAUSED = "paused"


class AgentStatus(Enum):
    """Agent status enumeration"""
    ACTIVE = "active"
    BUSY = "busy"
    FAILED = "failed"
    OFFLINE = "offline"


@dataclass
class AgentCapability:
    """Agent capability definition"""
    name: str
    description: str
    input_schema: Dict[str, Any]
    output_schema: Dict[str, Any]
    resource_requirements: Dict[str, Any]
    timeout_seconds: int = 300


@dataclass
class WorkflowNode:
    """Workflow graph node definition"""
    id: str
    agent_id: str
    capability: str
    input_mapping: Dict[str, str]
    output_mapping: Dict[str, str]
    conditions: List[str]
    retry_config: Dict[str, Any]


@dataclass
class WorkflowEdge:
    """Workflow graph edge definition"""
    source: str
    target: str
    condition: Optional[str] = None
    weight: float = 1.0


@dataclass
class WorkflowState:
    """Workflow execution state"""
    workflow_id: str
    status: WorkflowStatus
    current_node: Optional[str]
    variables: Dict[str, Any]
    execution_trace: List[Dict[str, Any]]
    created_at: datetime
    updated_at: datetime
    metadata: Dict[str, Any]


@dataclass
class AgentRegistration:
    """Agent registration information"""
    agent_id: str
    capabilities: List[AgentCapability]
    endpoint: str
    health_check_url: str
    status: AgentStatus
    last_heartbeat: datetime
    resource_usage: Dict[str, float]
    version: str


class WorkflowGraph:
    """Workflow graph construction and validation"""

    def __init__(self):
        self.nodes: Dict[str, WorkflowNode] = {}
        self.edges: List[WorkflowEdge] = []
        self.start_nodes: List[str] = []
        self.end_nodes: List[str] = []

    def add_node(self, node: WorkflowNode) -> None:
        """Add node to workflow graph"""
        if node.id in self.nodes:
            raise ValueError(f"Node {node.id} already exists")
        self.nodes[node.id] = node

    def add_edge(self, edge: WorkflowEdge) -> None:
        """Add edge to workflow graph"""
        if edge.source not in self.nodes or edge.target not in self.nodes:
            raise ValueError(f"Invalid edge: {edge.source} -> {edge.target}")
        self.edges.append(edge)

    def validate_acyclic(self) -> bool:
        """Validate graph is acyclic using DFS"""
        visited = set()
        rec_stack = set()

        def has_cycle(node: str) -> bool:
            visited.add(node)
            rec_stack.add(node)

            for edge in self.edges:
                if edge.source == node:
                    if edge.target not in visited:
                        if has_cycle(edge.target):
                            return True
                    elif edge.target in rec_stack:
                        return True

            rec_stack.remove(node)
            return False

        for node_id in self.nodes:
            if node_id not in visited:
                if has_cycle(node_id):
                    return False
        return True

    def get_next_nodes(self, current_node: str, state: Dict[str, Any]) -> List[str]:
        """Get next executable nodes based on conditions"""
        next_nodes = []
        for edge in self.edges:
            if edge.source == current_node:
                if not edge.condition or self._evaluate_condition(edge.condition, state):
                    next_nodes.append(edge.target)
        return next_nodes

    def _evaluate_condition(self, condition: str, state: Dict[str, Any]) -> bool:
        """Safely evaluate edge condition"""
        try:
            # Simple condition evaluation - in production, use a proper expression evaluator
            return eval(condition, {"__builtins__": {}}, state)
        except Exception:
            return False


class AgentRegistry:
    """Agent registration and discovery service"""

    def __init__(self, redis_client: redis.Redis):
        self.redis = redis_client
        self.agents: Dict[str, AgentRegistration] = {}
        self.capability_index: Dict[str, List[str]] = {}
        self.health_check_interval = 30  # seconds

    async def register_agent(self, agent: AgentRegistration) -> None:
        """Register new agent with capabilities"""
        self.agents[agent.agent_id] = agent

        # Index capabilities
        for capability in agent.capabilities:
            if capability.name not in self.capability_index:
                self.capability_index[capability.name] = []
            self.capability_index[capability.name].append(agent.agent_id)

        # Store in Redis for persistence
        await self.redis.hset(
            "agents",
            agent.agent_id,
            json.dumps(asdict(agent), default=str)
        )

        logging.info(f"Registered agent {agent.agent_id} with {len(agent.capabilities)} capabilities")

    async def discover_agents(self, capability: str) -> List[AgentRegistration]:
        """Discover agents by capability"""
        agent_ids = self.capability_index.get(capability, [])
        return [self.agents[agent_id] for agent_id in agent_ids
                if self.agents[agent_id].status == AgentStatus.ACTIVE]

    async def health_check_agents(self) -> None:
        """Perform health checks on registered agents"""
        tasks = []
        for agent in self.agents.values():
            tasks.append(self._check_agent_health(agent))

        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)

    async def _check_agent_health(self, agent: AgentRegistration) -> None:
        """Check individual agent health"""
        try:
            import aiohttp
            timeout = aiohttp.ClientTimeout(total=5)
            async with aiohttp.ClientSession(timeout=timeout) as session:
                async with session.get(agent.health_check_url) as response:
                    if response.status == 200:
                        agent.status = AgentStatus.ACTIVE
                        agent.last_heartbeat = datetime.utcnow()
                    else:
                        agent.status = AgentStatus.FAILED
        except Exception as e:
            logging.warning(f"Health check failed for agent {agent.agent_id}: {e}")
            agent.status = AgentStatus.FAILED


class StateManager:
    """Distributed state management with Redis"""

    def __init__(self, redis_client: redis.Redis):
        self.redis = redis_client
        self.snapshot_interval = 60  # seconds
        self.max_state_size = 10 * 1024 * 1024  # 10MB

    async def save_state(self, workflow_id: str, state: WorkflowState) -> None:
        """Save workflow state atomically"""
        state_data = json.dumps(asdict(state), default=str)

        if len(state_data) > self.max_state_size:
            raise ValueError(f"State size exceeds limit: {len(state_data)} bytes")

        # Atomic save with expiration
        await self.redis.setex(
            f"workflow_state:{workflow_id}",
            3600,  # 1 hour TTL
            state_data
        )

        # Add to execution log
        await self.redis.lpush(
            f"workflow_log:{workflow_id}",
            json.dumps({
                "timestamp": datetime.utcnow().isoformat(),
                "status": state.status.value,
                "node": state.current_node
            })
        )

    async def load_state(self, workflow_id: str) -> Optional[WorkflowState]:
        """Load workflow state"""
        state_data = await self.redis.get(f"workflow_state:{workflow_id}")
        if not state_data:
            return None

        state_dict = json.loads(state_data)
        # Convert string timestamps back to datetime
        state_dict['created_at'] = datetime.fromisoformat(state_dict['created_at'])
        state_dict['updated_at'] = datetime.fromisoformat(state_dict['updated_at'])
        state_dict['status'] = WorkflowStatus(state_dict['status'])

        return WorkflowState(**state_dict)

    async def create_snapshot(self, workflow_id: str) -> str:
        """Create state snapshot for time-travel debugging"""
        state = await self.load_state(workflow_id)
        if not state:
            raise ValueError(f"Workflow {workflow_id} not found")

        snapshot_id = str(uuid.uuid4())
        await self.redis.setex(
            f"workflow_snapshot:{workflow_id}:{snapshot_id}",
            86400,  # 24 hour TTL for snapshots
            json.dumps(asdict(state), default=str)
        )

        return snapshot_id

    async def rollback_to_snapshot(self, workflow_id: str, snapshot_id: str) -> None:
        """Rollback workflow to previous snapshot"""
        snapshot_data = await self.redis.get(f"workflow_snapshot:{workflow_id}:{snapshot_id}")
        if not snapshot_data:
            raise ValueError(f"Snapshot {snapshot_id} not found")

        # Restore state from snapshot
        await self.redis.set(f"workflow_state:{workflow_id}", snapshot_data)


class ExecutionEngine:
    """Asynchronous workflow execution engine"""

    def __init__(self, agent_registry: AgentRegistry, state_manager: StateManager):
        self.agent_registry = agent_registry
        self.state_manager = state_manager
        self.max_parallel_nodes = 10
        self.node_timeout = 300  # seconds

        # Metrics
        self.registry = CollectorRegistry()
        self.workflow_counter = Counter(
            'workflows_total', 'Total workflows executed',
            ['status'], registry=self.registry
        )
        self.execution_time = Histogram(
            'workflow_execution_seconds', 'Workflow execution time',
            registry=self.registry
        )
        self.active_workflows = Gauge(
            'active_workflows', 'Currently active workflows',
            registry=self.registry
        )

    async def execute_workflow(self, graph: WorkflowGraph, initial_state: Dict[str, Any]) -> str:
        """Execute workflow with saga pattern for error recovery"""
        workflow_id = str(uuid.uuid4())

        # Initialize workflow state
        state = WorkflowState(
            workflow_id=workflow_id,
            status=WorkflowStatus.RUNNING,
            current_node=None,
            variables=initial_state.copy(),
            execution_trace=[],
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
            metadata={}
        )

        await self.state_manager.save_state(workflow_id, state)
        self.active_workflows.inc()

        try:
            start_time = time.time()

            # Execute workflow nodes
            await self._execute_graph(graph, state)

            # Record metrics
            execution_time = time.time() - start_time
            self.execution_time.observe(execution_time)
            self.workflow_counter.labels(status='completed').inc()

            logging.info(f"Workflow {workflow_id} completed in {execution_time:.2f}s")
            return workflow_id

        except Exception as e:
            logging.error(f"Workflow {workflow_id} failed: {e}")
            state.status = WorkflowStatus.FAILED
            await self.state_manager.save_state(workflow_id, state)
            self.workflow_counter.labels(status='failed').inc()
            raise
        finally:
            self.active_workflows.dec()

    async def _execute_graph(self, graph: WorkflowGraph, state: WorkflowState) -> None:
        """Execute workflow graph with parallel node execution"""
        current_nodes = graph.start_nodes.copy()
        executed_nodes = set()

        while current_nodes:
            # Execute nodes in parallel with semaphore
            semaphore = asyncio.Semaphore(self.max_parallel_nodes)
            tasks = []

            for node_id in current_nodes:
                if node_id not in executed_nodes:
                    task = self._execute_node_with_semaphore(
                        semaphore, graph.nodes[node_id], state
                    )
                    tasks.append((node_id, task))

            if not tasks:
                break

            # Wait for all nodes to complete
            results = await asyncio.gather(
                *[task for _, task in tasks],
                return_exceptions=True
            )

            # Process results and determine next nodes
            next_nodes = set()
            for i, (node_id, _) in enumerate(tasks):
                result = results[i]
                executed_nodes.add(node_id)

                if isinstance(result, Exception):
                    # Handle node failure with compensation
                    await self._handle_node_failure(node_id, result, state)
                else:
                    # Update state with node output
                    state.variables.update(result)
                    state.execution_trace.append({
                        "node_id": node_id,
                        "timestamp": datetime.utcnow().isoformat(),
                        "output": result
                    })

                    # Get next nodes
                    next_nodes.update(graph.get_next_nodes(node_id, state.variables))

            current_nodes = list(next_nodes - executed_nodes)

            # Update state
            state.updated_at = datetime.utcnow()
            await self.state_manager.save_state(state.workflow_id, state)

        state.status = WorkflowStatus.COMPLETED
        await self.state_manager.save_state(state.workflow_id, state)

    async def _execute_node_with_semaphore(
        self,
        semaphore: asyncio.Semaphore,
        node: WorkflowNode,
        state: WorkflowState
    ) -> Dict[str, Any]:
        """Execute single node with resource limits"""
        async with semaphore:
            return await self._execute_node(node, state)

    async def _execute_node(self, node: WorkflowNode, state: WorkflowState) -> Dict[str, Any]:
        """Execute individual workflow node"""
        # Discover agents with required capability
        agents = await self.agent_registry.discover_agents(node.capability)
        if not agents:
            raise RuntimeError(f"No agents available for capability: {node.capability}")

        # Select best agent (simple round-robin for now)
        agent = agents[0]

        # Prepare input based on mapping
        node_input = {}
        for output_key, input_key in node.input_mapping.items():
            if input_key in state.variables:
                node_input[output_key] = state.variables[input_key]

        # Execute with timeout
        try:
            result = await asyncio.wait_for(
                self._call_agent(agent, node.capability, node_input),
                timeout=node.retry_config.get('timeout', self.node_timeout)
            )

            # Apply output mapping
            mapped_output = {}
            for agent_key, state_key in node.output_mapping.items():
                if agent_key in result:
                    mapped_output[state_key] = result[agent_key]

            return mapped_output

        except asyncio.TimeoutError:
            raise RuntimeError(f"Node {node.id} execution timeout")

    async def _call_agent(
        self,
        agent: AgentRegistration,
        capability: str,
        input_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Call agent with capability and input data"""
        # This would integrate with actual agent communication protocol
        # For now, simulate agent execution
        await asyncio.sleep(0.1)  # Simulate processing time

        return {
            "result": f"Processed by {agent.agent_id}",
            "capability": capability,
            "input_size": len(str(input_data))
        }

    async def _handle_node_failure(
        self,
        node_id: str,
        error: Exception,
        state: WorkflowState
    ) -> None:
        """Handle node failure with compensating actions"""
        logging.error(f"Node {node_id} failed: {error}")

        # Add failure to execution trace
        state.execution_trace.append({
            "node_id": node_id,
            "timestamp": datetime.utcnow().isoformat(),
            "error": str(error),
            "type": "failure"
        })

        # Implement compensation logic here
        # For now, just fail the workflow
        state.status = WorkflowStatus.FAILED
        raise error


class LangGraphOrchestrator:
    """Main orchestrator class integrating all components"""

    def __init__(self, redis_url: str = "redis://localhost:6379"):
        self.redis_client = redis.from_url(redis_url)
        self.agent_registry = AgentRegistry(self.redis_client)
        self.state_manager = StateManager(self.redis_client)
        self.execution_engine = ExecutionEngine(self.agent_registry, self.state_manager)
        self.workflows: Dict[str, WorkflowGraph] = {}

        # Background tasks
        self._health_check_task: Optional[asyncio.Task] = None
        self._snapshot_task: Optional[asyncio.Task] = None

    async def start(self) -> None:
        """Start orchestrator services"""
        # Start background health checks
        self._health_check_task = asyncio.create_task(self._periodic_health_checks())

        # Start periodic snapshots
        self._snapshot_task = asyncio.create_task(self._periodic_snapshots())

        logging.info("LangGraph Orchestrator started")

    async def stop(self) -> None:
        """Stop orchestrator services"""
        if self._health_check_task:
            self._health_check_task.cancel()
        if self._snapshot_task:
            self._snapshot_task.cancel()

        await self.redis_client.close()
        logging.info("LangGraph Orchestrator stopped")

    async def register_agent(self, agent: AgentRegistration) -> None:
        """Register agent with orchestrator"""
        await self.agent_registry.register_agent(agent)

    async def create_workflow(self, workflow_id: str) -> WorkflowGraph:
        """Create new workflow graph"""
        if workflow_id in self.workflows:
            raise ValueError(f"Workflow {workflow_id} already exists")

        graph = WorkflowGraph()
        self.workflows[workflow_id] = graph
        return graph

    async def execute_workflow(
        self,
        workflow_id: str,
        initial_state: Dict[str, Any]
    ) -> str:
        """Execute registered workflow"""
        if workflow_id not in self.workflows:
            raise ValueError(f"Workflow {workflow_id} not found")

        graph = self.workflows[workflow_id]

        # Validate graph before execution
        if not graph.validate_acyclic():
            raise ValueError(f"Workflow {workflow_id} contains cycles")

        return await self.execution_engine.execute_workflow(graph, initial_state)

    async def get_state(self, workflow_id: str) -> Optional[WorkflowState]:
        """Get current workflow state"""
        return await self.state_manager.load_state(workflow_id)

    async def pause_workflow(self, workflow_id: str) -> None:
        """Pause workflow execution"""
        state = await self.state_manager.load_state(workflow_id)
        if state and state.status == WorkflowStatus.RUNNING:
            state.status = WorkflowStatus.PAUSED
            await self.state_manager.save_state(workflow_id, state)

    async def resume_workflow(self, workflow_id: str) -> None:
        """Resume paused workflow"""
        state = await self.state_manager.load_state(workflow_id)
        if state and state.status == WorkflowStatus.PAUSED:
            state.status = WorkflowStatus.RUNNING
            await self.state_manager.save_state(workflow_id, state)
            # Re-execute from current position
            # Implementation would continue from current_node

    async def cancel_workflow(self, workflow_id: str) -> None:
        """Cancel running workflow"""
        state = await self.state_manager.load_state(workflow_id)
        if state and state.status in [WorkflowStatus.RUNNING, WorkflowStatus.PAUSED]:
            state.status = WorkflowStatus.CANCELLED
            await self.state_manager.save_state(workflow_id, state)

    async def _periodic_health_checks(self) -> None:
        """Background task for agent health checks"""
        while True:
            try:
                await self.agent_registry.health_check_agents()
                await asyncio.sleep(30)
            except asyncio.CancelledError:
                break
            except Exception as e:
                logging.error(f"Health check error: {e}")
                await asyncio.sleep(30)

    async def _periodic_snapshots(self) -> None:
        """Background task for state snapshots"""
        while True:
            try:
                # Create snapshots for active workflows
                active_workflows = await self.redis_client.keys("workflow_state:*")
                for workflow_key in active_workflows:
                    workflow_id = workflow_key.decode().split(":")[-1]
                    await self.state_manager.create_snapshot(workflow_id)

                await asyncio.sleep(300)  # 5 minutes
            except asyncio.CancelledError:
                break
            except Exception as e:
                logging.error(f"Snapshot error: {e}")
                await asyncio.sleep(300)


# Example usage and testing
async def example_usage():
    """Example usage of LangGraph Orchestrator"""

    # Initialize orchestrator
    orchestrator = LangGraphOrchestrator()
    await orchestrator.start()

    try:
        # Register a test agent
        test_agent = AgentRegistration(
            agent_id="test_agent_1",
            capabilities=[
                AgentCapability(
                    name="text_analysis",
                    description="Analyze text content",
                    input_schema={"text": "string"},
                    output_schema={"sentiment": "string", "keywords": "array"},
                    resource_requirements={"memory": "512MB", "cpu": "0.5"}
                )
            ],
            endpoint="http://localhost:8001",
            health_check_url="http://localhost:8001/health",
            status=AgentStatus.ACTIVE,
            last_heartbeat=datetime.utcnow(),
            resource_usage={"memory": 0.3, "cpu": 0.1},
            version="1.0.0"
        )

        await orchestrator.register_agent(test_agent)

        # Create workflow
        graph = await orchestrator.create_workflow("test_workflow")

        # Add nodes
        analysis_node = WorkflowNode(
            id="analyze_text",
            agent_id="test_agent_1",
            capability="text_analysis",
            input_mapping={"text": "input_text"},
            output_mapping={"sentiment": "text_sentiment", "keywords": "text_keywords"},
            conditions=[],
            retry_config={"max_retries": 3, "timeout": 60}
        )

        graph.add_node(analysis_node)
        graph.start_nodes = ["analyze_text"]
        graph.end_nodes = ["analyze_text"]

        # Execute workflow
        execution_id = await orchestrator.execute_workflow(
            "test_workflow",
            {"input_text": "This is a test document for analysis."}
        )

        # Check final state
        final_state = await orchestrator.get_state(execution_id)
        print(f"Workflow completed: {final_state}")

    finally:
        await orchestrator.stop()


if __name__ == "__main__":
    # Configure logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )

    # Run example
    asyncio.run(example_usage())