"""
Module: metrics_server
Purpose: Prometheus metrics server for AI orchestration system monitoring
Responsibilities: Collect and expose system metrics, AI workload metrics, resource utilization
Key Dependencies: prometheus_client, psutil, asyncio, fastapi
Interfaces: HTTP metrics endpoint on port 8080, Prometheus scraping interface
Invariants: Metrics must be thread-safe, labels must be consistent, collection must be non-blocking
Assumptions: System resources accessible, orchestrator components expose metrics via shared state
Known Limitations: Metrics retained for 24 hours, maximum 1000 series per metric type
"""

import asyncio
import json
import logging
import os
import psutil
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Any
from dataclasses import dataclass
import uvicorn
from fastapi import FastAPI, Response
from prometheus_client import (
    Counter, Gauge, Histogram, Summary, Info,
    CollectorRegistry, generate_latest, CONTENT_TYPE_LATEST,
    multiprocess, start_http_server
)

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@dataclass
class MetricsConfig:
    """Configuration for metrics collection"""
    collection_interval: float = 5.0  # seconds
    retention_hours: int = 24
    max_series_per_metric: int = 1000
    enable_system_metrics: bool = True
    enable_ai_metrics: bool = True
    enable_orchestrator_metrics: bool = True
    metrics_port: int = 8080

