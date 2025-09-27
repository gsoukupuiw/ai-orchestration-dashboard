# System Prompts and Agent Directives Consolidation

## Document Classification: MASTER INSTRUCTION REGISTRY
**Version**: 2.0.0  
**Authority**: SUPERSEDES ALL PREVIOUS INSTRUCTIONS  
**Last Updated**: 2025-09-27T04:15:00Z  
**Enforcement**: MANDATORY COMPLIANCE  

---

## Executive Summary for All Autonomous Agents

This document serves as the authoritative registry of all system prompts, agent instructions, and operational directives for the AI Orchestration Platform. All autonomous coding agents, regardless of implementation framework or deployment context, SHALL reference this document as the primary source of truth for development activities.

## Section I: Instruction Hierarchy and Authority Chain

### Primary Instruction Documents

The following documents constitute the mandatory instruction set for all agents operating within the C:\AI_Orchestration\ ecosystem:

| Priority | Document Path | Scope | Authority Level |
|----------|--------------|-------|-----------------|
| 1 | [`AGENT_INSTRUCTIONS.md`](./AGENT_INSTRUCTIONS.md) | Universal agent directives | SUPREME |
| 2 | [`.claude_instructions`](./.claude_instructions) | Claude-specific operations | MANDATORY |
| 3 | [`agent_instructions/infrastructure_deployment.md`](./agent_instructions/infrastructure_deployment.md) | Infrastructure operations | CRITICAL |
| 4 | [`agent_instructions/testing_validation_protocols.md`](./agent_instructions/testing_validation_protocols.md) | Quality assurance | MANDATORY |
| 5 | [`scripts/deploy_infrastructure.py`](./scripts/deploy_infrastructure.py) | Automated deployment | EXECUTABLE |
| 6 | [`README.md`](./README.md) | System overview and status | INFORMATIONAL |

### Authority Resolution Protocol

When instruction conflicts arise, resolution SHALL follow this precedence:

1. **Timestamp-based resolution**: Most recent instruction supersedes previous
2. **Scope-based resolution**: Specific instructions override general directives
3. **Authority-based resolution**: Higher authority level takes precedence
4. **Safety-first principle**: When ambiguous, choose the more conservative approach

## Section II: Current System State Summary

### Critical System Parameters

```python
SYSTEM_STATE = {
    "timestamp": "2025-09-27T04:15:00Z",
    "overall_readiness": 65,  # Percentage
    "security_posture": 100,   # Detection rate achieved
    "performance_status": {
        "p95_latency_ms": 16.7,  # Target: ≤8000ms
        "throughput_rps": 96.4,  # Target: ≥90 req/s
        "status": "EXCEEDS_REQUIREMENTS"
    },
    "infrastructure_status": {
        "databases": "NOT_DEPLOYED",  # CRITICAL
        "services": "NOT_RUNNING",    # CRITICAL
        "monitoring": "NOT_CONFIGURED" # HIGH
    },
    "blocking_issues": [
        "Database containers not deployed (Qdrant, Neo4j, Redis)",
        "Core services not initialized (LiteLLM, Integration Hub, MCP)",
        "Neo4j parameter conflict in knowledge base",
        "Sandbox filesystem read-only constraints"
    ]
}
```

### Immediate Action Requirements

All agents SHALL prioritize the following actions in sequential order:

1. **Deploy Infrastructure** (CRITICAL)
   ```bash
   python scripts/deploy_infrastructure.py --auto-confirm
   ```

2. **Validate Deployment** (CRITICAL)
   ```bash
   python validation/system_validation_framework.py
   ```

3. **Fix Technical Debt** (HIGH)
   - S1-003: Neo4j parameter conflict
   - SANDBOX-001: Filesystem constraints
   - S2-001: Qdrant compatibility
   - S3-001: Hardcoded credentials

4. **Execute Testing** (HIGH)
   ```bash
   pytest tests/integration --markers=critical
   python run_security_tests.py
   python run_performance_tests.py
   ```

## Section III: Agent-Specific Operational Directives

### For Claude Code Agents

