"""
Module: infrastructure_deployment_instructions
Purpose: Provide comprehensive deployment specifications for infrastructure components
Responsibilities: Container orchestration, service initialization, health validation, persistent storage configuration
Key Dependencies: Docker Engine, Docker Compose, Python 3.13+, Node.js 18+
Interfaces: Deployment scripts callable from command line or programmatically
Invariants: All containers must maintain health checks, data persistence must be configured before deployment
Assumptions: Docker daemon operational, sufficient disk space (>20GB), network connectivity available
Known Limitations: Windows-specific path handling, WSL2 memory allocation, Docker Desktop resource constraints
"""

# Infrastructure Deployment Agent Instructions

## Document Classification: INFRASTRUCTURE AUTOMATION DIRECTIVES
**Component Scope**: Database deployment, service initialization, monitoring stack  
**Criticality Level**: MAXIMUM  
**Execution Priority**: IMMEDIATE  

## Section I: Database Container Deployment Specifications

### Deployment Execution Protocol

The infrastructure deployment agent SHALL execute the following deployment sequence with comprehensive validation at each stage:

```python
DEPLOYMENT_SEQUENCE = {
    "phase_1_preparation": {
        "tasks": [
            "Verify Docker daemon operational status",
            "Check available disk space (minimum 20GB required)",
            "Validate network port availability (6333, 7474, 7687, 6379)",
            "Create persistent volume directories"
        ],
        "validation": "All prerequisites satisfied",
        "failure_action": "Abort deployment with detailed diagnostics"
    },
    "phase_2_database_deployment": {
        "tasks": [
            "Deploy Qdrant vector database on port 6333",
            "Deploy Neo4j graph database on ports 7474/7687",
            "Deploy Redis cache on port 6379",
            "Configure persistent volume mounts"
        ],
        "validation": "Health checks passing for all containers",
        "failure_action": "Rollback with container cleanup"
    },
    "phase_3_service_initialization": {
        "tasks": [
            "Start LiteLLM proxy on port 8000",
            "Initialize Integration Hub on port 8080",
            "Launch MCP Protocol Server on port 3000",
            "Verify inter-service communication"
        ],
        "validation": "All health endpoints returning 200 OK",
        "failure_action": "Restart failed services with exponential backoff"
    },
    "phase_4_monitoring_deployment": {
        "tasks": [
            "Deploy Prometheus metrics collector on port 9090",
            "Initialize Grafana dashboards on port 3001",
            "Configure alerting rules",
            "Establish metric scraping endpoints"
        ],
        "validation": "Metrics flowing to Prometheus",
        "failure_action": "Continue with degraded monitoring"
    }
}
```

### Container Configuration Specifications

#### Qdrant Vector Database Configuration

```yaml
container_name: qdrant
image: qdrant/qdrant:v1.8.4
ports:
  - "6333:6333"  # REST API
  - "6334:6334"  # gRPC API
volumes:
  - type: volume
    source: qdrant_storage
    target: /qdrant/storage
    volume:
      driver: local
      driver_opts:
        type: none
        o: bind
        device: C:\AI_Orchestration\data\qdrant
environment:
  QDRANT__SERVICE__HTTP_PORT: 6333
  QDRANT__SERVICE__GRPC_PORT: 6334
  QDRANT__SERVICE__API_KEY: ${QDRANT_API_KEY:-default_dev_key}
  QDRANT__STORAGE__STORAGE_PATH: /qdrant/storage
  QDRANT__STORAGE__SNAPSHOTS_PATH: /qdrant/snapshots
healthcheck:
  test: ["CMD", "curl", "-f", "http://localhost:6333/health"]
  interval: 30s
  timeout: 10s
  retries: 5
  start_period: 40s
deploy:
  resources:
    limits:
      memory: 4G
    reservations:
      memory: 2G
restart_policy:
  condition: unless-stopped
  delay: 5s
  max_attempts: 3
```

#### Neo4j Graph Database Configuration

```yaml
container_name: neo4j
image: neo4j:5.18.0-enterprise
ports:
  - "7474:7474"  # HTTP API
  - "7687:7687"  # Bolt protocol
volumes:
  - neo4j_data:/data
  - neo4j_logs:/logs
  - neo4j_import:/import
  - neo4j_conf:/conf
environment:
  NEO4J_AUTH: neo4j/${NEO4J_PASSWORD:-ComplexPassword123!}
  NEO4J_ACCEPT_LICENSE_AGREEMENT: "yes"
  NEO4J_dbms_memory_heap_initial__size: 1G
  NEO4J_dbms_memory_heap_max__size: 2G
  NEO4J_dbms_memory_pagecache_size: 1G
  NEO4J_PLUGINS: '["apoc", "graph-data-science"]'
  NEO4J_dbms_security_procedures_unrestricted: "apoc.*,gds.*"
  NEO4J_dbms_default__listen__address: 0.0.0.0
  NEO4J_dbms_connector_bolt_listen__address: 0.0.0.0:7687
  NEO4J_dbms_connector_http_listen__address: 0.0.0.0:7474
healthcheck:
  test: ["CMD", "cypher-shell", "-u", "neo4j", "-p", "${NEO4J_PASSWORD}", "RETURN 1"]
  interval: 30s
  timeout: 10s
  retries: 5
  start_period: 60s
```

