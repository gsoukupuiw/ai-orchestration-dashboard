#!/usr/bin/env python3
"""
Agent Fleet Manager - Multi-Agent Coordination Interface
Advanced communication and coordination layer for research agents
"""

import asyncio
import json
import logging
import time
from collections import defaultdict, deque
from dataclasses import dataclass, field, asdict
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple, Set, Callable
from enum import Enum
import uuid
import threading
import websockets
import aiohttp

import streamlit as st
import plotly.graph_objects as go
import plotly.express as px
from plotly.subplots import make_subplots
import networkx as nx
import pandas as pd
import numpy as np

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ============================================================================
# AGENT COMMUNICATION PROTOCOL
# ============================================================================

class MessageType(Enum):
    """Types of inter-agent messages"""
    TASK_ASSIGNMENT = "task_assignment"
    STATUS_UPDATE = "status_update"
    COLLABORATION_REQUEST = "collaboration_request"
    RESOURCE_REQUEST = "resource_request"
    KNOWLEDGE_SHARE = "knowledge_share"
    EXPERIMENT_RESULT = "experiment_result"
    ERROR_REPORT = "error_report"
    HEARTBEAT = "heartbeat"

class AgentRole(Enum):
    """Specialized agent roles in research"""
    RESEARCH_LEAD = "research_lead"
    DATA_SCIENTIST = "data_scientist"
    ML_ENGINEER = "ml_engineer"
    SYSTEM_ARCHITECT = "system_architect"
    QA_SPECIALIST = "qa_specialist"
    DOMAIN_EXPERT = "domain_expert"

class CommunicationPriority(Enum):
    """Message priority levels"""
    CRITICAL = "critical"
    HIGH = "high"
    NORMAL = "normal"
    LOW = "low"

@dataclass
class AgentMessage:
    """Inter-agent communication message"""
    id: str
    sender_id: str
    receiver_id: Optional[str]  # None for broadcast
    message_type: MessageType
    priority: CommunicationPriority
    content: Dict[str, Any]
    timestamp: datetime
    requires_response: bool = False
    response_timeout: Optional[int] = None  # seconds
    conversation_id: Optional[str] = None

@dataclass
class AgentCapability:
    """Detailed agent capability specification"""
    name: str
    description: str
    input_types: List[str]
    output_types: List[str]
    resource_requirements: Dict[str, Any]
    performance_metrics: Dict[str, float]
    confidence_score: float  # 0.0 - 1.0
    last_used: datetime
    usage_count: int = 0

@dataclass
class CollaborationPattern:
    """Agent collaboration pattern"""
    pattern_id: str
    name: str
    participating_roles: List[AgentRole]
    workflow_steps: List[Dict[str, Any]]
    success_rate: float
    avg_completion_time: float
    resource_efficiency: float

@dataclass
class AgentPerformanceMetrics:
    """Comprehensive agent performance tracking"""
    agent_id: str
    tasks_completed: int
    tasks_failed: int
    avg_response_time: float
    collaboration_score: float
    innovation_index: float
    resource_efficiency: float
    knowledge_contribution: float
    last_updated: datetime

# ============================================================================
# AGENT FLEET COORDINATION ENGINE
# ============================================================================

