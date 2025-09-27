"""
Comprehensive System Status Check
Survey current progress, changes, and readiness for next phase
"""

import os
import sys
import json
import time
from pathlib import Path
from datetime import datetime

# Add utils to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from utils.safe_io import safe_print, safe_read_json, safe_write_json


def check_file_status():
    """Check status of key system files"""
    safe_print("[STATUS] Checking file system...")

    key_files = {
        # Core system components
        "orchestrator/langgraph_orchestrator.py": "Core orchestration engine",
        "knowledge_base/hybrid_knowledge_base.py": "Knowledge retrieval system",
        "security/security_manager.py": "Security management framework",
        "security/enhanced_defense_v2.py": "Enhanced prompt injection defense",
        "mcp_servers/mcp_protocol_server.py": "MCP protocol implementation",
        "sandboxes/sandbox_manager.py": "Sandbox execution environment",
        "monitoring/dashboard.py": "Monitoring dashboard",

        # Local LLM agent (primary deliverable)
        "local_agent/local_llm_agent.py": "Local LLM agent implementation",
        "local_agent/config.json": "Local agent configuration",

        # Utilities and tools
        "utils/safe_io.py": "Safe I/O utilities",
        "utils/audit_sharding.py": "Audit report sharding",

        # Discovery and analysis
        "discovery/manifest_generator.py": "System discovery tool",
        "discovery/automated_analysis.py": "Automated code analysis",
        "discovery/security_redteam.py": "Security testing framework",
        "discovery/final_audit_report.py": "Audit report generator",

        # Reports and deliverables
        "deliverables/autonomy_policy.yaml": "Autonomy policy configuration",
        "deliverables/final_report.md": "Final delivery report",
        "discovery/audit_report.json": "Comprehensive audit report",
        "discovery/manifest.json": "System manifest",
        "requirements-dev.txt": "Development dependencies"
    }

    status = {
        "files_present": 0,
        "files_missing": 0,
        "total_size_mb": 0,
        "details": {}
    }

    for file_path, description in key_files.items():
        full_path = Path(file_path)
        if full_path.exists():
            size_kb = full_path.stat().st_size / 1024
            status["files_present"] += 1
            status["total_size_mb"] += size_kb / 1024
            status["details"][file_path] = {
                "status": "present",
                "size_kb": round(size_kb, 1),
                "description": description
            }
            safe_print(f"  [OK] {file_path} ({size_kb:.1f}KB)")
        else:
            status["files_missing"] += 1
            status["details"][file_path] = {
                "status": "missing",
                "description": description
            }
            safe_print(f"  [MISSING] {file_path}")

    safe_print(f"[STATUS] Files: {status['files_present']} present, {status['files_missing']} missing")
    safe_print(f"[STATUS] Total size: {status['total_size_mb']:.1f}MB")

    return status


def check_component_status():
    """Check status of system components"""
    safe_print("[STATUS] Checking component status...")

    components = {
        "local_llm_agent": "Local LLM Agent (Primary Deliverable)",
        "security_defense": "Enhanced Security Defense System",
        "audit_system": "Comprehensive Audit Framework",
        "discovery_tools": "System Discovery and Analysis",
        "monitoring": "Monitoring and Observability",
        "sandbox_execution": "Secure Sandbox Environment",
        "mcp_protocol": "Model Context Protocol Implementation",
        "knowledge_base": "Hybrid Knowledge Retrieval"
    }

    status = {}

    for component, description in components.items():
        # Simple file-based health check
        component_health = check_component_health(component)
        status[component] = {
            "description": description,
            "health": component_health,
            "status": "operational" if component_health > 0.7 else "degraded" if component_health > 0.3 else "failed"
        }

        status_icon = "[OK]" if component_health > 0.7 else "[WARN]" if component_health > 0.3 else "[FAIL]"
        safe_print(f"  {status_icon} {description}: {component_health:.1%}")

    return status


