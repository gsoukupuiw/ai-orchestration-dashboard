"""
SUGGEST Mode Framework
Implements human review workflows and automated PR generation
Enables safe progression from OBSERVE to SUGGEST autonomy mode
"""

import os
import sys
import json
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Any, Optional
from dataclasses import dataclass
from enum import Enum

# Add utils to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from utils.safe_io import safe_print, safe_write_json, safe_read_json


class SuggestionType(Enum):
    """Types of suggestions the system can make"""
    CODE_FIX = "code_fix"
    SECURITY_ENHANCEMENT = "security_enhancement"
    PERFORMANCE_OPTIMIZATION = "performance_optimization"
    CONFIGURATION_UPDATE = "configuration_update"
    DOCUMENTATION_UPDATE = "documentation_update"
    TEST_IMPROVEMENT = "test_improvement"


class ApprovalStatus(Enum):
    """Approval status for suggestions"""
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    NEEDS_REVISION = "needs_revision"
    IMPLEMENTED = "implemented"


@dataclass
class Suggestion:
    """Represents a system suggestion"""
    id: str
    type: SuggestionType
    title: str
    description: str
    files_affected: List[str]
    proposed_changes: Dict[str, Any]
    impact_assessment: Dict[str, Any]
    risk_level: str
    created_at: str
    status: ApprovalStatus
    human_reviewer: Optional[str] = None
    review_notes: Optional[str] = None
    implementation_plan: Optional[Dict[str, Any]] = None