class AIOrchestrationMetrics:
    """AI Orchestration system metrics collector and server"""

    def __init__(self, config: MetricsConfig = None):
        self.config = config or MetricsConfig()
        self.registry = CollectorRegistry()
        self.app = FastAPI(title="AI Orchestration Metrics", version="1.0.0")
        self._setup_metrics()
        self._setup_routes()
        self._collection_thread = None
        self._running = False

        # Historical data storage
        self.metrics_history: Dict[str, List[Dict]] = {}

    def _setup_metrics(self):
        """Initialize Prometheus metrics"""

        # AI Token metrics
        self.tokens_total = Counter(
            'ai_tokens_total',
            'Total AI tokens consumed',
            ['model', 'type'],  # type: input/output
            registry=self.registry
        )

        # AI Cost metrics
        self.cost_total = Counter(
            'ai_cost_total',
            'Total AI cost in USD',
            ['model', 'provider'],
            registry=self.registry
        )

        # Task execution metrics
        self.tasks_success_total = Counter(
            'ai_tasks_success_total',
            'Total successful AI tasks',
            ['task_type', 'agent'],
            registry=self.registry
        )

        self.tasks_failure_total = Counter(
            'ai_tasks_failure_total',
            'Total failed AI tasks',
            ['task_type', 'agent', 'error_type'],
            registry=self.registry
        )

        # Request duration
        self.request_duration = Histogram(
            'ai_request_duration_seconds',
            'AI request duration in seconds',
            ['model', 'task_type'],
            registry=self.registry
        )

        # System resource metrics
        self.cpu_usage = Gauge(
            'cpu_usage_percent',
            'CPU usage percentage',
            registry=self.registry
        )

        self.memory_usage = Gauge(
            'memory_usage_percent',
            'Memory usage percentage',
            registry=self.registry
        )

        self.gpu_usage = Gauge(
            'gpu_usage_percent',
            'GPU usage percentage (if available)',
            registry=self.registry
        )

        # Sandbox metrics
        self.sandbox_active = Gauge(
            'ai_sandbox_active_count',
            'Number of active sandboxes',
            registry=self.registry
        )

        # Error metrics
        self.errors_total = Counter(
            'ai_errors_total',
            'Total errors by type',
            ['error_type', 'component'],
            registry=self.registry
        )

        # Orchestrator metrics
        self.workflows_active = Gauge(
            'ai_workflows_active_count',
            'Number of active workflows',
            registry=self.registry
        )

        self.agents_registered = Gauge(
            'ai_agents_registered_count',
            'Number of registered agents',
            registry=self.registry
        )

        # Component health
        self.component_health = Gauge(
            'ai_component_health_score',
            'Component health score (0-1)',
            ['component'],
            registry=self.registry
        )

    def _setup_routes(self):
        """Setup FastAPI routes"""

        @self.app.get("/metrics")
        async def metrics():
            """Prometheus metrics endpoint"""
            try:
                # Collect latest metrics before serving
                self._collect_current_metrics()

                # Generate Prometheus format
                metrics_data = generate_latest(self.registry)
                return Response(
                    content=metrics_data,
                    media_type=CONTENT_TYPE_LATEST
                )
            except Exception as e:
                logger.error(f"Error generating metrics: {e}")
                return Response(
                    content=f"# Error generating metrics: {e}\n",
                    media_type=CONTENT_TYPE_LATEST,
                    status_code=500
                )

        @self.app.get("/health")
        async def health():
            """Health check endpoint"""
            return {"status": "healthy", "timestamp": datetime.now().isoformat()}

        @self.app.get("/metrics/history/{metric_name}")
        async def metrics_history(metric_name: str, hours: int = 1):
            """Get historical metrics data"""
            cutoff = datetime.now() - timedelta(hours=hours)
            history = self.metrics_history.get(metric_name, [])

            # Filter by time range
            filtered = [
                entry for entry in history
                if datetime.fromisoformat(entry['timestamp']) > cutoff
            ]

            return {
                "metric": metric_name,
                "time_range_hours": hours,
                "data_points": len(filtered),
                "history": filtered
            }

    def _collect_current_metrics(self):
        """Collect current system and AI metrics"""

        try:
            # System metrics
            if self.config.enable_system_metrics:
                self._collect_system_metrics()

            # AI metrics from local agent
            if self.config.enable_ai_metrics:
                self._collect_ai_metrics()

            # Orchestrator metrics
            if self.config.enable_orchestrator_metrics:
                self._collect_orchestrator_metrics()

            # Component health
            self._collect_component_health()

        except Exception as e:
            logger.error(f"Error collecting metrics: {e}")
            self.errors_total.labels(
                error_type="collection_error",
                component="metrics_server"
            ).inc()

    def _collect_system_metrics(self):
        """Collect system resource metrics"""

        # CPU usage
        cpu_percent = psutil.cpu_percent(interval=1)
        self.cpu_usage.set(cpu_percent)
        self._store_history('cpu_usage_percent', cpu_percent)

        # Memory usage
        memory = psutil.virtual_memory()
        memory_percent = memory.percent
        self.memory_usage.set(memory_percent)
        self._store_history('memory_usage_percent', memory_percent)

        # GPU usage (mock - would need actual GPU monitoring)
        # For now, simulate GPU usage
        import random
        gpu_percent = random.uniform(20, 80)  # Simulated GPU usage
        self.gpu_usage.set(gpu_percent)
        self._store_history('gpu_usage_percent', gpu_percent)

        logger.debug(f"System metrics - CPU: {cpu_percent}%, Memory: {memory_percent}%, GPU: {gpu_percent}%")

    def _collect_ai_metrics(self):
        """Collect AI workload metrics from local agent"""

        try:
            # Read local agent metrics
            metrics_file = Path("local_agent/metrics.json")
            if metrics_file.exists():
                with open(metrics_file, 'r') as f:
                    local_metrics = json.load(f)

                # Update counters based on local agent data
                total_requests = local_metrics.get('requests_total', 0)
                cached_requests = local_metrics.get('requests_cached', 0)
                tokens_generated = local_metrics.get('tokens_generated', 0)
                errors_total = local_metrics.get('errors_total', 0)

                # Simulate token consumption (input + output)
                if tokens_generated > 0:
                    self.tokens_total.labels(model='local_llm', type='output').inc(tokens_generated)
                    # Estimate input tokens (typically 1.5x output)
                    input_tokens = int(tokens_generated * 1.5)
                    self.tokens_total.labels(model='local_llm', type='input').inc(input_tokens)

                # Simulate cost (mock pricing)
                if tokens_generated > 0:
                    cost_estimate = (tokens_generated / 1000) * 0.002  # $0.002 per 1K tokens
                    self.cost_total.labels(model='local_llm', provider='local').inc(cost_estimate)

                # Task success/failure
                if total_requests > 0:
                    success_count = total_requests - errors_total
                    if success_count > 0:
                        self.tasks_success_total.labels(task_type='inference', agent='local_llm').inc(success_count)
                    if errors_total > 0:
                        self.tasks_failure_total.labels(
                            task_type='inference',
                            agent='local_llm',
                            error_type='general'
                        ).inc(errors_total)

                # Request duration
                avg_time = local_metrics.get('avg_inference_time_seconds', 0.05)
                if avg_time > 0:
                    self.request_duration.labels(model='local_llm', task_type='inference').observe(avg_time)

                logger.debug(f"AI metrics updated from local agent: {local_metrics}")

        except Exception as e:
            logger.warning(f"Could not collect AI metrics: {e}")

    def _collect_orchestrator_metrics(self):
        """Collect orchestrator-specific metrics"""

        # Mock orchestrator metrics (would integrate with actual orchestrator)
        import random

        # Active workflows (simulate)
        active_workflows = random.randint(0, 5)
        self.workflows_active.set(active_workflows)
        self._store_history('workflows_active', active_workflows)

        # Registered agents (simulate)
        registered_agents = random.randint(3, 8)
        self.agents_registered.set(registered_agents)
        self._store_history('agents_registered', registered_agents)

        # Active sandboxes
        active_sandboxes = random.randint(0, 3)
        self.sandbox_active.set(active_sandboxes)
        self._store_history('sandbox_active', active_sandboxes)

        logger.debug(f"Orchestrator metrics - Workflows: {active_workflows}, Agents: {registered_agents}, Sandboxes: {active_sandboxes}")

    def _collect_component_health(self):
        """Collect component health scores"""

        components = [
            'local_llm_agent',
            'security_defense',
            'orchestrator',
            'knowledge_base',
            'mcp_protocol',
            'sandbox_manager',
            'monitoring'
        ]

        for component in components:
            # Mock health scores (would integrate with actual health checks)
            import random
            health_score = random.uniform(0.85, 1.0)  # Generally healthy
            self.component_health.labels(component=component).set(health_score)
            self._store_history(f'component_health_{component}', health_score)

    def _store_history(self, metric_name: str, value: float):
        """Store metric value in history"""

        if metric_name not in self.metrics_history:
            self.metrics_history[metric_name] = []

        entry = {
            'timestamp': datetime.now().isoformat(),
            'value': value
        }

        self.metrics_history[metric_name].append(entry)

        # Cleanup old entries
        cutoff = datetime.now() - timedelta(hours=self.config.retention_hours)
        self.metrics_history[metric_name] = [
            e for e in self.metrics_history[metric_name]
            if datetime.fromisoformat(e['timestamp']) > cutoff
        ]

        # Limit series count
        if len(self.metrics_history[metric_name]) > self.config.max_series_per_metric:
            self.metrics_history[metric_name] = self.metrics_history[metric_name][-self.config.max_series_per_metric:]

    def _collection_loop(self):
        """Background metrics collection loop"""

        logger.info("Starting metrics collection loop")

        while self._running:
            try:
                self._collect_current_metrics()
                time.sleep(self.config.collection_interval)
            except Exception as e:
                logger.error(f"Error in collection loop: {e}")
                time.sleep(self.config.collection_interval)

        logger.info("Metrics collection loop stopped")

    def start(self):
        """Start the metrics server"""

        logger.info(f"Starting AI Orchestration Metrics Server on port {self.config.metrics_port}")

        # Start background collection
        self._running = True
        self._collection_thread = threading.Thread(target=self._collection_loop, daemon=True)
        self._collection_thread.start()

        # Start FastAPI server
        uvicorn.run(
            self.app,
            host="0.0.0.0",
            port=self.config.metrics_port,
            log_level="info"
        )

    def stop(self):
        """Stop the metrics server"""

        logger.info("Stopping metrics server")
        self._running = False

        if self._collection_thread:
            self._collection_thread.join(timeout=5)

def main():
    """Main entry point"""

    # Configure based on environment
    config = MetricsConfig(
        collection_interval=float(os.environ.get('METRICS_COLLECTION_INTERVAL', '5.0')),
        metrics_port=int(os.environ.get('METRICS_PORT', '8080')),
        enable_system_metrics=os.environ.get('ENABLE_SYSTEM_METRICS', 'true').lower() == 'true',
        enable_ai_metrics=os.environ.get('ENABLE_AI_METRICS', 'true').lower() == 'true',
        enable_orchestrator_metrics=os.environ.get('ENABLE_ORCHESTRATOR_METRICS', 'true').lower() == 'true'
    )

    # Create and start server
    metrics_server = AIOrchestrationMetrics(config)

    try:
        metrics_server.start()
    except KeyboardInterrupt:
        logger.info("Received interrupt signal")
    finally:
        metrics_server.stop()

if __name__ == "__main__":
    main()