class AgentFleetManager:
    """Central coordination system for research agent fleet"""

    def __init__(self):
        self.agents: Dict[str, Dict[str, Any]] = {}
        self.message_queue: deque = deque(maxlen=10000)
        self.active_conversations: Dict[str, List[AgentMessage]] = {}
        self.collaboration_patterns: Dict[str, CollaborationPattern] = {}
        self.performance_metrics: Dict[str, AgentPerformanceMetrics] = {}

        # Communication infrastructure
        self.websocket_connections: Dict[str, Any] = {}
        self.message_handlers: Dict[MessageType, Callable] = {}

        # Task coordination
        self.active_tasks: Dict[str, Dict[str, Any]] = {}
        self.task_assignments: Dict[str, List[str]] = defaultdict(list)

        # Knowledge sharing
        self.shared_knowledge: Dict[str, Any] = {}
        self.knowledge_graph: nx.DiGraph = nx.DiGraph()

        # Initialize with sample data
        self._initialize_sample_data()
        self._setup_message_handlers()

    def _initialize_sample_data(self):
        """Initialize with sample agent and collaboration data"""

        # Sample agents with enhanced capabilities
        self.agents = {
            "agent_research_001": {
                "id": "agent_research_001",
                "name": "Dr. Neural",
                "role": AgentRole.RESEARCH_LEAD,
                "status": "active",
                "capabilities": [
                    AgentCapability(
                        name="literature_review",
                        description="Automated literature review and analysis",
                        input_types=["text", "pdf", "url"],
                        output_types=["summary", "analysis", "citations"],
                        resource_requirements={"cpu": 2, "memory": 8},
                        performance_metrics={"accuracy": 0.95, "speed": 0.87},
                        confidence_score=0.92,
                        last_used=datetime.now(),
                        usage_count=156
                    ),
                    AgentCapability(
                        name="hypothesis_generation",
                        description="Generate research hypotheses from data",
                        input_types=["dataset", "research_question"],
                        output_types=["hypothesis", "experimental_design"],
                        resource_requirements={"cpu": 4, "memory": 16},
                        performance_metrics={"novelty": 0.83, "feasibility": 0.91},
                        confidence_score=0.88,
                        last_used=datetime.now() - timedelta(hours=2),
                        usage_count=89
                    )
                ],
                "current_projects": ["proj_001", "proj_003"],
                "collaboration_history": ["agent_ml_002", "agent_qa_005"],
                "knowledge_contributions": 47,
                "last_heartbeat": datetime.now()
            },
            "agent_ml_002": {
                "id": "agent_ml_002",
                "name": "DeepLearner",
                "role": AgentRole.ML_ENGINEER,
                "status": "busy",
                "capabilities": [
                    AgentCapability(
                        name="model_architecture_design",
                        description="Design optimal neural network architectures",
                        input_types=["requirements", "dataset_info"],
                        output_types=["architecture", "implementation"],
                        resource_requirements={"gpu": 4, "memory": 32},
                        performance_metrics={"performance": 0.94, "efficiency": 0.89},
                        confidence_score=0.96,
                        last_used=datetime.now(),
                        usage_count=203
                    ),
                    AgentCapability(
                        name="hyperparameter_optimization",
                        description="Automated hyperparameter tuning",
                        input_types=["model", "dataset", "metrics"],
                        output_types=["optimized_config", "performance_report"],
                        resource_requirements={"gpu": 8, "memory": 64},
                        performance_metrics={"improvement": 0.23, "efficiency": 0.76},
                        confidence_score=0.91,
                        last_used=datetime.now() - timedelta(minutes=30),
                        usage_count=178
                    )
                ],
                "current_projects": ["proj_001", "proj_002"],
                "collaboration_history": ["agent_research_001", "agent_data_003"],
                "knowledge_contributions": 62,
                "last_heartbeat": datetime.now()
            },
            "agent_data_003": {
                "id": "agent_data_003",
                "name": "DataWrangler",
                "role": AgentRole.DATA_SCIENTIST,
                "status": "active",
                "capabilities": [
                    AgentCapability(
                        name="data_preprocessing",
                        description="Advanced data cleaning and preprocessing",
                        input_types=["raw_data", "schema"],
                        output_types=["clean_data", "preprocessing_pipeline"],
                        resource_requirements={"cpu": 8, "memory": 32},
                        performance_metrics={"quality": 0.98, "speed": 0.85},
                        confidence_score=0.94,
                        last_used=datetime.now() - timedelta(hours=1),
                        usage_count=234
                    ),
                    AgentCapability(
                        name="feature_engineering",
                        description="Automated feature engineering and selection",
                        input_types=["dataset", "target_variable"],
                        output_types=["engineered_features", "importance_scores"],
                        resource_requirements={"cpu": 4, "memory": 16},
                        performance_metrics={"relevance": 0.87, "novelty": 0.79},
                        confidence_score=0.89,
                        last_used=datetime.now() - timedelta(hours=3),
                        usage_count=167
                    )
                ],
                "current_projects": ["proj_002"],
                "collaboration_history": ["agent_ml_002", "agent_qa_005"],
                "knowledge_contributions": 38,
                "last_heartbeat": datetime.now()
            }
        }

        # Sample collaboration patterns
        self.collaboration_patterns = {
            "ml_research_pipeline": CollaborationPattern(
                pattern_id="ml_research_pipeline",
                name="ML Research Pipeline",
                participating_roles=[AgentRole.RESEARCH_LEAD, AgentRole.DATA_SCIENTIST, AgentRole.ML_ENGINEER],
                workflow_steps=[
                    {"step": 1, "role": AgentRole.RESEARCH_LEAD, "action": "define_research_question"},
                    {"step": 2, "role": AgentRole.DATA_SCIENTIST, "action": "data_analysis"},
                    {"step": 3, "role": AgentRole.ML_ENGINEER, "action": "model_development"},
                    {"step": 4, "role": AgentRole.RESEARCH_LEAD, "action": "results_interpretation"}
                ],
                success_rate=0.87,
                avg_completion_time=4.2,  # hours
                resource_efficiency=0.83
            ),
            "autonomous_experimentation": CollaborationPattern(
                pattern_id="autonomous_experimentation",
                name="Autonomous Experimentation",
                participating_roles=[AgentRole.ML_ENGINEER, AgentRole.QA_SPECIALIST],
                workflow_steps=[
                    {"step": 1, "role": AgentRole.ML_ENGINEER, "action": "experiment_design"},
                    {"step": 2, "role": AgentRole.ML_ENGINEER, "action": "experiment_execution"},
                    {"step": 3, "role": AgentRole.QA_SPECIALIST, "action": "results_validation"}
                ],
                success_rate=0.92,
                avg_completion_time=2.1,  # hours
                resource_efficiency=0.91
            )
        }

        # Sample performance metrics
        for agent_id in self.agents.keys():
            self.performance_metrics[agent_id] = AgentPerformanceMetrics(
                agent_id=agent_id,
                tasks_completed=np.random.randint(50, 200),
                tasks_failed=np.random.randint(2, 15),
                avg_response_time=np.random.uniform(0.5, 3.0),
                collaboration_score=np.random.uniform(0.7, 0.95),
                innovation_index=np.random.uniform(0.6, 0.9),
                resource_efficiency=np.random.uniform(0.75, 0.95),
                knowledge_contribution=np.random.uniform(0.5, 0.85),
                last_updated=datetime.now()
            )

    def _setup_message_handlers(self):
        """Setup message handling system"""

        self.message_handlers = {
            MessageType.TASK_ASSIGNMENT: self._handle_task_assignment,
            MessageType.STATUS_UPDATE: self._handle_status_update,
            MessageType.COLLABORATION_REQUEST: self._handle_collaboration_request,
            MessageType.RESOURCE_REQUEST: self._handle_resource_request,
            MessageType.KNOWLEDGE_SHARE: self._handle_knowledge_share,
            MessageType.EXPERIMENT_RESULT: self._handle_experiment_result,
            MessageType.ERROR_REPORT: self._handle_error_report,
            MessageType.HEARTBEAT: self._handle_heartbeat
        }

    async def send_message(self, message: AgentMessage) -> bool:
        """Send message to agent(s)"""

        try:
            # Add to message queue
            self.message_queue.append(message)

            # Handle conversation threading
            if message.conversation_id:
                if message.conversation_id not in self.active_conversations:
                    self.active_conversations[message.conversation_id] = []
                self.active_conversations[message.conversation_id].append(message)

            # Route message to appropriate handler
            if message.message_type in self.message_handlers:
                await self.message_handlers[message.message_type](message)

            logger.info(f"Message {message.id} sent successfully")
            return True

        except Exception as e:
            logger.error(f"Failed to send message {message.id}: {e}")
            return False

    async def _handle_task_assignment(self, message: AgentMessage):
        """Handle task assignment message"""

        task_data = message.content
        agent_id = message.receiver_id

        if agent_id in self.agents:
            # Assign task to agent
            task_id = task_data.get("task_id", str(uuid.uuid4()))
            self.active_tasks[task_id] = {
                "id": task_id,
                "assigned_to": agent_id,
                "description": task_data.get("description", ""),
                "priority": message.priority.value,
                "assigned_at": datetime.now(),
                "status": "assigned"
            }

            self.task_assignments[agent_id].append(task_id)
            logger.info(f"Task {task_id} assigned to agent {agent_id}")

    async def _handle_status_update(self, message: AgentMessage):
        """Handle status update message"""

        agent_id = message.sender_id
        status_data = message.content

        if agent_id in self.agents:
            self.agents[agent_id]["status"] = status_data.get("status", "unknown")
            self.agents[agent_id]["last_heartbeat"] = datetime.now()

            # Update performance metrics if provided
            if "metrics" in status_data:
                metrics = self.performance_metrics.get(agent_id)
                if metrics:
                    for key, value in status_data["metrics"].items():
                        if hasattr(metrics, key):
                            setattr(metrics, key, value)
                    metrics.last_updated = datetime.now()

    async def _handle_collaboration_request(self, message: AgentMessage):
        """Handle collaboration request message"""

        request_data = message.content
        requester_id = message.sender_id

        # Find suitable collaborators based on capabilities
        required_capabilities = request_data.get("required_capabilities", [])
        collaborators = self._find_collaborators(required_capabilities, exclude=[requester_id])

        # Send collaboration invitations
        for collaborator_id in collaborators[:3]:  # Limit to top 3 matches
            invitation = AgentMessage(
                id=str(uuid.uuid4()),
                sender_id="fleet_manager",
                receiver_id=collaborator_id,
                message_type=MessageType.COLLABORATION_REQUEST,
                priority=CommunicationPriority.NORMAL,
                content={
                    "requester": requester_id,
                    "project": request_data.get("project_id"),
                    "capabilities_needed": required_capabilities,
                    "estimated_duration": request_data.get("duration", "unknown")
                },
                timestamp=datetime.now(),
                requires_response=True,
                response_timeout=300  # 5 minutes
            )

            await self.send_message(invitation)

    async def _handle_resource_request(self, message: AgentMessage):
        """Handle resource request message"""

        resource_data = message.content
        agent_id = message.sender_id

        # Log resource request for allocation system
        logger.info(f"Resource request from {agent_id}: {resource_data}")

    async def _handle_knowledge_share(self, message: AgentMessage):
        """Handle knowledge sharing message"""

        knowledge_data = message.content
        agent_id = message.sender_id

        # Add to shared knowledge base
        knowledge_id = str(uuid.uuid4())
        self.shared_knowledge[knowledge_id] = {
            "id": knowledge_id,
            "contributor": agent_id,
            "type": knowledge_data.get("type", "general"),
            "content": knowledge_data.get("content", {}),
            "tags": knowledge_data.get("tags", []),
            "timestamp": datetime.now(),
            "access_count": 0
        }

        # Update knowledge graph
        self.knowledge_graph.add_node(knowledge_id, **knowledge_data)

        # Track contribution
        if agent_id in self.agents:
            self.agents[agent_id]["knowledge_contributions"] += 1

    async def _handle_experiment_result(self, message: AgentMessage):
        """Handle experiment result message"""

        result_data = message.content
        agent_id = message.sender_id

        # Process and store experiment results
        experiment_id = result_data.get("experiment_id")
        logger.info(f"Experiment {experiment_id} completed by {agent_id}")

    async def _handle_error_report(self, message: AgentMessage):
        """Handle error report message"""

        error_data = message.content
        agent_id = message.sender_id

        # Log error for monitoring and resolution
        logger.error(f"Error reported by {agent_id}: {error_data}")

    async def _handle_heartbeat(self, message: AgentMessage):
        """Handle heartbeat message"""

        agent_id = message.sender_id

        if agent_id in self.agents:
            self.agents[agent_id]["last_heartbeat"] = datetime.now()

    def _find_collaborators(self, required_capabilities: List[str], exclude: List[str] = None) -> List[str]:
        """Find agents with matching capabilities for collaboration"""

        if exclude is None:
            exclude = []

        candidates = []

        for agent_id, agent_data in self.agents.items():
            if agent_id in exclude:
                continue

            # Check if agent has required capabilities
            agent_capabilities = [cap.name for cap in agent_data.get("capabilities", [])]
            capability_match = len(set(required_capabilities) & set(agent_capabilities))

            if capability_match > 0:
                # Calculate collaboration score
                performance = self.performance_metrics.get(agent_id)
                score = capability_match * (performance.collaboration_score if performance else 0.5)
                candidates.append((agent_id, score))

        # Sort by collaboration score and return IDs
        candidates.sort(key=lambda x: x[1], reverse=True)
        return [agent_id for agent_id, score in candidates]

    def get_fleet_metrics(self) -> Dict[str, Any]:
        """Get comprehensive fleet metrics"""

        if not self.agents:
            return {}

        total_agents = len(self.agents)
        active_agents = len([a for a in self.agents.values() if a["status"] in ["active", "busy"]])

        # Calculate average performance metrics
        if self.performance_metrics:
            avg_success_rate = sum(
                (m.tasks_completed / max(m.tasks_completed + m.tasks_failed, 1))
                for m in self.performance_metrics.values()
            ) / len(self.performance_metrics)

            avg_collaboration_score = sum(
                m.collaboration_score for m in self.performance_metrics.values()
            ) / len(self.performance_metrics)

            avg_innovation_index = sum(
                m.innovation_index for m in self.performance_metrics.values()
            ) / len(self.performance_metrics)
        else:
            avg_success_rate = 0
            avg_collaboration_score = 0
            avg_innovation_index = 0

        # Calculate message statistics
        recent_messages = len([
            msg for msg in self.message_queue
            if (datetime.now() - msg.timestamp).total_seconds() < 3600  # Last hour
        ])

        return {
            "total_agents": total_agents,
            "active_agents": active_agents,
            "idle_agents": total_agents - active_agents,
            "avg_success_rate": avg_success_rate,
            "avg_collaboration_score": avg_collaboration_score,
            "avg_innovation_index": avg_innovation_index,
            "active_tasks": len(self.active_tasks),
            "recent_messages": recent_messages,
            "collaboration_patterns": len(self.collaboration_patterns),
            "shared_knowledge_items": len(self.shared_knowledge)
        }

