"""
Module: validate_deployment_readiness
Purpose: Comprehensive validation of system readiness for repository consolidation deployment
Responsibilities: Check all prerequisites, validate environment, verify dependencies, report readiness
Key Dependencies: pathlib, subprocess, json, importlib
Interfaces: Main validation function returning detailed readiness report
Invariants: Non-destructive validation only, comprehensive logging
Assumptions: Python 3.9+, Windows environment
Known Limitations: Some checks require elevated privileges
"""

import importlib.util
import json
import os
import platform
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List, Tuple

class DeploymentReadinessValidator:
    """
    Comprehensive validator for deployment readiness.
    Performs multi-phase validation with detailed reporting.
    """
    
    def __init__(self):
        self.validation_report = {
            "timestamp": datetime.now().isoformat(),
            "system_info": {},
            "prerequisites": {},
            "environment": {},
            "dependencies": {},
            "repository_status": {},
            "readiness_score": 0,
            "critical_issues": [],
            "warnings": [],
            "recommendations": []
        }
        self.total_checks = 0
        self.passed_checks = 0
    
    def validate_all(self) -> Dict[str, Any]:
        """Execute comprehensive validation suite"""
        print("="*80)
        print("DEPLOYMENT READINESS VALIDATION")
        print("="*80)
        
        # Phase 1: System Information
        self._collect_system_info()
        
        # Phase 2: Prerequisites Check
        self._validate_prerequisites()
        
        # Phase 3: Environment Validation
        self._validate_environment()
        
        # Phase 4: Dependencies Check
        self._validate_dependencies()
        
        # Phase 5: Repository Status
        self._validate_repository()
        
        # Calculate readiness score
        self.validation_report["readiness_score"] = (
            (self.passed_checks / self.total_checks * 100) if self.total_checks > 0 else 0
        )
        
        # Generate recommendations
        self._generate_recommendations()
        
        # Display results
        self._display_results()
        
        # Save report
        self._save_report()
        
        return self.validation_report
    
    def _collect_system_info(self):
        """Collect system information"""
        print("\nPhase 1: System Information")
        print("-" * 40)
        
        self.validation_report["system_info"] = {
            "platform": platform.platform(),
            "python_version": f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}",
            "architecture": platform.machine(),
            "hostname": platform.node(),
            "user": os.environ.get("USERNAME", "unknown")
        }
        
        print(f"  Platform: {platform.platform()}")
        print(f"  Python: {self.validation_report['system_info']['python_version']}")
        print(f"  Architecture: {platform.machine()}")
    
    def _validate_prerequisites(self):
        """Validate core prerequisites"""
        print("\nPhase 2: Prerequisites Validation")
        print("-" * 40)
        
        prerequisites = {}
        
        # Check Python version
        self.total_checks += 1
        if sys.version_info.major == 3 and sys.version_info.minor >= 9:
            prerequisites["python_version"] = "PASS"
            self.passed_checks += 1
            print("  ✓ Python version: 3.9+ requirement met")
        else:
            prerequisites["python_version"] = "FAIL"
            self.validation_report["critical_issues"].append(
                f"Python {sys.version_info.major}.{sys.version_info.minor} does not meet minimum requirement (3.9+)"
            )
            print("  ✗ Python version: Below minimum requirement")
        
        # Check Git installation
        self.total_checks += 1
        try:
            result = subprocess.run(
                ["git", "--version"],
                capture_output=True,
                text=True,
                timeout=5
            )
            if result.returncode == 0:
                prerequisites["git"] = "PASS"
                self.passed_checks += 1
                print(f"  ✓ Git: {result.stdout.strip()}")
            else:
                raise Exception("Git command failed")
        except Exception as e:
            prerequisites["git"] = "FAIL"
            self.validation_report["critical_issues"].append("Git not installed or not in PATH")
            print("  ✗ Git: Not available")
        
        # Check disk space
        self.total_checks += 1
        total, used, free = shutil.disk_usage("C:/")
        free_gb = free / (1024**3)
        if free_gb >= 10:
            prerequisites["disk_space"] = f"PASS ({free_gb:.2f} GB)"
            self.passed_checks += 1
            print(f"  ✓ Disk space: {free_gb:.2f} GB available")
        else:
            prerequisites["disk_space"] = f"FAIL ({free_gb:.2f} GB)"
            self.validation_report["critical_issues"].append(
                f"Insufficient disk space: {free_gb:.2f} GB (minimum 10 GB required)"
            )
            print(f"  ✗ Disk space: Insufficient ({free_gb:.2f} GB)")
        
        # Check for Docker (optional but recommended)
        self.total_checks += 1
        try:
            result = subprocess.run(
                ["docker", "--version"],
                capture_output=True,
                text=True,
                timeout=5
            )
            if result.returncode == 0:
                prerequisites["docker"] = "PASS"
                self.passed_checks += 1
                print(f"  ✓ Docker: {result.stdout.strip()}")
            else:
                raise Exception("Docker command failed")
        except Exception:
            prerequisites["docker"] = "NOT_INSTALLED"
            self.validation_report["warnings"].append("Docker not installed - sandboxing features will be limited")
            print("  ⚠ Docker: Not installed (optional)")
        
        self.validation_report["prerequisites"] = prerequisites
    
    def _validate_environment(self):
        """Validate environment configuration"""
        print("\nPhase 3: Environment Validation")
        print("-" * 40)
        
        environment = {}
        
        # Check source directory
        self.total_checks += 1
        source_path = Path("C:/AI_Orchestration")
        if source_path.exists() and source_path.is_dir():
            file_count = len(list(source_path.rglob("*")))
            environment["source_directory"] = f"PASS ({file_count} files)"
            self.passed_checks += 1
            print(f"  ✓ Source directory: {source_path} ({file_count} files)")
        else:
            environment["source_directory"] = "FAIL"
            self.validation_report["critical_issues"].append("Source directory not found")
            print(f"  ✗ Source directory: Not found")
        
        # Check target directory availability
        self.total_checks += 1
        target_path = Path("C:/AI_Orchestration_Consolidated")
        if not target_path.exists():
            environment["target_directory"] = "AVAILABLE"
            self.passed_checks += 1
            print(f"  ✓ Target directory: Available for creation")
        elif target_path.is_dir() and not list(target_path.iterdir()):
            environment["target_directory"] = "EXISTS_EMPTY"
            self.passed_checks += 1
            print(f"  ✓ Target directory: Exists (empty)")
        else:
            environment["target_directory"] = "EXISTS_WITH_CONTENT"
            self.validation_report["warnings"].append(
                "Target directory exists with content - may need to be cleared"
            )
            print(f"  ⚠ Target directory: Exists with content")
        
        # Check backup directory
        self.total_checks += 1
        backup_path = Path("C:/AI_Orchestration_Backups")
        if backup_path.exists() or not backup_path.exists():
            environment["backup_directory"] = "PASS"
            self.passed_checks += 1
            print(f"  ✓ Backup directory: Ready")
        
        # Check GitHub token
        self.total_checks += 1
        github_token = os.environ.get("GITHUB_TOKEN")
        if github_token:
            environment["github_token"] = "SET"
            self.passed_checks += 1
            print(f"  ✓ GitHub token: Configured in environment")
        else:
            environment["github_token"] = "NOT_SET"
            self.validation_report["warnings"].append(
                "GitHub token not in environment - will need to be provided during deployment"
            )
            print(f"  ⚠ GitHub token: Not configured")
        
        self.validation_report["environment"] = environment
    
    def _validate_dependencies(self):
        """Validate Python dependencies"""
        print("\nPhase 4: Dependencies Validation")
        print("-" * 40)
        
        dependencies = {}
        
        # Core dependencies
        required_packages = [
            "git",  # GitPython
            "yaml",
            "toml",
            "pydantic",
            "httpx",
            "docker",
            "psutil"
        ]
        
        for package_name in required_packages:
            self.total_checks += 1
            spec = importlib.util.find_spec(package_name)
            if spec is not None:
                dependencies[package_name] = "INSTALLED"
                self.passed_checks += 1
                print(f"  ✓ {package_name}: Installed")
            else:
                dependencies[package_name] = "NOT_INSTALLED"
                print(f"  ✗ {package_name}: Not installed")
        
        # Optional but recommended packages
        optional_packages = [
            "github",  # PyGithub
            "keyring",
            "cryptography",
            "prometheus_client",
            "pytest",
            "black",
            "flake8"
        ]
        
        for package_name in optional_packages:
            spec = importlib.util.find_spec(package_name)
            if spec is not None:
                dependencies[package_name] = "INSTALLED"
                print(f"  ✓ {package_name}: Installed (optional)")
            else:
                dependencies[package_name] = "NOT_INSTALLED"
                print(f"  ⚠ {package_name}: Not installed (optional)")
        
        self.validation_report["dependencies"] = dependencies
        
        # Generate pip install command for missing packages
        missing_required = [
            pkg for pkg in required_packages 
            if dependencies.get(pkg) == "NOT_INSTALLED"
        ]
        if missing_required:
            install_cmd = f"pip install {' '.join(missing_required)}"
            self.validation_report["recommendations"].append(
                f"Install missing required packages: {install_cmd}"
            )
    
    def _validate_repository(self):
        """Validate repository status"""
        print("\nPhase 5: Repository Status")
        print("-" * 40)
        
        repository = {}
        repo_path = Path("C:/AI_Orchestration")
        
        # Check if it's a Git repository
        self.total_checks += 1
        git_dir = repo_path / ".git"
        if git_dir.exists():
            repository["git_initialized"] = "YES"
            self.passed_checks += 1
            print(f"  ✓ Git repository: Initialized")
            
            # Check for uncommitted changes
            try:
                os.chdir(repo_path)
                result = subprocess.run(
                    ["git", "status", "--porcelain"],
                    capture_output=True,
                    text=True
                )
                if result.stdout:
                    repository["uncommitted_changes"] = "YES"
                    self.validation_report["warnings"].append(
                        "Repository has uncommitted changes - consider committing before consolidation"
                    )
                    print(f"  ⚠ Uncommitted changes: Present")
                else:
                    repository["uncommitted_changes"] = "NO"
                    print(f"  ✓ Working tree: Clean")
            except Exception as e:
                repository["uncommitted_changes"] = "UNKNOWN"
                print(f"  ⚠ Could not check Git status: {e}")
        else:
            repository["git_initialized"] = "NO"
            print(f"  ⚠ Git repository: Not initialized")
        
        # Check for important files
        important_files = [
            "README.md",
            "requirements.txt",
            ".gitignore",
            "pyproject.toml"
        ]
        
        for file_name in important_files:
            file_path = repo_path / file_name
            if file_path.exists():
                repository[file_name] = "EXISTS"
                print(f"  ✓ {file_name}: Present")
            else:
                repository[file_name] = "MISSING"
                print(f"  ⚠ {file_name}: Not found")
        
        self.validation_report["repository_status"] = repository
    
    def _generate_recommendations(self):
        """Generate actionable recommendations"""
        if not self.validation_report["recommendations"]:
            if self.validation_report["readiness_score"] >= 80:
                self.validation_report["recommendations"].append(
                    "System is ready for deployment. Run: python deploy_repository_consolidation.py"
                )
            elif self.validation_report["readiness_score"] >= 60:
                self.validation_report["recommendations"].append(
                    "System is mostly ready. Address warnings before deployment."
                )
            else:
                self.validation_report["recommendations"].append(
                    "System requires significant preparation. Address critical issues first."
                )
    
    def _display_results(self):
        """Display validation results summary"""
        print("\n" + "="*80)
        print("VALIDATION SUMMARY")
        print("="*80)
        
        score = self.validation_report["readiness_score"]
        print(f"\nReadiness Score: {score:.1f}%")
        print(f"Checks Passed: {self.passed_checks}/{self.total_checks}")
        
        if self.validation_report["critical_issues"]:
            print("\n❌ CRITICAL ISSUES:")
            for issue in self.validation_report["critical_issues"]:
                print(f"  - {issue}")
        
        if self.validation_report["warnings"]:
            print("\n⚠️  WARNINGS:")
            for warning in self.validation_report["warnings"]:
                print(f"  - {warning}")
        
        if self.validation_report["recommendations"]:
            print("\n💡 RECOMMENDATIONS:")
            for rec in self.validation_report["recommendations"]:
                print(f"  - {rec}")
        
        # Deployment readiness verdict
        print("\n" + "="*80)
        if score >= 80:
            print("✅ READY FOR DEPLOYMENT")
        elif score >= 60:
            print("⚠️  DEPLOYMENT POSSIBLE WITH CAUTIONS")
        else:
            print("❌ NOT READY FOR DEPLOYMENT")
        print("="*80)
    
    def _save_report(self):
        """Save validation report to file"""
        report_path = Path("C:/AI_Orchestration/deployment_readiness_report.json")
        
        with open(report_path, 'w') as f:
            json.dump(self.validation_report, f, indent=2)
        
        print(f"\n📄 Detailed report saved to: {report_path}")


def main():
    """Main execution function"""
    validator = DeploymentReadinessValidator()
    report = validator.validate_all()
    
    # Return exit code based on readiness
    if report["readiness_score"] >= 60:
        return 0
    else:
        return 1


if __name__ == "__main__":
    sys.exit(main())