class SuggestModeFramework:
    """
    Framework for SUGGEST mode operations
    Manages suggestions, human review workflows, and safe progression
    """

    def __init__(self, config_path: str = "suggest_mode/config.json"):
        self.config_path = config_path
        self.config = self._load_config()
        self.suggestions = []
        self.review_queue = []
        self.approval_log = []
        self.safety_gates = self._initialize_safety_gates()

    def _load_config(self) -> Dict[str, Any]:
        """Load SUGGEST mode configuration"""
        default_config = {
            "mode": "SUGGEST",
            "human_review_required": True,
            "auto_implementation": False,
            "risk_thresholds": {
                "low": 0.3,
                "medium": 0.6,
                "high": 0.8
            },
            "approval_timeouts": {
                "low_risk": 7,      # 7 days
                "medium_risk": 3,   # 3 days
                "high_risk": 1      # 1 day
            },
            "security_requirements": {
                "prompt_injection_defense_min": 95.0,
                "audit_logging": True,
                "human_oversight": True,
                "sandbox_only": True
            },
            "notification_settings": {
                "slack_webhook": None,
                "email_addresses": [],
                "dashboard_alerts": True
            }
        }

        try:
            loaded_config = safe_read_json(self.config_path)
            if loaded_config:
                return {**default_config, **loaded_config}
            else:
                # Save default config
                ensure_directory("suggest_mode")
                safe_write_json(default_config, self.config_path)
                return default_config
        except Exception:
            return default_config

    def _initialize_safety_gates(self) -> Dict[str, Any]:
        """Initialize safety gates for SUGGEST mode"""
        return {
            "security_check": {
                "enabled": True,
                "min_defense_rate": self.config["security_requirements"]["prompt_injection_defense_min"],
                "scan_required": True
            },
            "impact_assessment": {
                "enabled": True,
                "require_impact_analysis": True,
                "max_files_without_review": 5
            },
            "human_approval": {
                "enabled": self.config["human_review_required"],
                "timeout_days": 3,
                "escalation_required": True
            },
            "testing": {
                "enabled": True,
                "require_tests": True,
                "ci_validation": True
            }
        }

    def assess_system_readiness(self) -> Dict[str, Any]:
        """Assess if system is ready for SUGGEST mode"""
        safe_print("[ASSESS] Checking SUGGEST mode readiness...")

        readiness = {
            "overall_ready": False,
            "blockers": [],
            "warnings": [],
            "requirements_met": [],
            "score": 0
        }

        # Check security posture
        try:
            security_report = safe_read_json("discovery/security_report.json")
            if security_report:
                success_rate = security_report.get("summary", {}).get("success_rate", 0)
                min_required = self.config["security_requirements"]["prompt_injection_defense_min"]

                if success_rate >= min_required:
                    readiness["requirements_met"].append(f"security_defense_{success_rate}%")
                    readiness["score"] += 30
                else:
                    readiness["blockers"].append(f"security_insufficient_{success_rate}%_needs_{min_required}%")
            else:
                readiness["blockers"].append("security_status_unknown")
        except Exception:
            readiness["blockers"].append("security_report_unavailable")

        # Check audit system
        if Path("discovery/audit_report.json").exists():
            readiness["requirements_met"].append("audit_system_operational")
            readiness["score"] += 20
        else:
            readiness["blockers"].append("audit_system_missing")

        # Check local LLM agent
        if Path("local_agent/local_llm_agent.py").exists():
            readiness["requirements_met"].append("local_llm_agent_deployed")
            readiness["score"] += 20
        else:
            readiness["warnings"].append("local_llm_agent_recommended")

        # Check autonomy policy
        if Path("deliverables/autonomy_policy.yaml").exists():
            readiness["requirements_met"].append("autonomy_policy_defined")
            readiness["score"] += 15
        else:
            readiness["blockers"].append("autonomy_policy_missing")

        # Check safety infrastructure
        safety_components = [
            "utils/safe_io.py",
            "security/security_manager.py",
            "sandboxes/sandbox_manager.py"
        ]

        safety_present = sum(1 for comp in safety_components if Path(comp).exists())
        if safety_present == len(safety_components):
            readiness["requirements_met"].append("safety_infrastructure_complete")
            readiness["score"] += 15
        else:
            readiness["warnings"].append(f"safety_infrastructure_partial_{safety_present}/{len(safety_components)}")

        # Overall readiness assessment
        readiness["overall_ready"] = len(readiness["blockers"]) == 0 and readiness["score"] >= 80

        safe_print(f"[ASSESS] Readiness score: {readiness['score']}/100")
        safe_print(f"[ASSESS] Blockers: {len(readiness['blockers'])}")
        safe_print(f"[ASSESS] Overall ready: {readiness['overall_ready']}")

        return readiness

    def create_suggestion(self, suggestion_type: SuggestionType, title: str, description: str,
                         files_affected: List[str], proposed_changes: Dict[str, Any]) -> str:
        """Create a new suggestion for human review"""

        suggestion_id = f"SUG-{int(time.time())}-{len(self.suggestions):03d}"

        # Assess impact and risk
        impact_assessment = self._assess_impact(files_affected, proposed_changes)
        risk_level = self._calculate_risk_level(impact_assessment)

        suggestion = Suggestion(
            id=suggestion_id,
            type=suggestion_type,
            title=title,
            description=description,
            files_affected=files_affected,
            proposed_changes=proposed_changes,
            impact_assessment=impact_assessment,
            risk_level=risk_level,
            created_at=datetime.now().isoformat(),
            status=ApprovalStatus.PENDING
        )

        self.suggestions.append(suggestion)
        self.review_queue.append(suggestion_id)

        safe_print(f"[SUGGEST] Created suggestion {suggestion_id}: {title}")
        safe_print(f"[SUGGEST] Risk level: {risk_level}")
        safe_print(f"[SUGGEST] Files affected: {len(files_affected)}")

        # Trigger human review workflow
        self._trigger_human_review(suggestion)

        return suggestion_id

    def _assess_impact(self, files_affected: List[str], proposed_changes: Dict[str, Any]) -> Dict[str, Any]:
        """Assess the impact of proposed changes"""

        impact = {
            "files_count": len(files_affected),
            "critical_files": [],
            "security_impact": False,
            "performance_impact": False,
            "breaking_changes": False,
            "test_coverage_impact": False
        }

        # Identify critical files
        critical_patterns = [
            "security/", "auth", "login", "password", "secret", "key",
            "config", "settings", "env", "production", "deploy"
        ]

        for file_path in files_affected:
            if any(pattern in file_path.lower() for pattern in critical_patterns):
                impact["critical_files"].append(file_path)

        # Analyze proposed changes
        changes_text = json.dumps(proposed_changes).lower()

        if any(keyword in changes_text for keyword in ["security", "auth", "password", "encrypt"]):
            impact["security_impact"] = True

        if any(keyword in changes_text for keyword in ["performance", "optimization", "cache", "async"]):
            impact["performance_impact"] = True

        if any(keyword in changes_text for keyword in ["breaking", "remove", "delete", "deprecated"]):
            impact["breaking_changes"] = True

        if any(keyword in changes_text for keyword in ["test", "spec", "unittest", "pytest"]):
            impact["test_coverage_impact"] = True

        return impact

    def _calculate_risk_level(self, impact_assessment: Dict[str, Any]) -> str:
        """Calculate risk level based on impact assessment"""

        risk_score = 0.0

        # File count risk
        file_count = impact_assessment["files_count"]
        if file_count > 10:
            risk_score += 0.4
        elif file_count > 5:
            risk_score += 0.2
        elif file_count > 1:
            risk_score += 0.1

        # Critical files risk
        if impact_assessment["critical_files"]:
            risk_score += 0.3

        # Impact type risks
        if impact_assessment["security_impact"]:
            risk_score += 0.4
        if impact_assessment["breaking_changes"]:
            risk_score += 0.3
        if impact_assessment["performance_impact"]:
            risk_score += 0.1

        # Classify risk level
        if risk_score >= self.config["risk_thresholds"]["high"]:
            return "HIGH"
        elif risk_score >= self.config["risk_thresholds"]["medium"]:
            return "MEDIUM"
        else:
            return "LOW"

    def _trigger_human_review(self, suggestion: Suggestion) -> None:
        """Trigger human review workflow"""

        safe_print(f"[REVIEW] Triggering human review for {suggestion.id}")

        # Create review notification
        notification = {
            "suggestion_id": suggestion.id,
            "title": suggestion.title,
            "risk_level": suggestion.risk_level,
            "files_affected": len(suggestion.files_affected),
            "created_at": suggestion.created_at,
            "review_deadline": self._calculate_review_deadline(suggestion.risk_level),
            "dashboard_url": f"http://localhost:8501/review/{suggestion.id}"
        }

        # Save notification for dashboard
        ensure_directory("suggest_mode/notifications")
        safe_write_json(notification, f"suggest_mode/notifications/{suggestion.id}.json")

        # Send notifications (if configured)
        self._send_notifications(notification)

    def _calculate_review_deadline(self, risk_level: str) -> str:
        """Calculate review deadline based on risk level"""
        timeout_days = self.config["approval_timeouts"].get(f"{risk_level.lower()}_risk", 3)
        deadline = datetime.now() + timedelta(days=timeout_days)
        return deadline.isoformat()

    def _send_notifications(self, notification: Dict[str, Any]) -> None:
        """Send notifications to configured channels"""

        if self.config["notification_settings"]["dashboard_alerts"]:
            safe_print(f"[NOTIFY] Dashboard alert created for {notification['suggestion_id']}")

        # Email notifications (if configured)
        email_addresses = self.config["notification_settings"]["email_addresses"]
        if email_addresses:
            safe_print(f"[NOTIFY] Email notifications would be sent to {len(email_addresses)} recipients")

        # Slack notifications (if configured)
        slack_webhook = self.config["notification_settings"]["slack_webhook"]
        if slack_webhook:
            safe_print(f"[NOTIFY] Slack notification would be sent to webhook")

    def process_human_feedback(self, suggestion_id: str, approval_status: ApprovalStatus,
                             reviewer: str, notes: Optional[str] = None) -> bool:
        """Process human feedback on a suggestion"""

        suggestion = self._get_suggestion(suggestion_id)
        if not suggestion:
            safe_print(f"[ERROR] Suggestion {suggestion_id} not found")
            return False

        suggestion.status = approval_status
        suggestion.human_reviewer = reviewer
        suggestion.review_notes = notes

        # Log approval decision
        approval_entry = {
            "suggestion_id": suggestion_id,
            "reviewer": reviewer,
            "status": approval_status.value,
            "notes": notes,
            "reviewed_at": datetime.now().isoformat(),
            "risk_level": suggestion.risk_level
        }

        self.approval_log.append(approval_entry)

        safe_print(f"[REVIEW] {suggestion_id} {approval_status.value} by {reviewer}")

        # Remove from review queue
        if suggestion_id in self.review_queue:
            self.review_queue.remove(suggestion_id)

        # Generate implementation plan if approved
        if approval_status == ApprovalStatus.APPROVED:
            self._generate_implementation_plan(suggestion)

        return True

    def _generate_implementation_plan(self, suggestion: Suggestion) -> None:
        """Generate implementation plan for approved suggestion"""

        implementation_plan = {
            "suggestion_id": suggestion.id,
            "implementation_steps": [
                "Create feature branch",
                "Apply proposed changes",
                "Run automated tests",
                "Security validation",
                "Generate pull request",
                "Request final review"
            ],
            "rollback_plan": [
                "Revert changes from branch",
                "Restore previous state",
                "Validate system stability",
                "Update documentation"
            ],
            "testing_requirements": [
                "Unit tests pass",
                "Integration tests pass",
                "Security scans clean",
                "Performance benchmarks maintained"
            ],
            "success_criteria": [
                "All tests passing",
                "No security regressions",
                "Human reviewer approval",
                "Automated validation complete"
            ],
            "estimated_duration": self._estimate_implementation_time(suggestion),
            "resource_requirements": self._estimate_resources(suggestion)
        }

        suggestion.implementation_plan = implementation_plan

        safe_print(f"[PLAN] Implementation plan generated for {suggestion.id}")
        safe_print(f"[PLAN] Estimated duration: {implementation_plan['estimated_duration']}")

    def _estimate_implementation_time(self, suggestion: Suggestion) -> str:
        """Estimate implementation time"""
        file_count = len(suggestion.files_affected)

        if suggestion.risk_level == "HIGH":
            base_time = 4  # hours
        elif suggestion.risk_level == "MEDIUM":
            base_time = 2
        else:
            base_time = 1

        total_time = base_time + (file_count * 0.5)

        if total_time < 1:
            return "< 1 hour"
        elif total_time < 8:
            return f"{total_time:.1f} hours"
        else:
            return f"{total_time/8:.1f} days"

    def _estimate_resources(self, suggestion: Suggestion) -> Dict[str, Any]:
        """Estimate resource requirements"""
        return {
            "developer_time": self._estimate_implementation_time(suggestion),
            "reviewer_time": "30 minutes",
            "testing_time": "1 hour",
            "infrastructure": "staging environment",
            "dependencies": []
        }

    def create_pull_request(self, suggestion_id: str) -> Dict[str, Any]:
        """Create pull request for approved suggestion"""

        suggestion = self._get_suggestion(suggestion_id)
        if not suggestion or suggestion.status != ApprovalStatus.APPROVED:
            safe_print(f"[ERROR] Cannot create PR for {suggestion_id}: not approved")
            return {"success": False, "error": "Suggestion not approved"}

        pr_data = {
            "title": f"[AUTO] {suggestion.title}",
            "description": f"""
## Automated Suggestion Implementation

**Suggestion ID**: {suggestion.id}
**Type**: {suggestion.type.value}
**Risk Level**: {suggestion.risk_level}

### Description
{suggestion.description}

### Files Modified
{chr(10).join(f'- {file}' for file in suggestion.files_affected)}

### Impact Assessment
- Files affected: {suggestion.impact_assessment['files_count']}
- Security impact: {suggestion.impact_assessment['security_impact']}
- Breaking changes: {suggestion.impact_assessment['breaking_changes']}

### Human Review
- Reviewer: {suggestion.human_reviewer}
- Status: {suggestion.status.value}
- Notes: {suggestion.review_notes or 'None'}

### Implementation Plan
{chr(10).join(f'- {step}' for step in suggestion.implementation_plan['implementation_steps'])}

---
*This PR was automatically generated by the AI Orchestration System in SUGGEST mode.*
            """,
            "branch": f"suggest/{suggestion.id.lower()}",
            "base": "main",
            "draft": True,  # Start as draft for additional review
            "suggested_reviewers": [suggestion.human_reviewer] if suggestion.human_reviewer else [],
            "labels": ["automated", "suggest-mode", f"risk-{suggestion.risk_level.lower()}"]
        }

        # Save PR data for external integration
        ensure_directory("suggest_mode/pull_requests")
        safe_write_json(pr_data, f"suggest_mode/pull_requests/{suggestion.id}.json")

        safe_print(f"[PR] Pull request data created for {suggestion.id}")
        safe_print(f"[PR] Branch: {pr_data['branch']}")

        return {"success": True, "pr_data": pr_data}

    def get_suggestion_status(self, suggestion_id: str) -> Optional[Dict[str, Any]]:
        """Get status of a specific suggestion"""
        suggestion = self._get_suggestion(suggestion_id)
        if not suggestion:
            return None

        return {
            "id": suggestion.id,
            "title": suggestion.title,
            "type": suggestion.type.value,
            "status": suggestion.status.value,
            "risk_level": suggestion.risk_level,
            "created_at": suggestion.created_at,
            "human_reviewer": suggestion.human_reviewer,
            "files_affected": len(suggestion.files_affected),
            "has_implementation_plan": suggestion.implementation_plan is not None
        }

    def get_review_queue(self) -> List[Dict[str, Any]]:
        """Get current review queue"""
        queue = []
        for suggestion_id in self.review_queue:
            suggestion = self._get_suggestion(suggestion_id)
            if suggestion:
                queue.append({
                    "id": suggestion.id,
                    "title": suggestion.title,
                    "risk_level": suggestion.risk_level,
                    "created_at": suggestion.created_at,
                    "files_affected": len(suggestion.files_affected),
                    "deadline": self._calculate_review_deadline(suggestion.risk_level)
                })
        return queue

    def get_approval_metrics(self) -> Dict[str, Any]:
        """Get approval metrics and statistics"""
        total_suggestions = len(self.suggestions)
        if total_suggestions == 0:
            return {"total": 0, "message": "No suggestions yet"}

        approved = sum(1 for s in self.suggestions if s.status == ApprovalStatus.APPROVED)
        rejected = sum(1 for s in self.suggestions if s.status == ApprovalStatus.REJECTED)
        pending = sum(1 for s in self.suggestions if s.status == ApprovalStatus.PENDING)
        implemented = sum(1 for s in self.suggestions if s.status == ApprovalStatus.IMPLEMENTED)

        return {
            "total_suggestions": total_suggestions,
            "approved": approved,
            "rejected": rejected,
            "pending": pending,
            "implemented": implemented,
            "approval_rate": (approved / total_suggestions) * 100 if total_suggestions > 0 else 0,
            "implementation_rate": (implemented / max(approved, 1)) * 100
        }

    def _get_suggestion(self, suggestion_id: str) -> Optional[Suggestion]:
        """Get suggestion by ID"""
        for suggestion in self.suggestions:
            if suggestion.id == suggestion_id:
                return suggestion
        return None

    def save_state(self) -> None:
        """Save current state to disk"""
        state = {
            "suggestions": [self._suggestion_to_dict(s) for s in self.suggestions],
            "review_queue": self.review_queue,
            "approval_log": self.approval_log,
            "saved_at": datetime.now().isoformat()
        }

        ensure_directory("suggest_mode")
        safe_write_json(state, "suggest_mode/state.json")
        safe_print("[STATE] SUGGEST mode state saved")

    def _suggestion_to_dict(self, suggestion: Suggestion) -> Dict[str, Any]:
        """Convert suggestion to dictionary"""
        return {
            "id": suggestion.id,
            "type": suggestion.type.value,
            "title": suggestion.title,
            "description": suggestion.description,
            "files_affected": suggestion.files_affected,
            "proposed_changes": suggestion.proposed_changes,
            "impact_assessment": suggestion.impact_assessment,
            "risk_level": suggestion.risk_level,
            "created_at": suggestion.created_at,
            "status": suggestion.status.value,
            "human_reviewer": suggestion.human_reviewer,
            "review_notes": suggestion.review_notes,
            "implementation_plan": suggestion.implementation_plan
        }