# ============================================================================
# STREAMLIT DASHBOARD INTERFACE
# ============================================================================

def main():
    """Main agent fleet management dashboard"""

    st.set_page_config(
        page_title="🤖 Agent Fleet Manager",
        page_icon="🤖",
        layout="wide"
    )

    # Custom CSS
    st.markdown("""
    <style>
    .agent-card {
        background: linear-gradient(145deg, #1a202c 0%, #2d3748 100%);
        padding: 1rem;
        border-radius: 10px;
        border-left: 4px solid #3182ce;
        margin: 0.5rem 0;
        color: white;
    }
    .collaboration-network {
        background: rgba(255, 255, 255, 0.05);
        padding: 1rem;
        border-radius: 10px;
        backdrop-filter: blur(10px);
    }
    </style>
    """, unsafe_allow_html=True)

    # Initialize fleet manager
    if "fleet_manager" not in st.session_state:
        st.session_state.fleet_manager = AgentFleetManager()

    fleet_manager = st.session_state.fleet_manager

    # Main header
    st.markdown("""
    <div style="background: linear-gradient(90deg, #667eea 0%, #764ba2 100%); padding: 1rem; border-radius: 10px; color: white; text-align: center; margin-bottom: 2rem;">
        <h1>🤖 Agent Fleet Management Center</h1>
        <p>Coordinating Autonomous Research Agents for Maximum Collaboration</p>
    </div>
    """, unsafe_allow_html=True)

    # Sidebar controls
    with st.sidebar:
        st.header("🎛️ Fleet Controls")

        # Fleet overview
        metrics = fleet_manager.get_fleet_metrics()
        st.metric("Active Agents", metrics.get("active_agents", 0))
        st.metric("Active Tasks", metrics.get("active_tasks", 0))
        st.metric("Recent Messages", metrics.get("recent_messages", 0))

        # Communication controls
        st.subheader("📡 Communication")
        if st.button("📢 Broadcast Status Request"):
            st.success("Status request sent to all agents")

        if st.button("🔄 Sync Fleet State"):
            st.success("Fleet state synchronized")

    # Main dashboard tabs
    tab1, tab2, tab3, tab4, tab5 = st.tabs([
        "🏠 Fleet Overview",
        "👥 Agent Network",
        "💬 Communications",
        "🤝 Collaborations",
        "📊 Performance Analytics"
    ])

    with tab1:
        render_fleet_overview(fleet_manager)

    with tab2:
        render_agent_network(fleet_manager)

    with tab3:
        render_communications_dashboard(fleet_manager)

    with tab4:
        render_collaborations_dashboard(fleet_manager)

    with tab5:
        render_performance_analytics(fleet_manager)