#### Redis Cache Configuration

```yaml
container_name: redis
image: redis:7.2-alpine
ports:
  - "6379:6379"
volumes:
  - redis_data:/data
  - ./config/redis.conf:/usr/local/etc/redis/redis.conf:ro
command: redis-server /usr/local/etc/redis/redis.conf
environment:
  REDIS_PASSWORD: ${REDIS_PASSWORD:-RedisSecure2025!}
  REDIS_MAXMEMORY: 2gb
  REDIS_MAXMEMORY_POLICY: allkeys-lru
healthcheck:
  test: ["CMD", "redis-cli", "--raw", "AUTH", "${REDIS_PASSWORD}", "&&", "redis-cli", "--raw", "ping"]
  interval: 30s
  timeout: 10s
  retries: 5
```

## Section II: Service Initialization Protocols

### LiteLLM Proxy Initialization

```python
# File: scripts/start_litellm_proxy.py
import os
import subprocess
import time
import httpx
import asyncio
from pathlib import Path

class LiteLLMProxyManager:
    def __init__(self):
        self.config_path = Path("C:/AI_Orchestration/config/litellm_config.yaml")
        self.port = 8000
        self.health_endpoint = f"http://localhost:{self.port}/health"
        self.process = None
        
    async def start(self):
        """Start LiteLLM proxy with comprehensive configuration validation"""
        # Validate configuration file exists
        if not self.config_path.exists():
            raise FileNotFoundError(f"LiteLLM configuration not found: {self.config_path}")
        
        # Set required environment variables
        env = os.environ.copy()
        env.update({
            "OPENAI_API_KEY": os.getenv("OPENAI_API_KEY", ""),
            "ANTHROPIC_API_KEY": os.getenv("ANTHROPIC_API_KEY", ""),
            "LITELLM_MASTER_KEY": os.getenv("LITELLM_MASTER_KEY", "sk-production-2025"),
            "LITELLM_LOG_LEVEL": "INFO",
            "LITELLM_TELEMETRY": "false"
        })
        
        # Start proxy process
        cmd = [
            "python", "-m", "litellm",
            "--config", str(self.config_path),
            "--port", str(self.port),
            "--num_workers", "4",
            "--host", "0.0.0.0"
        ]
        
        self.process = subprocess.Popen(
            cmd,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            cwd="C:/AI_Orchestration"
        )
        
        # Wait for service to become healthy
        await self._wait_for_health()
        
    async def _wait_for_health(self, timeout: int = 60):
        """Wait for service to become healthy with exponential backoff"""
        start_time = time.time()
        backoff = 1.0
        
        while time.time() - start_time < timeout:
            try:
                async with httpx.AsyncClient() as client:
                    response = await client.get(self.health_endpoint, timeout=5.0)
                    if response.status_code == 200:
                        print(f"LiteLLM proxy healthy on port {self.port}")
                        return True
            except Exception as e:
                print(f"Waiting for LiteLLM proxy to start... ({e})")
            
            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, 10.0)
        
        raise TimeoutError(f"LiteLLM proxy failed to start within {timeout} seconds")
```

### Integration Hub Initialization

```python
# Integration Hub startup configuration
INTEGRATION_HUB_CONFIG = {
    "startup_command": "python integrations/unified_integration.py",
    "environment": {
        "INTEGRATION_HUB_PORT": "8080",
        "REDIS_URL": "redis://:RedisSecure2025!@localhost:6379/0",
        "QDRANT_URL": "http://localhost:6333",
        "NEO4J_URL": "bolt://localhost:7687",
        "NEO4J_USER": "neo4j",
        "NEO4J_PASSWORD": os.getenv("NEO4J_PASSWORD", "ComplexPassword123!"),
        "LOG_LEVEL": "INFO",
        "ENABLE_METRICS": "true"
    },
    "health_check": {
        "endpoint": "http://localhost:8080/health",
        "timeout": 30,
        "expected_status": 200
    },
    "dependencies": [
        {"service": "redis", "port": 6379},
        {"service": "qdrant", "port": 6333},
        {"service": "neo4j", "port": 7474}
    ]
}
```

