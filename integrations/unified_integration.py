# Unified Integration Layer for Multi-Agent Orchestration System
# Connects all components with production-grade error handling and monitoring

import os
import sys
import asyncio
import json
import logging
import subprocess
import time
from pathlib import Path
from typing import Dict, Any, List, Optional, Callable
from dataclasses import dataclass
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import threading
import queue

import httpx
import websockets
from prometheus_client import Counter, Histogram, Gauge, start_http_server
import psutil
import docker
from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import uvicorn

# Add project paths
sys.path.append("C:/AI_Orchestration")
sys.path.append("C:/AI_Orchestration/orchestrator")
sys.path.append("C:/AI_Orchestration/knowledge_base")

# Configure structured logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('C:/AI_Orchestration/logs/integration.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Metrics
integration_calls = Counter('integration_calls_total', 'Total integration calls', ['service'])
integration_latency = Histogram('integration_latency_seconds', 'Integration call latency', ['service'])
integration_errors = Counter('integration_errors_total', 'Integration errors', ['service', 'error_type'])
active_agents = Gauge('active_agents', 'Number of active agents')
system_health = Gauge('system_health_score', 'Overall system health score (0-100)')

@dataclass
class ServiceHealth:
    """Health status of integrated service"""
    name: str
    status: str  # 'healthy', 'degraded', 'unhealthy'
    latency_ms: float
    error_rate: float
    last_check: datetime
    details: Dict[str, Any]