def render_fleet_overview(fleet_manager: AgentFleetManager):
    """Render fleet overview dashboard"""

    st.subheader("🌟 Fleet Status Overview")

    # Fleet metrics
    metrics = fleet_manager.get_fleet_metrics()

    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.metric(
            "Success Rate",
            f"{metrics.get('avg_success_rate', 0):.1%}",
            delta="+2.3%" if metrics.get('avg_success_rate', 0) > 0.8 else "-1.1%"
        )

    with col2:
        st.metric(
            "Collaboration Score",
            f"{metrics.get('avg_collaboration_score', 0):.2f}",
            delta="+0.05" if metrics.get('avg_collaboration_score', 0) > 0.8 else "-0.02"
        )

    with col3:
        st.metric(
            "Innovation Index",
            f"{metrics.get('avg_innovation_index', 0):.2f}",
            delta="+0.08" if metrics.get('avg_innovation_index', 0) > 0.7 else "-0.03"
        )

    with col4:
        st.metric(
            "Knowledge Items",
            metrics.get('shared_knowledge_items', 0),
            delta=f"+{len(fleet_manager.shared_knowledge)//10}" if fleet_manager.shared_knowledge else "0"
        )

    # Agent status visualization
    st.subheader("🤖 Agent Status Grid")

    if fleet_manager.agents:
        agent_cols = st.columns(min(len(fleet_manager.agents), 3))

        for i, (agent_id, agent_data) in enumerate(fleet_manager.agents.items()):
            col_idx = i % 3
            with agent_cols[col_idx]:
                status_color = {
                    "active": "🟢",
                    "busy": "🟡",
                    "idle": "🔵",
                    "offline": "🔴"
                }.get(agent_data["status"], "⚪")

                st.markdown(f"""
                <div class="agent-card">
                    <h4>{status_color} {agent_data['name']}</h4>
                    <p><strong>Role:</strong> {agent_data['role'].value.title()}</p>
                    <p><strong>Projects:</strong> {len(agent_data['current_projects'])}</p>
                    <p><strong>Capabilities:</strong> {len(agent_data['capabilities'])}</p>
                    <p><strong>Knowledge:</strong> {agent_data['knowledge_contributions']} items</p>
                </div>
                """, unsafe_allow_html=True)