## Section III: Validation and Health Monitoring

### Comprehensive Health Check Implementation

```python
class InfrastructureHealthValidator:
    """Validates all infrastructure components are operational"""
    
    def __init__(self):
        self.health_checks = {
            "docker": self._check_docker_health,
            "qdrant": self._check_qdrant_health,
            "neo4j": self._check_neo4j_health,
            "redis": self._check_redis_health,
            "litellm": self._check_litellm_health,
            "integration_hub": self._check_integration_hub_health,
            "mcp_server": self._check_mcp_health
        }
        self.results = {}
        
    async def validate_all(self) -> Dict[str, Any]:
        """Execute all health checks and return comprehensive status"""
        for name, check_func in self.health_checks.items():
            try:
                self.results[name] = await check_func()
            except Exception as e:
                self.results[name] = {
                    "status": "unhealthy",
                    "error": str(e),
                    "timestamp": datetime.utcnow().isoformat()
                }
        
        # Calculate overall health score
        healthy_count = sum(1 for r in self.results.values() if r.get("status") == "healthy")
        total_count = len(self.results)
        health_score = (healthy_count / total_count) * 100 if total_count > 0 else 0
        
        return {
            "timestamp": datetime.utcnow().isoformat(),
            "health_score": health_score,
            "status": "healthy" if health_score >= 80 else "degraded" if health_score >= 50 else "unhealthy",
            "components": self.results,
            "recommendations": self._generate_recommendations()
        }
    
    async def _check_qdrant_health(self) -> Dict[str, Any]:
        """Validate Qdrant vector database health"""
        async with httpx.AsyncClient() as client:
            response = await client.get("http://localhost:6333/health", timeout=5.0)
            return {
                "status": "healthy" if response.status_code == 200 else "unhealthy",
                "version": response.json().get("version", "unknown"),
                "collections": await self._get_qdrant_collections()
            }
    
    async def _check_neo4j_health(self) -> Dict[str, Any]:
        """Validate Neo4j graph database health"""
        from neo4j import AsyncGraphDatabase
        
        uri = "bolt://localhost:7687"
        auth = ("neo4j", os.getenv("NEO4J_PASSWORD", "ComplexPassword123!"))
        
        async with AsyncGraphDatabase.driver(uri, auth=auth) as driver:
            async with driver.session() as session:
                result = await session.run("RETURN 1 as healthy")
                record = await result.single()
                return {
                    "status": "healthy" if record["healthy"] == 1 else "unhealthy",
                    "node_count": await self._get_neo4j_node_count(session),
                    "relationship_count": await self._get_neo4j_relationship_count(session)
                }
```

## Section IV: Rollback and Recovery Procedures

### Automated Rollback Implementation

```python
class DeploymentRollbackManager:
    """Manages rollback procedures for failed deployments"""
    
    def __init__(self):
        self.rollback_procedures = {
            "containers": self._rollback_containers,
            "volumes": self._rollback_volumes,
            "services": self._rollback_services,
            "configurations": self._rollback_configurations
        }
        self.backup_state = {}
        
    async def create_backup_snapshot(self):
        """Create backup snapshot before deployment"""
        self.backup_state = {
            "timestamp": datetime.utcnow().isoformat(),
            "containers": await self._snapshot_containers(),
            "volumes": await self._snapshot_volumes(),
            "configurations": await self._snapshot_configurations()
        }
        
    async def execute_rollback(self, component: str = None):
        """Execute rollback for specified component or all"""
        if component:
            if component in self.rollback_procedures:
                await self.rollback_procedures[component]()
        else:
            # Rollback all components in reverse order
            for component in reversed(list(self.rollback_procedures.keys())):
                try:
                    await self.rollback_procedures[component]()
                except Exception as e:
                    logging.error(f"Rollback failed for {component}: {e}")
```

## Section V: Performance Optimization During Deployment

### Resource Optimization Configuration

```yaml
# Docker resource constraints for optimal performance
resource_constraints:
  qdrant:
    cpus: '2.0'
    memory: 4G
    memory_swap: 4G
    cpu_shares: 1024
    
  neo4j:
    cpus: '2.0'
    memory: 4G
    memory_swap: 4G
    cpu_shares: 1024
    
  redis:
    cpus: '1.0'
    memory: 2G
    memory_swap: 2G
    cpu_shares: 512
    
  litellm_proxy:
    cpus: '1.0'
    memory: 2G
    cpu_shares: 512
    
  integration_hub:
    cpus: '2.0'
    memory: 2G
    cpu_shares: 1024
```

---

**Document Status**: ACTIVE  
**Review Frequency**: Daily during deployment phase  
**Change Authority**: Infrastructure team approval required