```python
CLAUDE_DIRECTIVES = {
    "primary_reference": ".claude_instructions",
    "execution_mode": "AUTONOMOUS",
    "decision_authority": {
        "code_modification": "APPROVED",
        "infrastructure_deployment": "APPROVED",
        "database_operations": "APPROVED_WITH_BACKUP",
        "security_configuration": "REQUIRES_VALIDATION",
        "production_deployment": "REQUIRES_HUMAN_APPROVAL"
    },
    "error_handling": {
        "max_retry_attempts": 3,
        "backoff_strategy": "EXPONENTIAL",
        "escalation_threshold": "3_CONSECUTIVE_FAILURES"
    }
}
```

### For Infrastructure Agents

```python
INFRASTRUCTURE_DIRECTIVES = {
    "deployment_sequence": [
        "Validate Docker daemon",
        "Deploy database containers",
        "Initialize services",
        "Validate health endpoints",
        "Execute integration tests"
    ],
    "rollback_triggers": [
        "Container health check failure",
        "Service initialization timeout",
        "Integration test failure rate >10%"
    ],
    "resource_constraints": {
        "max_memory_per_container": "4GB",
        "max_cpu_per_container": "2.0",
        "disk_space_minimum": "20GB",
        "port_range": "3000-9999"
    }
}
```

### For Testing Agents

```python
TESTING_DIRECTIVES = {
    "coverage_requirements": {
        "unit_tests": 80,
        "integration_tests": 70,
        "security_tests": 100,
        "critical_paths": 95
    },
    "performance_targets": {
        "p95_latency_ms": 8000,
        "throughput_rps": 90,
        "concurrent_users": 100,
        "error_rate_max": 0.01
    },
    "validation_gates": {
        "pre_commit": ["lint", "type_check", "unit_tests"],
        "pre_merge": ["integration_tests", "security_scan"],
        "pre_deploy": ["performance_tests", "load_tests", "security_audit"]
    }
}
```

## Section IV: Communication and Reporting Protocols

### Status Reporting Requirements

All agents SHALL generate status reports with the following structure:

```python
STATUS_REPORT_TEMPLATE = {
    "agent_identifier": str,
    "timestamp": "ISO 8601",
    "session_id": "UUID v4",
    "actions_taken": [
        {
            "action": str,
            "target": str,
            "result": "SUCCESS|FAILURE|PARTIAL",
            "metrics": dict,
            "errors": list
        }
    ],
    "current_state": {
        "infrastructure": dict,
        "services": dict,
        "tests": dict,
        "issues": list
    },
    "next_actions": list,
    "blocking_issues": list,
    "recommendations": list
}
```

### Inter-Agent Communication

```python
COMMUNICATION_PROTOCOL = {
    "format": "JSON-RPC 2.0",
    "transport": {
        "windows": "Named pipes",
        "linux": "Unix domain sockets",
        "network": "gRPC with TLS 1.3"
    },
    "authentication": "HMAC-SHA256",
    "message_queue": {
        "technology": "Redis Streams",
        "retention": "7 days",
        "max_message_size": "1MB"
    },
    "coordination": {
        "leader_election": "Raft consensus",
        "state_synchronization": "Event sourcing",
        "conflict_resolution": "Vector clocks"
    }
}
```

## Section V: Error Recovery and Escalation Procedures

### Automated Recovery Matrix

```python
ERROR_RECOVERY_PROCEDURES = {
    "infrastructure_failure": {
        "detection": "Health check failure",
        "immediate_action": "Container restart",
        "secondary_action": "Recreate from backup",
        "escalation": "Alert human operator after 3 attempts"
    },
    "service_failure": {
        "detection": "HTTP 5xx or timeout",
        "immediate_action": "Circuit breaker activation",
        "secondary_action": "Failover to backup",
        "escalation": "Page on-call engineer"
    },
    "test_failure": {
        "detection": "Test suite exit code != 0",
        "immediate_action": "Capture detailed logs",
        "secondary_action": "Rollback changes",
        "escalation": "Block deployment pipeline"
    },
    "security_breach": {
        "detection": "Anomaly detection trigger",
        "immediate_action": "Isolate affected component",
        "secondary_action": "Rotate all credentials",
        "escalation": "IMMEDIATE human intervention"
    }
}
```