def render_agent_network(fleet_manager: AgentFleetManager):
    """Render agent collaboration network"""

    st.subheader("🕸️ Agent Collaboration Network")

    # Create network visualization
    fig = create_agent_collaboration_network(fleet_manager)
    st.plotly_chart(fig, use_container_width=True)

    # Agent details table
    st.subheader("📋 Agent Details")

    if fleet_manager.agents:
        agent_data = []
        for agent_id, agent in fleet_manager.agents.items():
            performance = fleet_manager.performance_metrics.get(agent_id)
            agent_data.append({
                "Agent ID": agent_id,
                "Name": agent["name"],
                "Role": agent["role"].value.title(),
                "Status": agent["status"].title(),
                "Projects": len(agent["current_projects"]),
                "Capabilities": len(agent["capabilities"]),
                "Success Rate": f"{performance.tasks_completed / max(performance.tasks_completed + performance.tasks_failed, 1):.1%}" if performance else "N/A",
                "Collaboration Score": f"{performance.collaboration_score:.2f}" if performance else "N/A",
                "Last Seen": agent["last_heartbeat"].strftime("%H:%M:%S")
            })

        df = pd.DataFrame(agent_data)
        st.dataframe(df, use_container_width=True)

def render_communications_dashboard(fleet_manager: AgentFleetManager):
    """Render communications monitoring dashboard"""

    st.subheader("📡 Inter-Agent Communications")

    # Message statistics
    col1, col2 = st.columns(2)

    with col1:
        st.subheader("📊 Message Flow")
        fig = create_message_flow_chart(fleet_manager)
        st.plotly_chart(fig, use_container_width=True)

    with col2:
        st.subheader("⏱️ Message Timeline")
        fig = create_message_timeline(fleet_manager)
        st.plotly_chart(fig, use_container_width=True)

    # Recent messages
    st.subheader("💬 Recent Messages")

    if fleet_manager.message_queue:
        recent_messages = list(fleet_manager.message_queue)[-20:]  # Last 20 messages
        message_data = []

        for msg in recent_messages:
            message_data.append({
                "Time": msg.timestamp.strftime("%H:%M:%S"),
                "From": msg.sender_id,
                "To": msg.receiver_id or "Broadcast",
                "Type": msg.message_type.value.title(),
                "Priority": msg.priority.value.title(),
                "Response Required": "Yes" if msg.requires_response else "No"
            })

        df = pd.DataFrame(message_data)
        st.dataframe(df, use_container_width=True)

