#!/usr/bin/env python3
"""
Startup script for AI Orchestration Platform services
Initializes and validates all core components
"""

import asyncio
import logging
import sys
from typing import Dict, Any

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

async def initialize_orchestrator():
    """Initialize LangGraph Orchestrator"""
    try:
        from orchestrator.langgraph_orchestrator import LangGraphOrchestrator

        # Create orchestrator with basic config
        orchestrator = LangGraphOrchestrator(redis_url="redis://localhost:6379")
        logger.info("LangGraphOrchestrator initialized successfully")
        return orchestrator
    except Exception as e:
        logger.error(f"Failed to initialize LangGraphOrchestrator: {e}")
        return None

async def initialize_knowledge_base():
    """Initialize Hybrid Knowledge Base"""
    try:
        from knowledge_base.hybrid_knowledge_base import HybridKnowledgeBase

        # Create knowledge base with correct parameters
        knowledge_base = HybridKnowledgeBase(
            qdrant_host="localhost",
            qdrant_port=6333,
            neo4j_uri="bolt://localhost:7687",
            neo4j_user="neo4j",
            neo4j_password="testpass123"
        )
        logger.info("HybridKnowledgeBase initialized successfully")
        return knowledge_base
    except Exception as e:
        logger.error(f"Failed to initialize HybridKnowledgeBase: {e}")
        return None

async def initialize_security_manager():
    """Initialize Security Manager"""
    try:
        from security.security_manager import SecurityManager

        # Create security manager with basic config
        security_manager = SecurityManager()
        logger.info("SecurityManager initialized successfully")
        return security_manager
    except Exception as e:
        logger.error(f"Failed to initialize SecurityManager: {e}")
        return None

async def initialize_mcp_server():
    """Initialize MCP Protocol Server"""
    try:
        from mcp_servers.mcp_protocol_server import MCPServer

        # Create MCP server
        mcp_server = MCPServer(host="localhost", port=8765)
        logger.info("MCPServer initialized successfully")
        return mcp_server
    except Exception as e:
        logger.error(f"Failed to initialize MCPServer: {e}")
        return None

async def initialize_sandbox_manager():
    """Initialize Sandbox Manager"""
    try:
        from sandboxes.sandbox_manager import SandboxManager

        # Create sandbox manager
        sandbox_manager = SandboxManager()
        logger.info("SandboxManager initialized successfully")
        return sandbox_manager
    except Exception as e:
        logger.error(f"Failed to initialize SandboxManager: {e}")
        return None

async def start_all_services():
    """Start and validate all core services"""
    logger.info("Starting AI Orchestration Platform services...")

    services = {}

    # Initialize core services
    services['orchestrator'] = await initialize_orchestrator()
    services['knowledge_base'] = await initialize_knowledge_base()
    services['security_manager'] = await initialize_security_manager()
    services['mcp_server'] = await initialize_mcp_server()
    services['sandbox_manager'] = await initialize_sandbox_manager()

    # Count successful initializations
    successful = sum(1 for service in services.values() if service is not None)
    total = len(services)

    logger.info(f"Service initialization completed: {successful}/{total} services started")

    if successful == total:
        logger.info("✅ All services initialized successfully!")
        return services
    else:
        failed_services = [name for name, service in services.items() if service is None]
        logger.warning(f"❌ Failed services: {failed_services}")
        return services

async def validate_service_health():
    """Validate that services are responding"""
    logger.info("Validating service health...")

    health_checks = {
        'redis': False,
        'qdrant': False,
        'neo4j': False
    }

    # Test Redis
    try:
        import redis.asyncio as redis
        r = redis.Redis.from_url('redis://localhost:6379')
        await r.ping()
        health_checks['redis'] = True
        await r.aclose()
    except Exception as e:
        logger.error(f"Redis health check failed: {e}")

    # Test Qdrant
    try:
        from qdrant_client import QdrantClient
        client = QdrantClient(url='http://localhost:6333', check_compatibility=False)
        collections = client.get_collections()
        health_checks['qdrant'] = True
    except Exception as e:
        logger.error(f"Qdrant health check failed: {e}")

    # Test Neo4j
    try:
        from neo4j import AsyncGraphDatabase
        async with AsyncGraphDatabase.driver('bolt://localhost:7687', auth=('neo4j', 'testpass123')) as driver:
            async with driver.session() as session:
                result = await session.run('RETURN 1 as test')
                await result.single()
                health_checks['neo4j'] = True
    except Exception as e:
        logger.error(f"Neo4j health check failed: {e}")

    healthy_services = sum(health_checks.values())
    total_services = len(health_checks)

    logger.info(f"Health check results: {healthy_services}/{total_services} services healthy")

    for service, status in health_checks.items():
        status_symbol = "✅" if status else "❌"
        logger.info(f"  {status_symbol} {service}")

    return health_checks

if __name__ == "__main__":
    async def main():
        logger.info("🚀 AI Orchestration Platform Startup")

        # Validate infrastructure health
        health_status = await validate_service_health()

        if not all(health_status.values()):
            logger.error("Infrastructure services not healthy. Please check Docker containers.")
            sys.exit(1)

        # Start application services
        services = await start_all_services()

        # Final validation
        successful_services = sum(1 for service in services.values() if service is not None)
        if successful_services == len(services):
            logger.info("🎉 All services started successfully! Platform is ready.")

            # Keep services running
            logger.info("Services running... Press Ctrl+C to stop")
            try:
                while True:
                    await asyncio.sleep(1)
            except KeyboardInterrupt:
                logger.info("Shutting down services...")
        else:
            logger.error("Some services failed to start. Check logs above.")
            sys.exit(1)

    asyncio.run(main())