class UnifiedIntegrationHub:
    """Central integration hub for all AI services and agents"""
    
    def __init__(self):
        self.services = {}
        self.health_status = {}
        self.docker_client = None
        self.process_manager = {}
        self.message_queue = queue.Queue()
        self.event_loop = None
        
        # Initialize FastAPI for REST endpoints
        self.app = FastAPI(title="AI Orchestration Integration Hub")
        self._setup_api_routes()
        
        # Start background services
        self._initialize_services()
        
        logger.info("Unified Integration Hub initialized")
    
    def _initialize_services(self):
        """Initialize all integrated services"""
        
        # Docker client for sandbox management
        try:
            self.docker_client = docker.from_env()
            logger.info("Docker client initialized")
        except Exception as e:
            logger.error("Failed to initialize Docker: %s", e)
        
        # Start monitoring thread
        self.monitoring_thread = threading.Thread(target=self._monitoring_loop)
        self.monitoring_thread.daemon = True
        self.monitoring_thread.start()
        
        # Start metrics server
        start_http_server(9091)
        
        # Initialize service connections
        self._init_ollama()
        self._init_litellm()
        self._init_mcp_servers()
        self._init_vscode_integration()
        self._init_github_integration()
    
    def _init_ollama(self):
        """Initialize Ollama connection"""
        
        self.services['ollama'] = {
            'url': 'http://localhost:11434',
            'health_endpoint': '/api/tags',
            'models': [],
            'status': 'unknown'
        }
        
        # Check Ollama availability
        asyncio.create_task(self._check_ollama_health())
    
    def _init_litellm(self):
        """Initialize LiteLLM proxy"""
        
        config_path = Path("C:/AI_Orchestration/config/litellm_config.yaml")
        
        # Start LiteLLM proxy server
        try:
            process = subprocess.Popen([
                sys.executable, "-m", "litellm",
                "--config", str(config_path),
                "--port", "8000",
                "--num_workers", "4"
            ], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            
            self.process_manager['litellm'] = process
            self.services['litellm'] = {
                'url': 'http://localhost:8000',
                'process': process,
                'status': 'starting'
            }
            
            logger.info("LiteLLM proxy started on port 8000")
        except Exception as e:
            logger.error("Failed to start LiteLLM: %s", e)
    
    def _init_mcp_servers(self):
        """Initialize MCP servers"""
        
        mcp_server_path = Path("C:/AI_Orchestration/mcp_servers/orchestration_server.js")
        
        # Start MCP server
        try:
            process = subprocess.Popen([
                "node", str(mcp_server_path)
            ], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            
            self.process_manager['mcp'] = process
            self.services['mcp'] = {
                'stdio': True,
                'http_url': 'http://localhost:3000',
                'process': process,
                'status': 'starting'
            }
            
            logger.info("MCP server started")
        except Exception as e:
            logger.error("Failed to start MCP server: %s", e)
    
    def _init_vscode_integration(self):
        """Initialize VS Code integration"""
        
        self.services['vscode'] = {
            'command': 'code',
            'extensions': [],
            'status': 'checking'
        }
        
        # Check installed extensions
        try:
            result = subprocess.run(
                ["code", "--list-extensions"],
                capture_output=True,
                text=True
            )
            
            if result.returncode == 0:
                self.services['vscode']['extensions'] = result.stdout.strip().split('\n')
                self.services['vscode']['status'] = 'available'
                
                # Check for required extensions
                required = ['continue.continue', 'github.copilot']
                missing = [ext for ext in required if ext not in self.services['vscode']['extensions']]
                
                if missing:
                    logger.warning("Missing VS Code extensions: %s", missing)
                    
        except Exception as e:
            logger.error("Failed to check VS Code: %s", e)
            self.services['vscode']['status'] = 'unavailable'
    
    def _init_github_integration(self):
        """Initialize GitHub integration"""
        
        self.services['github'] = {
            'cli_available': False,
            'authenticated': False,
            'status': 'checking'
        }
        
        # Check GitHub CLI
        try:
            result = subprocess.run(
                ["gh", "auth", "status"],
                capture_output=True,
                text=True
            )
            
            self.services['github']['cli_available'] = True
            self.services['github']['authenticated'] = result.returncode == 0
            self.services['github']['status'] = 'ready' if result.returncode == 0 else 'unauthenticated'
            
        except Exception as e:
            logger.warning("GitHub CLI not available: %s", e)
            self.services['github']['status'] = 'unavailable'
    
    async def _check_ollama_health(self):
        """Check Ollama service health"""
        
        async with httpx.AsyncClient(timeout=5.0) as client:
            try:
                response = await client.get(f"{self.services['ollama']['url']}/api/tags")
                if response.status_code == 200:
                    data = response.json()
                    self.services['ollama']['models'] = [m['name'] for m in data.get('models', [])]
                    self.services['ollama']['status'] = 'healthy'
                else:
                    self.services['ollama']['status'] = 'unhealthy'
            except Exception as e:
                logger.error("Ollama health check failed: %s", e)
                self.services['ollama']['status'] = 'unreachable'
    
    def _monitoring_loop(self):
        """Background monitoring loop"""
        
        while True:
            try:
                # Update system metrics
                self._update_system_metrics()
                
                # Check service health
                for service_name in self.services:
                    self._check_service_health(service_name)
                
                # Calculate overall health score
                health_score = self._calculate_health_score()
                system_health.set(health_score)
                
                # Sleep before next check
                time.sleep(30)
                
            except Exception as e:
                logger.error("Monitoring error: %s", e)
    
    def _update_system_metrics(self):
        """Update system resource metrics"""
        
        # CPU and memory usage
        cpu_percent = psutil.cpu_percent(interval=1)
        memory = psutil.virtual_memory()
        
        # GPU usage (if NVIDIA GPU available)
        gpu_usage = self._get_gpu_usage()
        
        # Active processes
        active_processes = len(self.process_manager)
        active_agents.set(active_processes)
        
        # Docker containers
        if self.docker_client:
            containers = self.docker_client.containers.list()
            sandbox_count = sum(1 for c in containers if 'sandbox' in c.name)
        else:
            sandbox_count = 0
        
        self.system_metrics = {
            'cpu_percent': cpu_percent,
            'memory_percent': memory.percent,
            'memory_available_gb': memory.available / (1024**3),
            'gpu_usage': gpu_usage,
            'active_processes': active_processes,
            'sandbox_containers': sandbox_count
        }
    
    def _get_gpu_usage(self) -> Optional[float]:
        """Get NVIDIA GPU usage percentage"""
        
        try:
            result = subprocess.run(
                ["nvidia-smi", "--query-gpu=utilization.gpu", "--format=csv,noheader,nounits"],
                capture_output=True,
                text=True
            )
            
            if result.returncode == 0:
                return float(result.stdout.strip())
        except:
            pass
        
        return None
    
    def _check_service_health(self, service_name: str):
        """Check health of a specific service"""
        
        service = self.services.get(service_name, {})
        
        if service_name == 'ollama':
            asyncio.create_task(self._check_ollama_health())
        elif service_name == 'litellm':
            # Check if process is running
            if 'process' in service:
                service['status'] = 'healthy' if service['process'].poll() is None else 'stopped'
        elif service_name == 'mcp':
            # Check MCP server
            if 'process' in service:
                service['status'] = 'healthy' if service['process'].poll() is None else 'stopped'
    
    def _calculate_health_score(self) -> float:
        """Calculate overall system health score (0-100)"""
        
        scores = []
        
        # Service availability (40%)
        healthy_services = sum(1 for s in self.services.values() if s.get('status') == 'healthy')
        service_score = (healthy_services / max(1, len(self.services))) * 40
        scores.append(service_score)
        
        # Resource usage (30%)
        if hasattr(self, 'system_metrics'):
            cpu_score = max(0, 100 - self.system_metrics['cpu_percent']) * 0.15
            mem_score = max(0, 100 - self.system_metrics['memory_percent']) * 0.15
            scores.extend([cpu_score, mem_score])
        else:
            scores.append(30)
        
        # Error rate (30%)
        # This would track actual error rates in production
        error_score = 30  # Placeholder
        scores.append(error_score)
        
        return sum(scores)
    
    def _setup_api_routes(self):
        """Setup FastAPI routes"""
        
        # CORS middleware
        self.app.add_middleware(
            CORSMiddleware,
            allow_origins=["*"],
            allow_methods=["*"],
            allow_headers=["*"]
        )
        
        @self.app.get("/health")
        async def health_check():
            """System health check endpoint"""
            return {
                "status": "healthy" if self._calculate_health_score() > 70 else "degraded",
                "score": self._calculate_health_score(),
                "services": {
                    name: service.get('status', 'unknown')
                    for name, service in self.services.items()
                },
                "metrics": getattr(self, 'system_metrics', {})
            }
        
        @self.app.post("/execute")
        async def execute_task(task: Dict[str, Any]):
            """Execute task through orchestration"""
            
            integration_calls.labels(service='orchestrator').inc()
            
            # Import orchestrator
            from orchestrator.langgraph_orchestrator import orchestrator
            
            # Execute task
            result = await orchestrator.execute(
                task.get('prompt', ''),
                thread_id=task.get('thread_id')
            )
            
            return result
        
        @self.app.post("/search")
        async def search_knowledge(query: Dict[str, Any]):
            """Search knowledge base"""
            
            integration_calls.labels(service='knowledge_base').inc()
            
            # Import knowledge base
            from knowledge_base.hybrid_knowledge_base import knowledge_base
            
            # Execute search
            results = await knowledge_base.search(
                query.get('query', ''),
                top_k=query.get('top_k', 10),
                methods=query.get('methods', ['vector', 'bm25', 'graph'])
            )
            
            return [
                {
                    'doc_id': r.doc_id,
                    'content': r.content[:500],
                    'score': r.score,
                    'method': r.method
                }
                for r in results
            ]
        
        @self.app.post("/sandbox/execute")
        async def execute_in_sandbox(request: Dict[str, Any]):
            """Execute code in Docker sandbox"""
            
            integration_calls.labels(service='sandbox').inc()
            
            if not self.docker_client:
                raise HTTPException(status_code=503, detail="Docker not available")
            
            code = request.get('code', '')
            language = request.get('language', 'python')
            timeout = request.get('timeout', 30)
            
            # Create sandbox container
            container_name = f"sandbox_{int(time.time())}"
            
            try:
                # Run code in container
                container = self.docker_client.containers.run(
                    image=self._get_sandbox_image(language),
                    command=self._get_sandbox_command(language, code),
                    name=container_name,
                    detach=True,
                    remove=True,
                    network_disabled=True,
                    mem_limit='512m',
                    cpu_quota=50000,  # 0.5 CPU
                    read_only=True
                )
                
                # Wait for completion
                result = container.wait(timeout=timeout)
                logs = container.logs().decode('utf-8')
                
                return {
                    'success': result['StatusCode'] == 0,
                    'output': logs,
                    'exit_code': result['StatusCode']
                }
                
            except Exception as e:
                logger.error("Sandbox execution error: %s", e)
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.get("/metrics")
        async def get_metrics():
            """Get system metrics"""
            
            # Import components
            from orchestrator.langgraph_orchestrator import orchestrator
            from knowledge_base.hybrid_knowledge_base import knowledge_base
            
            return {
                'system': getattr(self, 'system_metrics', {}),
                'orchestrator': orchestrator.get_metrics(),
                'knowledge_base': knowledge_base.get_metrics(),
                'services': self.services
            }
    
    def _get_sandbox_image(self, language: str) -> str:
        """Get Docker image for language"""
        
        images = {
            'python': 'python:3.11-slim',
            'javascript': 'node:18-alpine',
            'go': 'golang:1.21-alpine',
            'rust': 'rust:1.73-slim'
        }
        return images.get(language, 'python:3.11-slim')
    
    def _get_sandbox_command(self, language: str, code: str) -> str:
        """Get execution command for language"""
        
        import base64
        encoded_code = base64.b64encode(code.encode()).decode()
        
        commands = {
            'python': f"python -c \"import base64; exec(base64.b64decode('{encoded_code}').decode())\"",
            'javascript': f"node -e \"eval(Buffer.from('{encoded_code}', 'base64').toString())\"",
            'go': f"echo '{encoded_code}' | base64 -d | go run -",
            'rust': f"echo '{encoded_code}' | base64 -d | rustc - && ./a.out"
        }
        return commands.get(language, commands['python'])
    
    async def start(self):
        """Start the integration hub"""
        
        # Start FastAPI server
        config = uvicorn.Config(
            app=self.app,
            host="0.0.0.0",
            port=8080,
            log_level="info"
        )
        server = uvicorn.Server(config)
        
        logger.info("Starting Integration Hub on port 8080")
        await server.serve()
    
    def cleanup(self):
        """Cleanup resources on shutdown"""
        
        # Stop processes
        for name, process in self.process_manager.items():
            logger.info("Stopping %s", name)
            process.terminate()
            process.wait(timeout=5)
        
        # Close Docker client
        if self.docker_client:
            self.docker_client.close()
        
        logger.info("Cleanup completed")

# Main execution
if __name__ == "__main__":
    hub = UnifiedIntegrationHub()
    
    try:
        asyncio.run(hub.start())
    except KeyboardInterrupt:
        logger.info("Shutting down Integration Hub")
        hub.cleanup()