def render_collaborations_dashboard(fleet_manager: AgentFleetManager):
    """Render collaboration patterns and management"""

    st.subheader("🤝 Collaboration Patterns")

    # Collaboration pattern overview
    if fleet_manager.collaboration_patterns:
        pattern_data = []
        for pattern_id, pattern in fleet_manager.collaboration_patterns.items():
            pattern_data.append({
                "Pattern": pattern.name,
                "Roles": len(pattern.participating_roles),
                "Steps": len(pattern.workflow_steps),
                "Success Rate": f"{pattern.success_rate:.1%}",
                "Avg Time": f"{pattern.avg_completion_time:.1f}h",
                "Efficiency": f"{pattern.resource_efficiency:.1%}"
            })

        df = pd.DataFrame(pattern_data)
        st.dataframe(df, use_container_width=True)

    # Collaboration efficiency visualization
    col1, col2 = st.columns(2)

    with col1:
        st.subheader("📈 Collaboration Efficiency")
        fig = create_collaboration_efficiency_chart(fleet_manager)
        st.plotly_chart(fig, use_container_width=True)

    with col2:
        st.subheader("🔄 Workflow Patterns")
        fig = create_workflow_patterns_chart(fleet_manager)
        st.plotly_chart(fig, use_container_width=True)

def render_performance_analytics(fleet_manager: AgentFleetManager):
    """Render performance analytics dashboard"""

    st.subheader("📊 Performance Analytics")

    # Performance metrics visualization
    col1, col2 = st.columns(2)

    with col1:
        st.subheader("🎯 Agent Performance Matrix")
        fig = create_performance_matrix(fleet_manager)
        st.plotly_chart(fig, use_container_width=True)

    with col2:
        st.subheader("💡 Innovation vs Efficiency")
        fig = create_innovation_efficiency_scatter(fleet_manager)
        st.plotly_chart(fig, use_container_width=True)

    # Performance trends
    st.subheader("📈 Performance Trends")
    fig = create_performance_trends(fleet_manager)
    st.plotly_chart(fig, use_container_width=True)