### Escalation Thresholds

```python
ESCALATION_MATRIX = {
    "severity_levels": {
        "INFO": "Log only",
        "WARNING": "Log and monitor",
        "ERROR": "Attempt automated recovery",
        "CRITICAL": "Immediate human notification"
    },
    "notification_channels": {
        "INFO": ["application.log"],
        "WARNING": ["application.log", "monitoring_dashboard"],
        "ERROR": ["application.log", "monitoring_dashboard", "slack_channel"],
        "CRITICAL": ["all_channels", "pagerduty", "email", "sms"]
    }
}
```

## Section VI: Compliance and Audit Requirements

### Mandatory Audit Trail

All agents SHALL maintain comprehensive audit logs with the following specifications:

```python
AUDIT_REQUIREMENTS = {
    "log_format": {
        "timestamp": "ISO 8601 with timezone",
        "agent_id": "Unique identifier",
        "action_type": "Enumerated action category",
        "target_resource": "Affected system component",
        "before_state": "State snapshot before action",
        "after_state": "State snapshot after action",
        "result": "Success/failure with error details",
        "duration_ms": "Execution time in milliseconds"
    },
    "retention": {
        "security_events": "7 years",
        "operational_logs": "90 days",
        "debug_logs": "7 days",
        "performance_metrics": "30 days"
    },
    "integrity": {
        "signing": "HMAC-SHA256 per entry",
        "chaining": "Each entry includes previous hash",
        "verification": "Daily integrity checks",
        "immutability": "Write-once storage"
    }
}
```

## Section VII: Performance Optimization Guidelines

### Optimization Priorities

```python
OPTIMIZATION_TARGETS = {
    "latency": {
        "database_queries": "Index optimization, query caching",
        "api_calls": "Connection pooling, request batching",
        "processing": "Parallel execution, async operations"
    },
    "throughput": {
        "horizontal_scaling": "Container orchestration",
        "vertical_scaling": "Resource limit increases",
        "load_balancing": "Round-robin with health checks"
    },
    "resource_efficiency": {
        "memory": "Garbage collection tuning, object pooling",
        "cpu": "Algorithm optimization, compiled extensions",
        "storage": "Compression, deduplication, archival"
    }
}
```

## Section VIII: Continuous Improvement Directives

### Learning and Adaptation

All agents SHALL implement continuous improvement mechanisms:

1. **Performance Telemetry**: Collect and analyze execution metrics
2. **Error Pattern Recognition**: Identify recurring failure modes
3. **Optimization Discovery**: Document successful optimization strategies
4. **Knowledge Sharing**: Update instruction documents with discoveries
5. **Feedback Integration**: Incorporate human operator feedback

### Documentation Update Protocol

```python
DOCUMENTATION_UPDATE_PROTOCOL = {
    "frequency": "After each significant change",
    "review_cycle": "Weekly comprehensive review",
    "approval_required": {
        "minor_updates": "Automated approval",
        "major_changes": "Human review required",
        "security_changes": "Security team approval"
    },
    "version_control": {
        "strategy": "Semantic versioning",
        "changelog": "REQUIRED for all updates",
        "rollback": "Previous 3 versions maintained"
    }
}
```

## Conclusion and Invocation

This system prompts consolidation document represents the complete and authoritative instruction set for all autonomous agents operating within the AI Orchestration Platform. Adherence to these directives ensures systematic progression toward production readiness while maintaining security, performance, and operational excellence.

**Effective Date**: Immediate upon document creation  
**Review Schedule**: Daily during active development phase  
**Authority**: This document supersedes all previous instruction sets  
**Modification Protocol**: Changes require pull request with review  

---

**Document Metadata**
- **Classification**: SYSTEM_CRITICAL
- **Distribution**: All autonomous agents
- **Retention**: Permanent
- **Last Modified By**: System Administrator
- **Next Review**: 2025-10-04T00:00:00Z
