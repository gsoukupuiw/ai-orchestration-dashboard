#!/usr/bin/env python3
"""
Simple Infrastructure Deployment
Direct Docker commands to deploy required containers
"""

import subprocess
import time
import json
import logging
import os
from datetime import datetime

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def run_command(cmd):
    """Run a shell command and return result"""
    try:
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        return result.returncode == 0, result.stdout, result.stderr
    except Exception as e:
        return False, "", str(e)

def deploy_qdrant():
    """Deploy Qdrant vector database"""
    logger.info("Deploying Qdrant...")

    # Remove existing container
    run_command("docker rm -f qdrant")

    # Create volume
    run_command("docker volume create qdrant_storage")

    # Deploy Qdrant
    cmd = """docker run -d --name qdrant \
        -p 6333:6333 -p 6334:6334 \
        -v qdrant_storage:/qdrant/storage \
        -e QDRANT__SERVICE__API_KEY=${QDRANT_API_KEY:-dev_qdrant_e8f3b2a1} \
        --restart unless-stopped \
        qdrant/qdrant:latest"""

    success, stdout, stderr = run_command(cmd)

    if success:
        logger.info("Qdrant container started successfully")

        # Wait for health check
        for i in range(12):  # 60 seconds max
            time.sleep(5)
            health_success, _, _ = run_command("curl -f http://localhost:6333/ > /dev/null 2>&1")
            if health_success:
                logger.info("Qdrant health check passed")
                return True
            logger.info(f"Waiting for Qdrant... ({i+1}/12)")

        logger.error("Qdrant health check timeout")
        return False
    else:
        logger.error(f"Failed to deploy Qdrant: {stderr}")
        return False

def deploy_neo4j():
    """Deploy Neo4j graph database"""
    logger.info("Deploying Neo4j...")

    # Remove existing container
    run_command("docker rm -f neo4j")

    # Create volumes
    run_command("docker volume create neo4j_data")
    run_command("docker volume create neo4j_logs")

    # Deploy Neo4j
    cmd = """docker run -d --name neo4j \
        -p 7474:7474 -p 7687:7687 \
        -v neo4j_data:/data \
        -v neo4j_logs:/logs \
        -e NEO4J_AUTH=neo4j/${NEO4J_PASSWORD:-dev_neo4j_7a5c3e9b} \
        -e NEO4J_PLUGINS='["graph-data-science", "apoc"]' \
        -e NEO4J_dbms_memory_heap_max__size=1G \
        -e NEO4J_dbms_memory_pagecache_size=512M \
        --restart unless-stopped \
        neo4j:5.18.0"""

    success, stdout, stderr = run_command(cmd)

    if success:
        logger.info("Neo4j container started successfully")

        # Wait for health check
        for i in range(18):  # 90 seconds max
            time.sleep(5)
            health_success, _, _ = run_command("curl -f http://localhost:7474/ > /dev/null 2>&1")
            if health_success:
                logger.info("Neo4j health check passed")
                return True
            logger.info(f"Waiting for Neo4j... ({i+1}/18)")

        logger.error("Neo4j health check timeout")
        return False
    else:
        logger.error(f"Failed to deploy Neo4j: {stderr}")
        return False

def deploy_redis():
    """Deploy Redis cache"""
    logger.info("Deploying Redis...")

    # Remove existing container
    run_command("docker rm -f redis")

    # Create volume
    run_command("docker volume create redis_data")

    # Deploy Redis
    cmd = """docker run -d --name redis \
        -p 6379:6379 \
        -v redis_data:/data \
        --restart unless-stopped \
        redis:7-alpine redis-server --appendonly yes --requirepass ${REDIS_PASSWORD:-dev_redis_9f2d8e4a}"""

    success, stdout, stderr = run_command(cmd)

    if success:
        logger.info("Redis container started successfully")

        # Simple health check - Redis starts quickly
        time.sleep(5)
        redis_password = os.getenv("REDIS_PASSWORD", "dev_redis_9f2d8e4a")
        health_success, _, _ = run_command(f"docker exec redis redis-cli -a {redis_password} ping > /dev/null 2>&1")
        if health_success:
            logger.info("Redis health check passed")
            return True
        else:
            logger.error("Redis health check failed")
            return False
    else:
        logger.error(f"Failed to deploy Redis: {stderr}")
        return False

def main():
    """Deploy all infrastructure components"""
    logger.info("Starting simple infrastructure deployment...")

    start_time = time.time()
    results = {
        "timestamp": datetime.now().isoformat(),
        "deployment_results": {},
        "summary": {}
    }

    # Deploy each service
    services = [
        ("qdrant", deploy_qdrant),
        ("neo4j", deploy_neo4j),
        ("redis", deploy_redis)
    ]

    successful = 0
    failed = 0

    for service_name, deploy_func in services:
        try:
            success = deploy_func()
            results["deployment_results"][service_name] = {
                "status": "success" if success else "failed",
                "deployed_at": datetime.now().isoformat()
            }

            if success:
                successful += 1
                logger.info(f"SUCCESS: {service_name} deployed")
            else:
                failed += 1
                logger.error(f"FAILED: {service_name} deployment failed")

        except Exception as e:
            failed += 1
            logger.error(f"ERROR: {service_name} deployment error: {e}")
            results["deployment_results"][service_name] = {
                "status": "error",
                "error": str(e)
            }

    total_time = time.time() - start_time

    results["summary"] = {
        "total_services": len(services),
        "successful_deployments": successful,
        "failed_deployments": failed,
        "total_time_seconds": total_time,
        "overall_status": "SUCCESS" if failed == 0 else "PARTIAL_SUCCESS" if successful > 0 else "FAILED"
    }

    # Save results
    with open('simple_deployment_results.json', 'w') as f:
        json.dump(results, f, indent=2)

    # Print summary
    print(f"\nINFRASTRUCTURE DEPLOYMENT SUMMARY")
    print(f"==================================")
    print(f"Status: {results['summary']['overall_status']}")
    print(f"Successful: {successful}/{len(services)}")
    print(f"Failed: {failed}")
    print(f"Total Time: {total_time:.2f}s")

    if successful == len(services):
        print(f"\nAll infrastructure components deployed successfully!")
        print(f"Services running:")
        print(f"  - Qdrant: http://localhost:6333")
        print(f"  - Neo4j: http://localhost:7474")
        print(f"  - Redis: localhost:6379")
        return True
    else:
        print(f"\nDeployment completed with {failed} failures")
        return False

if __name__ == "__main__":
    success = main()
    exit(0 if success else 1)