# ============================================================================
# VISUALIZATION HELPER FUNCTIONS
# ============================================================================

def create_agent_collaboration_network(fleet_manager: AgentFleetManager) -> go.Figure:
    """Create agent collaboration network visualization"""

    # Create network graph
    G = nx.Graph()

    # Add nodes for agents
    for agent_id, agent_data in fleet_manager.agents.items():
        G.add_node(agent_id,
                  name=agent_data["name"],
                  role=agent_data["role"].value,
                  status=agent_data["status"])

    # Add edges for collaboration history
    for agent_id, agent_data in fleet_manager.agents.items():
        for collaborator_id in agent_data.get("collaboration_history", []):
            if collaborator_id in fleet_manager.agents:
                G.add_edge(agent_id, collaborator_id)

    # Generate layout
    pos = nx.spring_layout(G, k=3, iterations=50)

    # Create traces
    edge_x, edge_y = [], []
    for edge in G.edges():
        x0, y0 = pos[edge[0]]
        x1, y1 = pos[edge[1]]
        edge_x.extend([x0, x1, None])
        edge_y.extend([y0, y1, None])

    node_x = [pos[node][0] for node in G.nodes()]
    node_y = [pos[node][1] for node in G.nodes()]
    node_names = [fleet_manager.agents[node]["name"] for node in G.nodes()]

    fig = go.Figure()

    # Add edges
    fig.add_trace(go.Scatter(
        x=edge_x, y=edge_y,
        line=dict(width=2, color='rgba(125, 125, 125, 0.5)'),
        hoverinfo='none',
        mode='lines'
    ))

    # Add nodes
    fig.add_trace(go.Scatter(
        x=node_x, y=node_y,
        mode='markers+text',
        hoverinfo='text',
        text=node_names,
        textposition="middle center",
        marker=dict(
            size=40,
            color='lightblue',
            line=dict(width=2, color='darkblue')
        )
    ))

    fig.update_layout(
        title="Agent Collaboration Network",
        showlegend=False,
        hovermode='closest',
        margin=dict(b=20,l=5,r=5,t=40),
        annotations=[ dict(
            text="Node size indicates collaboration frequency",
            showarrow=False,
            xref="paper", yref="paper",
            x=0.005, y=-0.002,
            xanchor='left', yanchor='bottom',
            font=dict(color="white", size=12)
        )],
        xaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
        yaxis=dict(showgrid=False, zeroline=False, showticklabels=False)
    )

    return fig

def create_message_flow_chart(fleet_manager: AgentFleetManager) -> go.Figure:
    """Create message flow visualization"""

    # Sample message flow data
    message_types = [msg_type.value.title() for msg_type in MessageType]
    message_counts = [len([msg for msg in fleet_manager.message_queue
                          if msg.message_type == msg_type]) for msg_type in MessageType]

    fig = go.Figure(data=[
        go.Bar(x=message_types, y=message_counts, marker_color='lightblue')
    ])

    fig.update_layout(
        title="Message Flow by Type",
        xaxis_title="Message Type",
        yaxis_title="Count",
        height=400
    )

    return fig

def create_message_timeline(fleet_manager: AgentFleetManager) -> go.Figure:
    """Create message timeline visualization"""

    # Sample timeline data
    hours = list(range(24))
    message_counts = [np.random.randint(0, 20) for _ in hours]

    fig = go.Figure(data=[
        go.Scatter(x=hours, y=message_counts, mode='lines+markers',
                  line=dict(color='lightgreen', width=3))
    ])

    fig.update_layout(
        title="Message Activity Over 24 Hours",
        xaxis_title="Hour",
        yaxis_title="Messages",
        height=400
    )

    return fig