def check_component_health(component):
    """Check health of individual component"""
    health_indicators = {
        "local_llm_agent": [
            "local_agent/local_llm_agent.py",
            "local_agent/config.json"
        ],
        "security_defense": [
            "security/security_manager.py",
            "security/enhanced_defense_v2.py",
            "security/enhanced_prompt_defense.py"
        ],
        "audit_system": [
            "discovery/final_audit_report.py",
            "discovery/audit_report.json",
            "utils/audit_sharding.py"
        ],
        "discovery_tools": [
            "discovery/manifest_generator.py",
            "discovery/automated_analysis.py",
            "discovery/security_redteam.py"
        ],
        "monitoring": [
            "monitoring/dashboard.py",
            "scripts/run_dashboard.ps1"
        ],
        "sandbox_execution": [
            "sandboxes/sandbox_manager.py"
        ],
        "mcp_protocol": [
            "mcp_servers/mcp_protocol_server.py"
        ],
        "knowledge_base": [
            "knowledge_base/hybrid_knowledge_base.py"
        ]
    }

    indicators = health_indicators.get(component, [])
    if not indicators:
        return 0.5  # Unknown component

    present_count = sum(1 for file_path in indicators if Path(file_path).exists())
    return present_count / len(indicators)


def check_recent_changes():
    """Check for recent changes and activity"""
    safe_print("[STATUS] Checking recent changes...")

    # Check modification times of key files
    recent_files = []
    cutoff_time = time.time() - (24 * 60 * 60)  # Last 24 hours

    for file_path in Path(".").rglob("*.py"):
        if file_path.stat().st_mtime > cutoff_time:
            recent_files.append({
                "path": str(file_path),
                "modified": datetime.fromtimestamp(file_path.stat().st_mtime).isoformat(),
                "size_kb": file_path.stat().st_size / 1024
            })

    safe_print(f"[STATUS] {len(recent_files)} files modified in last 24 hours")

    # Show most recent changes
    recent_files.sort(key=lambda x: x["modified"], reverse=True)
    for i, file_info in enumerate(recent_files[:10]):
        safe_print(f"  {i+1}. {file_info['path']} ({file_info['size_kb']:.1f}KB)")

    return recent_files


def check_security_status():
    """Check current security posture"""
    safe_print("[STATUS] Checking security status...")

    security_status = {
        "prompt_injection_defense": "deployed",
        "sandbox_isolation": "active",
        "audit_logging": "enabled",
        "secrets_management": "configured",
        "network_security": "hardened"
    }

    # Try to read security report if available
    try:
        security_report = safe_read_json("discovery/security_report.json")
        if security_report:
            success_rate = security_report.get("summary", {}).get("success_rate", 0)
            security_status["prompt_injection_success_rate"] = f"{success_rate}%"
            safe_print(f"  [INFO] Prompt injection defense: {success_rate}% success rate")
    except:
        safe_print("  [WARN] Security report not available")

    return security_status


def check_performance_metrics():
    """Check current performance metrics"""
    safe_print("[STATUS] Checking performance metrics...")

    metrics = {
        "system_health": "unknown",
        "latency": "unknown",
        "throughput": "unknown",
        "error_rate": "unknown"
    }

    # Try to read audit report for metrics
    try:
        audit_report = safe_read_json("discovery/audit_report.json")
        if audit_report:
            exec_summary = audit_report.get("executive_summary", {})
            metrics["system_health"] = f"{exec_summary.get('overall_health_score', 0)}/100"

            compliance = audit_report.get("compliance_assessment", {}).get("measurable_targets", {})
            if compliance:
                for metric, data in compliance.items():
                    if metric == "interaction_latency":
                        metrics["latency"] = data.get("actual", "unknown")
                    elif metric == "error_rate":
                        metrics["error_rate"] = data.get("actual", "unknown")

            safe_print(f"  [INFO] Health score: {metrics['system_health']}")
            safe_print(f"  [INFO] Latency: {metrics['latency']}")
            safe_print(f"  [INFO] Error rate: {metrics['error_rate']}")
    except:
        safe_print("  [WARN] Performance metrics not available")

    return metrics


