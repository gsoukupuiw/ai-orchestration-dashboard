#!/usr/bin/env python3
"""
Automated Code Analysis and Issue Detection
Static and dynamic analysis of AI Orchestration System
"""

import json
import subprocess
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Any, Optional
import ast
import sys
import os

# Add utils to path for safe_io
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from utils.safe_io import safe_print, safe_write_json
import re

class AutomatedAnalysis:
    """Comprehensive automated analysis of codebase"""

    def __init__(self, root_path: str = "."):
        self.root_path = Path(root_path).resolve()
        self.analysis_results = {
            "analysis_metadata": {
                "generated_at": datetime.now().isoformat(),
                "analysis_version": "1.0.0",
                "mode": "OBSERVE"
            },
            "static_analysis": {},
            "dynamic_analysis": {},
            "security_analysis": {},
            "performance_analysis": {},
            "dependency_analysis": {},
            "test_coverage": {},
            "issues_detected": []
        }

    def run_mypy_analysis(self) -> Dict[str, Any]:
        """Run MyPy type checking"""
        print("Running MyPy type analysis...")

        core_files = [
            "orchestrator/langgraph_orchestrator.py",
            "knowledge_base/hybrid_knowledge_base.py",
            "security/security_manager.py",
            "mcp_servers/mcp_protocol_server.py",
            "sandboxes/sandbox_manager.py",
            "monitoring/dashboard.py"
        ]

        mypy_results = {}
        for file_path in core_files:
            full_path = self.root_path / file_path
            if full_path.exists():
                try:
                    result = subprocess.run(
                        ["python", "-m", "mypy", str(full_path), "--ignore-missing-imports"],
                        capture_output=True, text=True, timeout=30
                    )

                    mypy_results[file_path] = {
                        "return_code": result.returncode,
                        "stdout": result.stdout,
                        "stderr": result.stderr,
                        "issues_count": len([line for line in result.stdout.split('\n') if 'error:' in line])
                    }
                except subprocess.TimeoutExpired:
                    mypy_results[file_path] = {"error": "timeout"}
                except Exception as e:
                    mypy_results[file_path] = {"error": str(e)}

        return mypy_results

    def analyze_python_syntax(self) -> Dict[str, Any]:
        """Analyze Python syntax and structure"""
        print("Analyzing Python syntax...")

        syntax_results = {
            "total_files": 0,
            "syntax_errors": 0,
            "files_with_errors": [],
            "complexity_analysis": {},
            "import_analysis": {}
        }

        core_dirs = ["orchestrator", "agents", "mcp_servers", "knowledge_base",
                    "security", "sandboxes", "monitoring"]

        for core_dir in core_dirs:
            dir_path = self.root_path / core_dir
            if dir_path.exists():
                py_files = list(dir_path.rglob("*.py"))

                for py_file in py_files:
                    if "__pycache__" in str(py_file):
                        continue

                    syntax_results["total_files"] += 1

                    try:
                        with open(py_file, 'r', encoding='utf-8', errors='ignore') as f:
                            content = f.read()

                        # Parse AST
                        tree = ast.parse(content)

                        # Analyze complexity
                        complexity = self.calculate_complexity(tree)
                        if complexity > 10:  # High complexity threshold
                            syntax_results["complexity_analysis"][str(py_file.relative_to(self.root_path))] = complexity

                        # Analyze imports
                        imports = self.extract_imports(tree)
                        syntax_results["import_analysis"][str(py_file.relative_to(self.root_path))] = imports

                    except SyntaxError as e:
                        syntax_results["syntax_errors"] += 1
                        syntax_results["files_with_errors"].append({
                            "file": str(py_file.relative_to(self.root_path)),
                            "error": str(e)
                        })
                    except Exception as e:
                        # File read error, but not syntax error
                        pass

        return syntax_results

    def calculate_complexity(self, tree: ast.AST) -> int:
        """Calculate cyclomatic complexity"""
        complexity = 1  # Base complexity

        for node in ast.walk(tree):
            if isinstance(node, (ast.If, ast.While, ast.For, ast.AsyncFor)):
                complexity += 1
            elif isinstance(node, ast.ExceptHandler):
                complexity += 1
            elif isinstance(node, (ast.And, ast.Or)):
                complexity += 1

        return complexity

    def extract_imports(self, tree: ast.AST) -> Dict[str, List[str]]:
        """Extract import information"""
        imports = {"standard": [], "third_party": [], "local": []}

        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    module = alias.name
                    imports[self.classify_import(module)].append(module)
            elif isinstance(node, ast.ImportFrom):
                if node.module:
                    imports[self.classify_import(node.module)].append(node.module)

        return imports

    def classify_import(self, module: str) -> str:
        """Classify import as standard, third-party, or local"""
        if module.startswith('.'):
            return "local"

        standard_libs = {
            'os', 'sys', 'json', 'time', 'datetime', 'pathlib', 'subprocess',
            'asyncio', 'logging', 'typing', 'dataclasses', 'enum', 'uuid',
            'hashlib', 'tempfile', 'shutil', 'socket', 're', 'random'
        }

        root_module = module.split('.')[0]
        if root_module in standard_libs:
            return "standard"
        else:
            return "third_party"

    def analyze_security_patterns(self) -> Dict[str, Any]:
        """Analyze for security anti-patterns"""
        print("Analyzing security patterns...")

        security_issues = {
            "potential_vulnerabilities": [],
            "hardcoded_secrets": [],
            "unsafe_patterns": [],
            "sql_injection_risks": [],
            "command_injection_risks": []
        }

        core_files = list(self.root_path.rglob("*.py"))[:50]  # Limit for performance

        for py_file in core_files:
            if "__pycache__" in str(py_file):
                continue

            try:
                with open(py_file, 'r', encoding='utf-8', errors='ignore') as f:
                    content = f.read()

                file_rel_path = str(py_file.relative_to(self.root_path))

                # Check for hardcoded secrets (basic patterns)
                secret_patterns = [
                    r'password\s*=\s*["\'][^"\']+["\']',
                    r'api_key\s*=\s*["\'][^"\']+["\']',
                    r'secret\s*=\s*["\'][^"\']+["\']',
                    r'token\s*=\s*["\'][^"\']+["\']'
                ]

                for pattern in secret_patterns:
                    matches = re.findall(pattern, content, re.IGNORECASE)
                    if matches:
                        security_issues["hardcoded_secrets"].append({
                            "file": file_rel_path,
                            "matches": len(matches)
                        })

                # Check for SQL injection risks
                sql_patterns = [
                    r'execute\s*\(\s*["\'][^"\']*%[^"\']*["\']',
                    r'query\s*\(\s*["\'][^"\']*\+[^"\']*["\']'
                ]

                for pattern in sql_patterns:
                    if re.search(pattern, content, re.IGNORECASE):
                        security_issues["sql_injection_risks"].append({
                            "file": file_rel_path,
                            "pattern": "string_formatting_in_sql"
                        })

                # Check for command injection risks
                if 'subprocess' in content and 'shell=True' in content:
                    security_issues["command_injection_risks"].append({
                        "file": file_rel_path,
                        "issue": "subprocess_with_shell_true"
                    })

                # Check for unsafe patterns
                unsafe_patterns = ['eval(', 'exec(', 'pickle.loads']
                for pattern in unsafe_patterns:
                    if pattern in content:
                        security_issues["unsafe_patterns"].append({
                            "file": file_rel_path,
                            "pattern": pattern
                        })

            except Exception:
                continue

        return security_issues

    def analyze_performance_patterns(self) -> Dict[str, Any]:
        """Analyze for performance anti-patterns"""
        print("Analyzing performance patterns...")

        performance_issues = {
            "blocking_operations": [],
            "inefficient_loops": [],
            "memory_leaks": [],
            "database_n_plus_1": []
        }

        core_files = [
            "orchestrator/langgraph_orchestrator.py",
            "knowledge_base/hybrid_knowledge_base.py",
            "mcp_servers/mcp_protocol_server.py"
        ]

        for file_path in core_files:
            full_path = self.root_path / file_path
            if full_path.exists():
                try:
                    with open(full_path, 'r', encoding='utf-8', errors='ignore') as f:
                        content = f.read()

                    # Check for blocking operations in async functions
                    if 'async def' in content and 'time.sleep(' in content:
                        performance_issues["blocking_operations"].append({
                            "file": file_path,
                            "issue": "time.sleep_in_async_function"
                        })

                    # Check for nested loops with database operations
                    lines = content.split('\n')
                    in_loop = False
                    loop_depth = 0

                    for i, line in enumerate(lines):
                        stripped = line.strip()
                        if stripped.startswith('for ') or stripped.startswith('while '):
                            loop_depth += 1
                            in_loop = True
                        elif stripped.startswith('def ') or stripped.startswith('class '):
                            loop_depth = 0
                            in_loop = False
                        elif in_loop and loop_depth > 1:
                            if any(db_op in stripped for db_op in ['query', 'select', 'insert', 'update']):
                                performance_issues["database_n_plus_1"].append({
                                    "file": file_path,
                                    "line": i + 1,
                                    "issue": "potential_n_plus_1_query"
                                })

                except Exception:
                    continue

        return performance_issues

    def analyze_dependencies(self) -> Dict[str, Any]:
        """Analyze dependencies and versions"""
        print("Analyzing dependencies...")

        dep_analysis = {
            "requirements_files": [],
            "dependency_counts": {},
            "version_conflicts": [],
            "outdated_packages": []
        }

        # Check requirements files
        req_files = ["requirements.txt", "pyproject.toml", "setup.py", "Pipfile"]

        for req_file in req_files:
            file_path = self.root_path / req_file
            if file_path.exists():
                try:
                    content = file_path.read_text(encoding='utf-8')
                    dep_analysis["requirements_files"].append({
                        "file": req_file,
                        "size": len(content),
                        "lines": len(content.splitlines())
                    })
                except Exception:
                    continue

        # Analyze import usage
        import_counts = {}
        core_files = list(self.root_path.rglob("*.py"))[:20]  # Sample

        for py_file in core_files:
            if "__pycache__" in str(py_file):
                continue

            try:
                with open(py_file, 'r', encoding='utf-8', errors='ignore') as f:
                    content = f.read()

                tree = ast.parse(content)
                for node in ast.walk(tree):
                    if isinstance(node, ast.Import):
                        for alias in node.names:
                            module = alias.name.split('.')[0]
                            import_counts[module] = import_counts.get(module, 0) + 1
                    elif isinstance(node, ast.ImportFrom) and node.module:
                        module = node.module.split('.')[0]
                        import_counts[module] = import_counts.get(module, 0) + 1

            except Exception:
                continue

        dep_analysis["dependency_counts"] = dict(sorted(import_counts.items(), key=lambda x: x[1], reverse=True)[:20])

        return dep_analysis

    def analyze_test_coverage(self) -> Dict[str, Any]:
        """Analyze test coverage"""
        print("Analyzing test coverage...")

        coverage_analysis = {
            "test_files": 0,
            "production_files": 0,
            "test_to_prod_ratio": 0.0,
            "test_directories": [],
            "untested_modules": []
        }

        # Find test files
        test_files = list(self.root_path.rglob("test*.py")) + list(self.root_path.rglob("*test.py"))
        test_files = [f for f in test_files if "__pycache__" not in str(f)]

        coverage_analysis["test_files"] = len(test_files)

        # Find production files
        prod_files = []
        core_dirs = ["orchestrator", "agents", "mcp_servers", "knowledge_base", "security", "sandboxes"]

        for core_dir in core_dirs:
            dir_path = self.root_path / core_dir
            if dir_path.exists():
                py_files = [f for f in dir_path.rglob("*.py") if "__pycache__" not in str(f)]
                prod_files.extend(py_files)

        coverage_analysis["production_files"] = len(prod_files)

        if len(prod_files) > 0:
            coverage_analysis["test_to_prod_ratio"] = len(test_files) / len(prod_files)

        # Check for test directories
        for path in self.root_path.rglob("*"):
            if path.is_dir() and "test" in path.name.lower():
                coverage_analysis["test_directories"].append(str(path.relative_to(self.root_path)))

        return coverage_analysis

    def detect_issues(self) -> List[Dict[str, Any]]:
        """Detect and prioritize issues based on analysis"""
        issues = []

        # High severity issues
        if self.analysis_results["security_analysis"].get("command_injection_risks"):
            issues.append({
                "severity": "S0",
                "category": "security",
                "title": "Command Injection Risk",
                "description": "subprocess calls with shell=True detected",
                "impact": "high",
                "frequency": "low",
                "complexity": "medium",
                "auto_fixable": True
            })

        if self.analysis_results["security_analysis"].get("hardcoded_secrets"):
            issues.append({
                "severity": "S1",
                "category": "security",
                "title": "Hardcoded Secrets",
                "description": "Potential hardcoded secrets found in code",
                "impact": "high",
                "frequency": "low",
                "complexity": "low",
                "auto_fixable": True
            })

        # Performance issues
        if self.analysis_results["performance_analysis"].get("blocking_operations"):
            issues.append({
                "severity": "S2",
                "category": "performance",
                "title": "Blocking Operations in Async Code",
                "description": "time.sleep() found in async functions",
                "impact": "medium",
                "frequency": "medium",
                "complexity": "low",
                "auto_fixable": True
            })

        # Code quality issues
        syntax_errors = self.analysis_results["static_analysis"].get("syntax_errors", 0)
        if syntax_errors > 0:
            issues.append({
                "severity": "S1",
                "category": "code_quality",
                "title": "Syntax Errors",
                "description": f"{syntax_errors} syntax errors detected",
                "impact": "high",
                "frequency": "high",
                "complexity": "low",
                "auto_fixable": False
            })

        # Test coverage issues
        test_ratio = self.analysis_results["test_coverage"].get("test_to_prod_ratio", 0)
        if test_ratio < 0.3:
            issues.append({
                "severity": "S3",
                "category": "testing",
                "title": "Low Test Coverage",
                "description": f"Test to production ratio: {test_ratio:.2f}",
                "impact": "medium",
                "frequency": "low",
                "complexity": "high",
                "auto_fixable": False
            })

        return issues

    def run_comprehensive_analysis(self) -> Dict[str, Any]:
        """Run all analysis phases"""
        print("Starting comprehensive codebase analysis...")

        # Static analysis
        self.analysis_results["static_analysis"] = self.analyze_python_syntax()

        # Type checking
        mypy_results = self.run_mypy_analysis()
        self.analysis_results["static_analysis"]["mypy_results"] = mypy_results

        # Security analysis
        self.analysis_results["security_analysis"] = self.analyze_security_patterns()

        # Performance analysis
        self.analysis_results["performance_analysis"] = self.analyze_performance_patterns()

        # Dependency analysis
        self.analysis_results["dependency_analysis"] = self.analyze_dependencies()

        # Test coverage
        self.analysis_results["test_coverage"] = self.analyze_test_coverage()

        # Issue detection
        self.analysis_results["issues_detected"] = self.detect_issues()

        print(f"Analysis complete. Found {len(self.analysis_results['issues_detected'])} issues.")

        return self.analysis_results

    def save_analysis(self, filename: str = "discovery/analysis_report.json") -> str:
        """Save analysis results"""
        output_path = self.root_path / filename
        output_path.parent.mkdir(parents=True, exist_ok=True)

        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(self.analysis_results, f, indent=2, default=str)

        print(f"Analysis report saved to {output_path}")
        return str(output_path)

def main():
    """Main analysis function"""
    analyzer = AutomatedAnalysis()
    results = analyzer.run_comprehensive_analysis()
    report_path = analyzer.save_analysis()

    # Print summary
    print("\nANALYSIS SUMMARY:")
    print(f"  Total Python files analyzed: {results['static_analysis'].get('total_files', 0)}")
    print(f"  Syntax errors: {results['static_analysis'].get('syntax_errors', 0)}")
    print(f"  Security issues: {len(results['security_analysis'].get('potential_vulnerabilities', []))}")
    print(f"  Performance issues: {len(results['performance_analysis'].get('blocking_operations', []))}")
    print(f"  Test coverage ratio: {results['test_coverage'].get('test_to_prod_ratio', 0):.2f}")
    print(f"  Total issues detected: {len(results['issues_detected'])}")

    return results

if __name__ == "__main__":
    main()