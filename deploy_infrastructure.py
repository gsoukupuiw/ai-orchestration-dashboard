#!/usr/bin/env python3
"""
Infrastructure Deployment Automation
Deploys and validates all required infrastructure components for production readiness
"""

import asyncio
import docker
import time
import httpx
import psutil
import json
import logging
import os
from datetime import datetime
from typing import Dict, List, Any, Optional

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class InfrastructureDeployer:
    """Automated infrastructure deployment and validation"""

    def __init__(self):
        self.docker_client = docker.from_env()
        self.deployed_containers = []
        self.deployment_results = {}

        # Required infrastructure components
        self.required_containers = [
            {
                "name": "qdrant",
                "image": "qdrant/qdrant:latest",
                "ports": {"6333/tcp": 6333, "6334/tcp": 6334},
                "volumes": {"qdrant_storage": "/qdrant/storage"},
                "environment": {
                    "QDRANT__SERVICE__API_KEY": os.getenv("QDRANT_API_KEY", "dev_qdrant_e8f3b2a1")
                },
                "health_endpoint": "http://localhost:6333",
                "startup_timeout": 60
            },
            {
                "name": "neo4j",
                "image": "neo4j:5.18.0",
                "ports": {"7474/tcp": 7474, "7687/tcp": 7687},
                "volumes": {"neo4j_data": "/data", "neo4j_logs": "/logs"},
                "environment": {
                    "NEO4J_AUTH": f"neo4j/{os.getenv('NEO4J_PASSWORD', 'dev_neo4j_7a5c3e9b')}",
                    "NEO4J_PLUGINS": '["graph-data-science", "apoc"]',
                    "NEO4J_dbms_memory_heap_max__size": "1G",
                    "NEO4J_dbms_memory_pagecache_size": "512M"
                },
                "health_endpoint": "http://localhost:7474",
                "startup_timeout": 90
            },
            {
                "name": "redis",
                "image": "redis:7-alpine",
                "ports": {"6379/tcp": 6379},
                "volumes": {"redis_data": "/data"},
                "command": ["redis-server", "--appendonly", "yes", "--requirepass", os.getenv("REDIS_PASSWORD", "dev_redis_9f2d8e4a")],
                "health_endpoint": "redis://localhost:6379",
                "startup_timeout": 30
            }
        ]

    async def deploy_all(self) -> Dict[str, Any]:
        """Deploy all required infrastructure components"""
        logger.info("Starting infrastructure deployment...")

        start_time = time.time()
        deployment_summary = {
            "timestamp": datetime.now().isoformat(),
            "total_containers": len(self.required_containers),
            "deployed_successfully": 0,
            "failed_deployments": 0,
            "containers": {},
            "total_time_seconds": 0
        }

        # Create required Docker volumes first
        await self.create_volumes()

        # Deploy each container
        for container_config in self.required_containers:
            container_name = container_config["name"]
            logger.info(f"Deploying {container_name}...")

            try:
                container_result = await self.deploy_container(container_config)
                deployment_summary["containers"][container_name] = container_result

                if container_result["status"] == "success":
                    deployment_summary["deployed_successfully"] += 1
                    logger.info(f"SUCCESS: {container_name} deployed successfully")
                else:
                    deployment_summary["failed_deployments"] += 1
                    logger.error(f"FAILED: {container_name} deployment failed: {container_result['error']}")

            except Exception as e:
                logger.error(f"❌ Unexpected error deploying {container_name}: {e}")
                deployment_summary["containers"][container_name] = {
                    "status": "error",
                    "error": str(e)
                }
                deployment_summary["failed_deployments"] += 1

        deployment_summary["total_time_seconds"] = time.time() - start_time

        # Validate overall deployment
        if deployment_summary["deployed_successfully"] == deployment_summary["total_containers"]:
            logger.info("🎉 All infrastructure components deployed successfully!")
            deployment_summary["overall_status"] = "SUCCESS"
        else:
            logger.error(f"⚠️ Deployment incomplete: {deployment_summary['failed_deployments']} failures")
            deployment_summary["overall_status"] = "PARTIAL_FAILURE"

        # Save deployment results
        with open('infrastructure_deployment_results.json', 'w') as f:
            json.dump(deployment_summary, f, indent=2)

        return deployment_summary

    async def create_volumes(self):
        """Create required Docker volumes"""
        required_volumes = ["qdrant_storage", "neo4j_data", "neo4j_logs", "redis_data"]

        for volume_name in required_volumes:
            try:
                # Check if volume already exists
                existing_volumes = [v.name for v in self.docker_client.volumes.list()]
                if volume_name not in existing_volumes:
                    self.docker_client.volumes.create(name=volume_name)
                    logger.info(f"Created volume: {volume_name}")
                else:
                    logger.info(f"Volume already exists: {volume_name}")
            except Exception as e:
                logger.warning(f"⚠️ Volume creation warning for {volume_name}: {e}")

    async def deploy_container(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """Deploy a single container with health validation"""
        container_name = config["name"]

        try:
            # Check if container already exists
            existing_containers = [c.name for c in self.docker_client.containers.list(all=True)]
            if container_name in existing_containers:
                logger.info(f"🔄 Container {container_name} already exists, removing...")
                existing_container = self.docker_client.containers.get(container_name)
                existing_container.stop()
                existing_container.remove()

            # Pull image if not present
            logger.info(f"🔽 Pulling image: {config['image']}")
            self.docker_client.images.pull(config["image"])

            # Prepare container arguments
            container_args = {
                "image": config["image"],
                "name": container_name,
                "ports": config["ports"],
                "volumes": config["volumes"],
                "environment": config.get("environment", {}),
                "detach": True,
                "restart_policy": {"Name": "unless-stopped"}
            }

            # Add command if specified
            if "command" in config:
                container_args["command"] = config["command"]

            # Create and start container
            container = self.docker_client.containers.run(**container_args)
            self.deployed_containers.append(container)

            logger.info(f"🏃 Container {container_name} started, waiting for health check...")

            # Wait for container to be healthy
            health_result = await self.wait_for_health(config)

            if health_result["healthy"]:
                return {
                    "status": "success",
                    "container_id": container.id,
                    "health_check": health_result,
                    "ports": config["ports"]
                }
            else:
                return {
                    "status": "unhealthy",
                    "container_id": container.id,
                    "health_check": health_result,
                    "error": "Health check failed"
                }

        except Exception as e:
            logger.error(f"❌ Error deploying {container_name}: {e}")
            return {
                "status": "error",
                "error": str(e)
            }

    async def wait_for_health(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """Wait for container to become healthy"""
        container_name = config["name"]
        health_endpoint = config.get("health_endpoint")
        timeout = config.get("startup_timeout", 60)

        start_time = time.time()

        while (time.time() - start_time) < timeout:
            try:
                if container_name == "qdrant":
                    # Check Qdrant health
                    async with httpx.AsyncClient() as client:
                        response = await client.get(f"{health_endpoint}/", timeout=5)
                        if response.status_code == 200:
                            logger.info(f"✅ {container_name} health check passed")
                            return {"healthy": True, "response_code": response.status_code}

                elif container_name == "neo4j":
                    # Check Neo4j health
                    async with httpx.AsyncClient() as client:
                        response = await client.get(f"{health_endpoint}/", timeout=5)
                        if response.status_code == 200:
                            logger.info(f"✅ {container_name} health check passed")
                            return {"healthy": True, "response_code": response.status_code}

                elif container_name == "redis":
                    # Check Redis health (simple TCP connection)
                    import socket
                    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                    sock.settimeout(5)
                    result = sock.connect_ex(("localhost", 6379))
                    sock.close()
                    if result == 0:
                        logger.info(f"✅ {container_name} health check passed")
                        return {"healthy": True, "tcp_connection": "successful"}

            except Exception as e:
                logger.debug(f"🔄 {container_name} not ready yet: {e}")

            await asyncio.sleep(5)

        logger.warning(f"⚠️ {container_name} health check timeout after {timeout}s")
        return {"healthy": False, "error": "Health check timeout"}

    async def validate_connectivity(self) -> Dict[str, Any]:
        """Validate connectivity to all deployed services"""
        logger.info("🔍 Validating service connectivity...")

        connectivity_results = {}

        # Test Qdrant
        try:
            async with httpx.AsyncClient() as client:
                response = await client.get("http://localhost:6333/collections", timeout=10)
                connectivity_results["qdrant"] = {
                    "status": "connected",
                    "response_code": response.status_code
                }
        except Exception as e:
            connectivity_results["qdrant"] = {
                "status": "failed",
                "error": str(e)
            }

        # Test Neo4j
        try:
            async with httpx.AsyncClient() as client:
                response = await client.get("http://localhost:7474/db/system/", timeout=10)
                connectivity_results["neo4j"] = {
                    "status": "connected",
                    "response_code": response.status_code
                }
        except Exception as e:
            connectivity_results["neo4j"] = {
                "status": "failed",
                "error": str(e)
            }

        # Test Redis
        try:
            import redis
            r = redis.Redis(host='localhost', port=6379, password=os.getenv("REDIS_PASSWORD", "dev_redis_9f2d8e4a"), decode_responses=True)
            r.ping()
            connectivity_results["redis"] = {
                "status": "connected",
                "ping_response": "PONG"
            }
        except Exception as e:
            connectivity_results["redis"] = {
                "status": "failed",
                "error": str(e)
            }

        return connectivity_results

    async def cleanup_on_failure(self):
        """Clean up deployed containers if deployment fails"""
        logger.info("🧹 Cleaning up failed deployment...")

        for container in self.deployed_containers:
            try:
                container.stop()
                container.remove()
                logger.info(f"🗑️ Removed container: {container.name}")
            except Exception as e:
                logger.warning(f"⚠️ Failed to remove container {container.name}: {e}")

    def get_deployment_status(self) -> Dict[str, Any]:
        """Get current deployment status"""
        try:
            containers = self.docker_client.containers.list()
            our_containers = [c for c in containers if c.name in ["qdrant", "neo4j", "redis"]]

            status = {
                "total_required": 3,
                "currently_running": len(our_containers),
                "containers": {}
            }

            for container in our_containers:
                status["containers"][container.name] = {
                    "id": container.id,
                    "status": container.status,
                    "ports": container.ports
                }

            return status
        except Exception as e:
            return {"error": str(e)}

async def main():
    """Main deployment execution"""
    deployer = InfrastructureDeployer()

    try:
        # Deploy all infrastructure
        deployment_results = await deployer.deploy_all()

        # Validate connectivity
        if deployment_results["overall_status"] == "SUCCESS":
            connectivity_results = await deployer.validate_connectivity()
            deployment_results["connectivity_validation"] = connectivity_results

            # Print summary
            print(f"\n🎯 INFRASTRUCTURE DEPLOYMENT SUMMARY")
            print(f"=====================================")
            print(f"Status: {deployment_results['overall_status']}")
            print(f"Containers Deployed: {deployment_results['deployed_successfully']}/{deployment_results['total_containers']}")
            print(f"Total Time: {deployment_results['total_time_seconds']:.2f}s")

            print(f"\n📊 CONNECTIVITY VALIDATION:")
            for service, result in connectivity_results.items():
                status_emoji = "✅" if result["status"] == "connected" else "❌"
                print(f"  {status_emoji} {service.upper()}: {result['status']}")

            if all(r["status"] == "connected" for r in connectivity_results.values()):
                print(f"\n🎉 All services are operational and ready!")
                return True
            else:
                print(f"\n⚠️ Some services failed connectivity validation")
                return False
        else:
            print(f"\n❌ Infrastructure deployment failed")
            return False

    except Exception as e:
        logger.error(f"❌ Deployment failed with exception: {e}")
        await deployer.cleanup_on_failure()
        return False

if __name__ == "__main__":
    success = asyncio.run(main())
    exit(0 if success else 1)