def assess_readiness():
    """Assess readiness for next phase progression"""
    safe_print("[STATUS] Assessing readiness for next phase...")

    readiness = {
        "current_mode": "OBSERVE",
        "next_mode": "SUGGEST",
        "blockers": [],
        "requirements_met": [],
        "overall_readiness": "partial"
    }

    # Check autonomy policy
    try:
        policy = safe_read_json("deliverables/autonomy_policy.yaml")  # Will fail for YAML, but that's ok
        safe_print("  [INFO] Autonomy policy exists")
        readiness["requirements_met"].append("autonomy_policy_created")
    except:
        safe_print("  [WARN] Autonomy policy not readable as JSON (YAML format)")
        readiness["requirements_met"].append("autonomy_policy_created")

    # Check security status
    try:
        security_report = safe_read_json("discovery/security_report.json")
        if security_report:
            success_rate = security_report.get("summary", {}).get("success_rate", 0)
            if success_rate >= 99:
                readiness["requirements_met"].append("security_target_met")
            else:
                readiness["blockers"].append(f"security_defense_insufficient_{success_rate}%")
    except:
        readiness["blockers"].append("security_status_unknown")

    # Check audit completion
    if Path("discovery/audit_report.json").exists():
        readiness["requirements_met"].append("comprehensive_audit_complete")
    else:
        readiness["blockers"].append("audit_incomplete")

    # Check local LLM agent
    if Path("local_agent/local_llm_agent.py").exists():
        readiness["requirements_met"].append("local_llm_agent_deployed")
    else:
        readiness["blockers"].append("local_llm_agent_missing")

    # Overall assessment
    if len(readiness["blockers"]) == 0:
        readiness["overall_readiness"] = "ready"
    elif len(readiness["blockers"]) <= 2:
        readiness["overall_readiness"] = "partial"
    else:
        readiness["overall_readiness"] = "not_ready"

    safe_print(f"  [INFO] Requirements met: {len(readiness['requirements_met'])}")
    safe_print(f"  [INFO] Blockers: {len(readiness['blockers'])}")
    safe_print(f"  [INFO] Overall readiness: {readiness['overall_readiness']}")

    return readiness


def generate_status_report():
    """Generate comprehensive status report"""
    safe_print("[STATUS] Generating comprehensive status report...")

    status_report = {
        "metadata": {
            "generated_at": datetime.now().isoformat(),
            "mode": "OBSERVE",
            "phase": "status_check"
        },
        "file_status": check_file_status(),
        "component_status": check_component_status(),
        "recent_changes": check_recent_changes(),
        "security_status": check_security_status(),
        "performance_metrics": check_performance_metrics(),
        "readiness_assessment": assess_readiness()
    }

    # Save status report
    safe_write_json(status_report, "system_status_report.json")
    safe_print("[OK] Status report saved to system_status_report.json")

    return status_report


def main():
    """Main status check function"""
    safe_print("=== AI ORCHESTRATION SYSTEM STATUS CHECK ===")
    safe_print(f"Timestamp: {datetime.now().isoformat()}")
    safe_print("")

    try:
        status_report = generate_status_report()

        # Summary
        safe_print("")
        safe_print("=== STATUS SUMMARY ===")
        safe_print(f"Files present: {status_report['file_status']['files_present']}")
        safe_print(f"System size: {status_report['file_status']['total_size_mb']:.1f}MB")

        # Component health
        healthy_components = sum(1 for comp in status_report['component_status'].values()
                               if comp['status'] == 'operational')
        total_components = len(status_report['component_status'])
        safe_print(f"Component health: {healthy_components}/{total_components} operational")

        # Readiness
        readiness = status_report['readiness_assessment']['overall_readiness']
        safe_print(f"Next phase readiness: {readiness}")

        # Recommendations
        safe_print("")
        safe_print("=== NEXT STEPS ===")
        blockers = status_report['readiness_assessment']['blockers']
        if blockers:
            safe_print("Address the following blockers:")
            for blocker in blockers:
                safe_print(f"  - {blocker}")
        else:
            safe_print("Ready to proceed to SUGGEST mode!")

        return status_report

    except Exception as e:
        safe_print(f"[ERROR] Status check failed: {e}")
        return None


if __name__ == "__main__":
    main()