def create_collaboration_efficiency_chart(fleet_manager: AgentFleetManager) -> go.Figure:
    """Create collaboration efficiency visualization"""

    if not fleet_manager.collaboration_patterns:
        return go.Figure()

    patterns = list(fleet_manager.collaboration_patterns.values())
    names = [p.name for p in patterns]
    success_rates = [p.success_rate * 100 for p in patterns]
    efficiencies = [p.resource_efficiency * 100 for p in patterns]

    fig = go.Figure()

    fig.add_trace(go.Bar(
        name='Success Rate',
        x=names,
        y=success_rates,
        marker_color='lightblue'
    ))

    fig.add_trace(go.Bar(
        name='Resource Efficiency',
        x=names,
        y=efficiencies,
        marker_color='lightgreen'
    ))

    fig.update_layout(
        title="Collaboration Pattern Efficiency",
        barmode='group',
        yaxis_title="Percentage",
        height=400
    )

    return fig

def create_workflow_patterns_chart(fleet_manager: AgentFleetManager) -> go.Figure:
    """Create workflow patterns visualization"""

    # Sample workflow data
    steps = ["Step 1", "Step 2", "Step 3", "Step 4"]
    completion_times = [0.5, 1.2, 2.1, 0.8]  # hours

    fig = go.Figure(data=[
        go.Bar(x=steps, y=completion_times, marker_color='orange')
    ])

    fig.update_layout(
        title="Average Step Completion Times",
        xaxis_title="Workflow Step",
        yaxis_title="Time (hours)",
        height=400
    )

    return fig

def create_performance_matrix(fleet_manager: AgentFleetManager) -> go.Figure:
    """Create agent performance matrix heatmap"""

    if not fleet_manager.performance_metrics:
        return go.Figure()

    agents = list(fleet_manager.agents.keys())
    metrics_names = ["Success Rate", "Collaboration", "Innovation", "Efficiency"]

    # Create performance matrix
    performance_matrix = []
    for agent_id in agents:
        metrics = fleet_manager.performance_metrics.get(agent_id)
        if metrics:
            row = [
                metrics.tasks_completed / max(metrics.tasks_completed + metrics.tasks_failed, 1),
                metrics.collaboration_score,
                metrics.innovation_index,
                metrics.resource_efficiency
            ]
        else:
            row = [0.5, 0.5, 0.5, 0.5]
        performance_matrix.append(row)

    fig = go.Figure(data=go.Heatmap(
        z=performance_matrix,
        x=metrics_names,
        y=[fleet_manager.agents[aid]["name"] for aid in agents],
        colorscale='Viridis',
        text=[[f"{val:.2f}" for val in row] for row in performance_matrix],
        texttemplate="%{text}",
        textfont={"size": 10}
    ))

    fig.update_layout(
        title="Agent Performance Matrix",
        height=400
    )

    return fig

def create_innovation_efficiency_scatter(fleet_manager: AgentFleetManager) -> go.Figure:
    """Create innovation vs efficiency scatter plot"""

    if not fleet_manager.performance_metrics:
        return go.Figure()

    innovation_scores = []
    efficiency_scores = []
    agent_names = []

    for agent_id, metrics in fleet_manager.performance_metrics.items():
        innovation_scores.append(metrics.innovation_index)
        efficiency_scores.append(metrics.resource_efficiency)
        agent_names.append(fleet_manager.agents[agent_id]["name"])

    fig = go.Figure(data=go.Scatter(
        x=efficiency_scores,
        y=innovation_scores,
        mode='markers+text',
        marker=dict(size=15, color='lightcoral'),
        text=agent_names,
        textposition="top center"
    ))

    fig.update_layout(
        title="Innovation vs Resource Efficiency",
        xaxis_title="Resource Efficiency",
        yaxis_title="Innovation Index",
        height=400
    )

    return fig

def create_performance_trends(fleet_manager: AgentFleetManager) -> go.Figure:
    """Create performance trends over time"""

    # Sample trend data
    days = list(range(1, 31))
    success_trend = [0.8 + 0.1 * np.sin(i/5) + np.random.normal(0, 0.02) for i in days]
    collaboration_trend = [0.7 + 0.15 * np.cos(i/7) + np.random.normal(0, 0.03) for i in days]

    fig = go.Figure()

    fig.add_trace(go.Scatter(
        x=days, y=success_trend,
        mode='lines+markers',
        name='Success Rate',
        line=dict(color='blue')
    ))

    fig.add_trace(go.Scatter(
        x=days, y=collaboration_trend,
        mode='lines+markers',
        name='Collaboration Score',
        line=dict(color='green')
    ))

    fig.update_layout(
        title="Performance Trends (30 Days)",
        xaxis_title="Day",
        yaxis_title="Score",
        height=400
    )

    return fig

if __name__ == "__main__":
    main()