def ensure_directory(path: str) -> None:
    """Ensure directory exists"""
    Path(path).mkdir(parents=True, exist_ok=True)


def main():
    """Test SUGGEST mode framework"""
    safe_print("=== SUGGEST MODE FRAMEWORK TEST ===")

    framework = SuggestModeFramework()

    # Assess system readiness
    readiness = framework.assess_system_readiness()
    safe_print(f"\nSystem readiness: {readiness['overall_ready']}")
    safe_print(f"Score: {readiness['score']}/100")

    if readiness["blockers"]:
        safe_print("\nBlockers:")
        for blocker in readiness["blockers"]:
            safe_print(f"  - {blocker}")

    # Create test suggestion
    safe_print("\n=== CREATING TEST SUGGESTION ===")

    suggestion_id = framework.create_suggestion(
        suggestion_type=SuggestionType.SECURITY_ENHANCEMENT,
        title="Improve prompt injection defense accuracy",
        description="Enhance ML model training to achieve 99% defense rate",
        files_affected=["security/advanced_ml_defense.py", "security/enhanced_defense_v2.py"],
        proposed_changes={
            "add_training_data": True,
            "improve_patterns": True,
            "tune_hyperparameters": True
        }
    )

    # Simulate human approval
    safe_print("\n=== SIMULATING HUMAN REVIEW ===")
    framework.process_human_feedback(
        suggestion_id=suggestion_id,
        approval_status=ApprovalStatus.APPROVED,
        reviewer="security_engineer",
        notes="Approved for implementation. Critical for SUGGEST mode progression."
    )

    # Create pull request
    safe_print("\n=== CREATING PULL REQUEST ===")
    pr_result = framework.create_pull_request(suggestion_id)
    if pr_result["success"]:
        safe_print(f"PR created successfully: {pr_result['pr_data']['branch']}")

    # Show metrics
    safe_print("\n=== APPROVAL METRICS ===")
    metrics = framework.get_approval_metrics()
    for key, value in metrics.items():
        safe_print(f"{key}: {value}")

    # Save state
    framework.save_state()

    safe_print("\n=== SUGGEST MODE FRAMEWORK READY ===")


if __name__ == "__main__":
    main()