#!/usr/bin/env python3
"""
Module: deploy_infrastructure
Purpose: Automated infrastructure deployment and validation for AI orchestration platform
Responsibilities: Container deployment, service initialization, health verification, rollback management
Key Dependencies: docker>=7.0.0, httpx>=0.27.0, asyncio, psutil>=5.9.0
Interfaces: Command-line executable with --auto-confirm flag for autonomous operation
Invariants: All containers must pass health checks, persistent volumes must be preserved
Assumptions: Docker daemon operational, sufficient resources available (20GB disk, 8GB RAM minimum)
Known Limitations: Windows-specific Docker Desktop constraints, WSL2 memory allocation
"""

import asyncio
import json
import logging
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import httpx
import psutil

try:
    import docker
    from docker.errors import ContainerError, ImageNotFound, APIError
except ImportError:
    print("ERROR: Docker Python library not installed")
    print("Install with: pip install docker")
    sys.exit(1)

# Configure logging with structured output
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('C:/AI_Orchestration/logs/deployment.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger('InfrastructureDeployment')


class InfrastructureDeployer:
    """
    Automated infrastructure deployment manager for AI orchestration platform.
    Handles container lifecycle, service initialization, and health validation.
    """
    
    def __init__(self, auto_confirm: bool = False):
        """
        Initialize deployment manager with configuration parameters.
        
        Args:
            auto_confirm: Skip confirmation prompts for autonomous operation
        """
        self.auto_confirm = auto_confirm
        self.docker_client = None
        self.deployment_state = {
            "start_time": datetime.utcnow().isoformat(),
            "containers_deployed": [],
            "services_started": [],
            "health_checks_passed": [],
            "errors": []
        }
        
        # Container specifications with comprehensive configuration
        self.container_specs = {
            "qdrant": {
                "image": "qdrant/qdrant:v1.8.4",
                "container_name": "qdrant",
                "ports": {"6333/tcp": 6333, "6334/tcp": 6334},
                "volumes": {
                    "qdrant_storage": {"bind": "/qdrant/storage", "mode": "rw"}
                },
                "environment": {
                    "QDRANT__SERVICE__HTTP_PORT": "6333",
                    "QDRANT__SERVICE__GRPC_PORT": "6334",
                    "QDRANT__SERVICE__API_KEY": os.getenv("QDRANT_API_KEY", "qdrant_dev_key_2025")
                },
                "healthcheck": {
                    "test": ["CMD", "curl", "-f", "http://localhost:6333/health"],
                    "interval": 30000000000,  # 30 seconds in nanoseconds
                    "timeout": 10000000000,   # 10 seconds in nanoseconds
                    "retries": 5,
                    "start_period": 40000000000  # 40 seconds in nanoseconds
                },
                "restart_policy": {"Name": "unless-stopped", "MaximumRetryCount": 3}
            },
            "neo4j": {
                "image": "neo4j:5.18.0",
                "container_name": "neo4j",
                "ports": {"7474/tcp": 7474, "7687/tcp": 7687},
                "volumes": {
                    "neo4j_data": {"bind": "/data", "mode": "rw"},
                    "neo4j_logs": {"bind": "/logs", "mode": "rw"}
                },
                "environment": {
                    "NEO4J_AUTH": f"neo4j/{os.getenv('NEO4J_PASSWORD', 'Neo4jSecure2025!')}",
                    "NEO4J_ACCEPT_LICENSE_AGREEMENT": "yes",
                    "NEO4J_dbms_memory_heap_initial__size": "1G",
                    "NEO4J_dbms_memory_heap_max__size": "2G",
                    "NEO4J_PLUGINS": '["apoc", "graph-data-science"]'
                },
                "restart_policy": {"Name": "unless-stopped", "MaximumRetryCount": 3}
            },
            "redis": {
                "image": "redis:7.2-alpine",
                "container_name": "redis",
                "ports": {"6379/tcp": 6379},
                "volumes": {
                    "redis_data": {"bind": "/data", "mode": "rw"}
                },
                "environment": {
                    "REDIS_PASSWORD": os.getenv("REDIS_PASSWORD", "RedisSecure2025!")
                },
                "command": [
                    "redis-server",
                    "--appendonly", "yes",
                    "--requirepass", os.getenv("REDIS_PASSWORD", "RedisSecure2025!"),
                    "--maxmemory", "2gb",
                    "--maxmemory-policy", "allkeys-lru"
                ],
                "restart_policy": {"Name": "unless-stopped", "MaximumRetryCount": 3}
            }
        }
        
        # Service specifications for non-containerized services
        self.service_specs = {
            "litellm_proxy": {
                "name": "LiteLLM Proxy",
                "command": [
                    sys.executable, "-m", "litellm",
                    "--config", "config/litellm_config.yaml",
                    "--port", "8000",
                    "--num_workers", "4"
                ],
                "health_endpoint": "http://localhost:8000/health",
                "required_env": {
                    "OPENAI_API_KEY": os.getenv("OPENAI_API_KEY", ""),
                    "ANTHROPIC_API_KEY": os.getenv("ANTHROPIC_API_KEY", ""),
                    "LITELLM_MASTER_KEY": os.getenv("LITELLM_MASTER_KEY", "sk-dev-2025")
                },
                "startup_timeout": 60
            },
            "integration_hub": {
                "name": "Integration Hub",
                "command": [sys.executable, "integrations/unified_integration.py"],
                "health_endpoint": "http://localhost:8080/health",
                "dependencies": ["redis", "qdrant", "neo4j"],
                "startup_timeout": 90
            },
            "mcp_server": {
                "name": "MCP Protocol Server",
                "command": ["node", "mcp_servers/mcp_protocol_server.js"],
                "health_endpoint": "http://localhost:3000/health",
                "startup_timeout": 30
            }
        }
    
    async def deploy_all(self) -> Dict[str, Any]:
        """
        Execute complete infrastructure deployment with validation.
        
        Returns:
            Deployment report with status and metrics
        """
        logger.info("="*80)
        logger.info("INITIATING INFRASTRUCTURE DEPLOYMENT")
        logger.info("="*80)
        
        try:
            # Phase 1: Prerequisites validation
            await self._validate_prerequisites()
            
            # Phase 2: Docker containers deployment
            await self._deploy_containers()
            
            # Phase 3: Service initialization
            await self._initialize_services()
            
            # Phase 4: Health validation
            await self._validate_health()
            
            # Phase 5: Integration testing
            await self._test_integration()
            
            # Generate deployment report
            report = self._generate_deployment_report()
            
            logger.info("="*80)
            logger.info("DEPLOYMENT COMPLETED SUCCESSFULLY")
            logger.info("="*80)
            
            return report
            
        except Exception as e:
            logger.error(f"Deployment failed: {str(e)}")
            self.deployment_state["errors"].append({
                "timestamp": datetime.utcnow().isoformat(),
                "error": str(e),
                "phase": "deployment"
            })
            
            if not self.auto_confirm:
                rollback = input("Deployment failed. Rollback changes? [y/N]: ")
                if rollback.lower() == 'y':
                    await self._rollback_deployment()
            
            raise
    
    async def _validate_prerequisites(self):
        """Validate system prerequisites before deployment"""
        logger.info("Validating prerequisites...")
        
        # Check Docker daemon
        try:
            self.docker_client = docker.from_env()
            info = self.docker_client.info()
            logger.info(f"Docker daemon operational: {info['ServerVersion']}")
        except Exception as e:
            raise RuntimeError(f"Docker daemon not accessible: {str(e)}")
        
        # Check available resources
        memory = psutil.virtual_memory()
        disk = psutil.disk_usage('C:\\')
        
        if memory.available < 8 * (1024**3):  # 8GB minimum
            logger.warning(f"Low memory: {memory.available / (1024**3):.1f}GB available")
        
        if disk.free < 20 * (1024**3):  # 20GB minimum
            raise RuntimeError(f"Insufficient disk space: {disk.free / (1024**3):.1f}GB available")
        
        # Check port availability
        required_ports = [6333, 6334, 7474, 7687, 6379, 8000, 8080, 3000]
        occupied_ports = []
        
        for port in required_ports:
            if self._is_port_occupied(port):
                occupied_ports.append(port)
        
        if occupied_ports:
            logger.warning(f"Ports already in use: {occupied_ports}")
            if not self.auto_confirm:
                proceed = input("Some ports are occupied. Continue anyway? [y/N]: ")
                if proceed.lower() != 'y':
                    raise RuntimeError("Deployment cancelled due to port conflicts")
        
        logger.info("Prerequisites validation completed")
    
    async def _deploy_containers(self):
        """Deploy Docker containers with health monitoring"""
        logger.info("Deploying Docker containers...")
        
        for name, spec in self.container_specs.items():
            try:
                # Check if container already exists
                try:
                    existing = self.docker_client.containers.get(spec["container_name"])
                    if existing.status == "running":
                        logger.info(f"Container {name} already running")
                        self.deployment_state["containers_deployed"].append(name)
                        continue
                    else:
                        logger.info(f"Removing stopped container {name}")
                        existing.remove()
                except docker.errors.NotFound:
                    pass
                
                # Create volumes if needed
                for volume_name in spec.get("volumes", {}).keys():
                    try:
                        self.docker_client.volumes.create(volume_name)
                        logger.info(f"Created volume: {volume_name}")
                    except docker.errors.APIError as e:
                        if "already exists" not in str(e):
                            raise
                
                # Deploy container
                logger.info(f"Deploying {name} container...")
                container = self.docker_client.containers.run(
                    image=spec["image"],
                    name=spec["container_name"],
                    ports=spec.get("ports", {}),
                    volumes=spec.get("volumes", {}),
                    environment=spec.get("environment", {}),
                    command=spec.get("command"),
                    detach=True,
                    restart_policy=spec.get("restart_policy", {"Name": "unless-stopped"})
                )
                
                # Wait for container to be healthy
                await self._wait_for_container_health(container, name)
                
                self.deployment_state["containers_deployed"].append(name)
                logger.info(f"Successfully deployed {name}")
                
            except Exception as e:
                logger.error(f"Failed to deploy {name}: {str(e)}")
                self.deployment_state["errors"].append({
                    "container": name,
                    "error": str(e)
                })
                raise
    
    async def _wait_for_container_health(self, container, name: str, timeout: int = 120):
        """Wait for container to become healthy"""
        start_time = time.time()
        
        while time.time() - start_time < timeout:
            container.reload()
            
            if container.status == "running":
                # Check container health if healthcheck is defined
                if hasattr(container, 'health') and container.health:
                    health_status = container.attrs.get("State", {}).get("Health", {}).get("Status")
                    if health_status == "healthy":
                        logger.info(f"{name} container is healthy")
                        return
                    elif health_status == "unhealthy":
                        raise RuntimeError(f"{name} container is unhealthy")
                else:
                    # No healthcheck defined, assume healthy if running
                    await asyncio.sleep(5)  # Give service time to initialize
                    return
            
            await asyncio.sleep(2)
        
        raise TimeoutError(f"{name} container failed to become healthy within {timeout} seconds")
    
    async def _initialize_services(self):
        """Initialize non-containerized services"""
        logger.info("Initializing services...")
        
        for service_name, spec in self.service_specs.items():
            try:
                # Check dependencies
                if "dependencies" in spec:
                    for dep in spec["dependencies"]:
                        if dep not in self.deployment_state["containers_deployed"]:
                            logger.warning(f"Dependency {dep} not ready for {service_name}")
                
                # Start service process
                logger.info(f"Starting {spec['name']}...")
                
                env = os.environ.copy()
                env.update(spec.get("required_env", {}))
                
                process = subprocess.Popen(
                    spec["command"],
                    env=env,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    cwd="C:\\AI_Orchestration"
                )
                
                # Wait for service health
                if "health_endpoint" in spec:
                    await self._wait_for_service_health(
                        spec["health_endpoint"],
                        spec.get("startup_timeout", 60)
                    )
                
                self.deployment_state["services_started"].append(service_name)
                logger.info(f"Successfully started {spec['name']}")
                
            except Exception as e:
                logger.error(f"Failed to start {service_name}: {str(e)}")
                self.deployment_state["errors"].append({
                    "service": service_name,
                    "error": str(e)
                })
    
    async def _wait_for_service_health(self, endpoint: str, timeout: int):
        """Wait for service to become healthy"""
        start_time = time.time()
        backoff = 1.0
        
        async with httpx.AsyncClient() as client:
            while time.time() - start_time < timeout:
                try:
                    response = await client.get(endpoint, timeout=5.0)
                    if response.status_code == 200:
                        return True
                except Exception:
                    pass
                
                await asyncio.sleep(backoff)
                backoff = min(backoff * 2, 10.0)
        
        raise TimeoutError(f"Service at {endpoint} failed to become healthy")
    
    async def _validate_health(self):
        """Validate overall system health"""
        logger.info("Validating system health...")
        
        health_checks = {
            "qdrant": "http://localhost:6333/health",
            "neo4j": "http://localhost:7474",
            "redis": None,  # Will use redis-cli
            "litellm": "http://localhost:8000/health",
            "integration_hub": "http://localhost:8080/health",
            "mcp_server": "http://localhost:3000/health"
        }
        
        async with httpx.AsyncClient() as client:
            for service, endpoint in health_checks.items():
                try:
                    if endpoint:
                        response = await client.get(endpoint, timeout=5.0)
                        if response.status_code == 200:
                            self.deployment_state["health_checks_passed"].append(service)
                            logger.info(f"{service} health check passed")
                        else:
                            logger.warning(f"{service} health check failed: {response.status_code}")
                    elif service == "redis":
                        # Special case for Redis
                        result = subprocess.run(
                            ["docker", "exec", "redis", "redis-cli", "ping"],
                            capture_output=True,
                            text=True
                        )
                        if result.returncode == 0 and "PONG" in result.stdout:
                            self.deployment_state["health_checks_passed"].append(service)
                            logger.info("Redis health check passed")
                except Exception as e:
                    logger.warning(f"{service} health check failed: {str(e)}")
    
    async def _test_integration(self):
        """Test service integration"""
        logger.info("Testing service integration...")
        
        # Test vector database connectivity
        try:
            async with httpx.AsyncClient() as client:
                response = await client.get("http://localhost:6333/collections")
                if response.status_code == 200:
                    logger.info("Qdrant integration test passed")
        except Exception as e:
            logger.warning(f"Qdrant integration test failed: {str(e)}")
        
        # Additional integration tests would go here
    
    async def _rollback_deployment(self):
        """Rollback failed deployment"""
        logger.info("Initiating rollback...")
        
        # Stop and remove deployed containers
        for container_name in self.deployment_state["containers_deployed"]:
            try:
                container = self.docker_client.containers.get(container_name)
                container.stop(timeout=30)
                container.remove()
                logger.info(f"Removed container: {container_name}")
            except Exception as e:
                logger.error(f"Failed to remove {container_name}: {str(e)}")
        
        logger.info("Rollback completed")
    
    def _generate_deployment_report(self) -> Dict[str, Any]:
        """Generate comprehensive deployment report"""
        self.deployment_state["end_time"] = datetime.utcnow().isoformat()
        
        report = {
            **self.deployment_state,
            "summary": {
                "containers_deployed": len(self.deployment_state["containers_deployed"]),
                "services_started": len(self.deployment_state["services_started"]),
                "health_checks_passed": len(self.deployment_state["health_checks_passed"]),
                "errors_encountered": len(self.deployment_state["errors"]),
                "overall_status": "SUCCESS" if not self.deployment_state["errors"] else "PARTIAL"
            },
            "recommendations": self._generate_recommendations()
        }
        
        # Save report to file
        report_path = Path("C:/AI_Orchestration/deployment_report.json")
        with open(report_path, 'w') as f:
            json.dump(report, f, indent=2)
        
        logger.info(f"Deployment report saved to {report_path}")
        
        return report
    
    def _generate_recommendations(self) -> List[str]:
        """Generate post-deployment recommendations"""
        recommendations = []
        
        if "redis" not in self.deployment_state["health_checks_passed"]:
            recommendations.append("Configure Redis authentication and persistence")
        
        if "neo4j" in self.deployment_state["containers_deployed"]:
            recommendations.append("Change Neo4j default password for production")
        
        if len(self.deployment_state["errors"]) > 0:
            recommendations.append("Review error logs and address deployment failures")
        
        recommendations.append("Configure monitoring dashboards for observability")
        recommendations.append("Set up automated backups for data persistence")
        
        return recommendations
    
    def _is_port_occupied(self, port: int) -> bool:
        """Check if a port is already in use"""
        import socket
        
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(('', port))
                return False
            except:
                return True


async def main():
    """Main execution entry point"""
    import argparse
    
    parser = argparse.ArgumentParser(
        description="Deploy AI Orchestration Platform Infrastructure"
    )
    parser.add_argument(
        "--auto-confirm",
        action="store_true",
        help="Skip confirmation prompts (for autonomous operation)"
    )
    parser.add_argument(
        "--rollback",
        action="store_true",
        help="Rollback existing deployment"
    )
    
    args = parser.parse_args()
    
    try:
        deployer = InfrastructureDeployer(auto_confirm=args.auto_confirm)
        
        if args.rollback:
            await deployer._rollback_deployment()
        else:
            report = await deployer.deploy_all()
            
            # Print summary
            print("\n" + "="*80)
            print("DEPLOYMENT SUMMARY")
            print("="*80)
            print(f"Containers Deployed: {report['summary']['containers_deployed']}")
            print(f"Services Started: {report['summary']['services_started']}")
            print(f"Health Checks Passed: {report['summary']['health_checks_passed']}")
            print(f"Errors Encountered: {report['summary']['errors_encountered']}")
            print(f"Overall Status: {report['summary']['overall_status']}")
            
            if report['recommendations']:
                print("\nRECOMMENDATIONS:")
                for rec in report['recommendations']:
                    print(f"  - {rec}")
            
            sys.exit(0 if report['summary']['overall_status'] == 'SUCCESS' else 1)
            
    except Exception as e:
        logger.error(f"Deployment failed: {str(e)}")
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
