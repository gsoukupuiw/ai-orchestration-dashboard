#!/usr/bin/env python3
"""
System Discovery and Manifest Generator
Comprehensive inventory of AI Orchestration System components
"""

import json
import os
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Any, Optional, Union
import hashlib
import platform
import psutil
import socket
import sys

# Add utils to path for safe_io
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from utils.safe_io import safe_print, safe_write_json


class SystemDiscovery:
    """Comprehensive system discovery and manifest generation"""

    def __init__(self, root_path: str = "."):
        self.root_path = Path(root_path).resolve()
        self.manifest = {
            "discovery_metadata": {
                "generated_at": datetime.now(timezone.utc).isoformat(),
                "discovery_version": "1.0.0",
                "system_info": self.get_system_info(),
                "discovery_mode": "OBSERVE"
            },
            "repositories": [],
            "services": [],
            "containers": [],
            "mcp_endpoints": [],
            "litellm_config": {},
            "ollama_instances": [],
            "knowledge_bases": [],
            "message_buses": [],
            "infrastructure": {},
            "ci_pipelines": [],
            "secret_stores": [],
            "sandbox_configs": [],
            "monitoring_endpoints": [],
            "code_analysis": {},
            "health_summary": {}
        }

    def get_system_info(self) -> Dict[str, Any]:
        """Gather system information"""
        try:
            return {
                "hostname": socket.gethostname(),
                "platform": platform.platform(),
                "python_version": platform.python_version(),
                "cpu_count": psutil.cpu_count(),
                "memory_gb": round(psutil.virtual_memory().total / (1024**3), 2),
                "disk_usage_gb": round(psutil.disk_usage(str(self.root_path)).total / (1024**3), 2),
                "network_interfaces": len(psutil.net_if_addrs()),
                "boot_time": datetime.fromtimestamp(psutil.boot_time()).isoformat()
            }
        except Exception as e:
            return {"error": str(e)}

    def discover_repositories(self) -> List[Dict[str, Any]]:
        """Discover Git repositories and their status"""
        repos = []

        try:
            # Check if current directory is a Git repo
            git_dir = self.root_path / ".git"
            if git_dir.exists():
                repo_info = self.analyze_git_repo(self.root_path)
                repos.append(repo_info)

            # Look for submodules or other repos
            for item in self.root_path.rglob(".git"):
                if item.is_dir() and item != git_dir:
                    repo_path = item.parent
                    repo_info = self.analyze_git_repo(repo_path)
                    repos.append(repo_info)

        except Exception as e:
            repos.append({"error": f"Repository discovery failed: {e}"})

        return repos

    def analyze_git_repo(self, repo_path: Path) -> Dict[str, Any]:
        """Analyze a Git repository"""
        try:
            # Basic Git info
            result = subprocess.run(
                ["git", "rev-parse", "--show-toplevel"],
                cwd=repo_path, capture_output=True, text=True
            )

            if result.returncode != 0:
                return {"path": str(repo_path), "status": "not_git_repo"}

            repo_info = {
                "path": str(repo_path),
                "type": "git",
                "status": "active"
            }

            # Current branch
            try:
                result = subprocess.run(
                    ["git", "branch", "--show-current"],
                    cwd=repo_path, capture_output=True, text=True
                )
                repo_info["current_branch"] = result.stdout.strip()
            except:
                repo_info["current_branch"] = "unknown"

            # Remote origin
            try:
                result = subprocess.run(
                    ["git", "remote", "get-url", "origin"],
                    cwd=repo_path, capture_output=True, text=True
                )
                repo_info["remote_origin"] = result.stdout.strip()
            except:
                repo_info["remote_origin"] = "none"

            # Last commit
            try:
                result = subprocess.run(
                    ["git", "log", "-1", "--format=%H|%s|%an|%ad"],
                    cwd=repo_path, capture_output=True, text=True
                )
                if result.stdout.strip():
                    parts = result.stdout.strip().split("|")
                    repo_info["last_commit"] = {
                        "hash": parts[0] if len(parts) > 0 else "unknown",
                        "message": parts[1] if len(parts) > 1 else "unknown",
                        "author": parts[2] if len(parts) > 2 else "unknown",
                        "date": parts[3] if len(parts) > 3 else "unknown"
                    }
            except:
                repo_info["last_commit"] = {"error": "Could not retrieve"}

            # File counts
            try:
                py_files = list(repo_path.rglob("*.py"))
                yaml_files = list(repo_path.rglob("*.yaml")) + list(repo_path.rglob("*.yml"))
                json_files = list(repo_path.rglob("*.json"))

                repo_info["file_counts"] = {
                    "python_files": len(py_files),
                    "yaml_files": len(yaml_files),
                    "json_files": len(json_files),
                    "total_files": len(list(repo_path.rglob("*")))
                }
            except:
                repo_info["file_counts"] = {"error": "Could not count files"}

            return repo_info

        except Exception as e:
            return {
                "path": str(repo_path),
                "error": f"Analysis failed: {e}"
            }

    def discover_services(self) -> List[Dict[str, Any]]:
        """Discover running services and processes"""
        services = []

        try:
            # Check for common AI/ML services
            target_processes = [
                "python", "streamlit", "jupyter", "ollama", "docker",
                "redis", "postgres", "qdrant", "neo4j", "litellm"
            ]

            for proc in psutil.process_iter(['pid', 'name', 'cmdline', 'cpu_percent', 'memory_percent']):
                try:
                    proc_info = proc.info
                    proc_name = proc_info['name'].lower()

                    if any(target in proc_name for target in target_processes):
                        service_info = {
                            "pid": proc_info['pid'],
                            "name": proc_info['name'],
                            "cmdline": ' '.join(proc_info['cmdline']) if proc_info['cmdline'] else "",
                            "cpu_percent": proc_info['cpu_percent'],
                            "memory_percent": proc_info['memory_percent'],
                            "status": "running",
                            "type": self.classify_service(proc_name, proc_info['cmdline'])
                        }
                        services.append(service_info)

                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue

        except Exception as e:
            services.append({"error": f"Service discovery failed: {e}"})

        return services

    def classify_service(self, name: str, cmdline: List[str]) -> str:
        """Classify service type based on name and command line"""
        cmdline_str = ' '.join(cmdline) if cmdline else ""

        if "streamlit" in name or "streamlit" in cmdline_str:
            return "monitoring_dashboard"
        elif "ollama" in name or "ollama" in cmdline_str:
            return "local_llm"
        elif "redis" in name:
            return "cache_database"
        elif "postgres" in name:
            return "relational_database"
        elif "qdrant" in name:
            return "vector_database"
        elif "neo4j" in name:
            return "graph_database"
        elif "docker" in name:
            return "container_runtime"
        elif "jupyter" in name or "notebook" in cmdline_str:
            return "development_environment"
        elif "python" in name:
            if "mcp" in cmdline_str:
                return "mcp_server"
            elif "orchestrator" in cmdline_str:
                return "orchestration_service"
            elif "test" in cmdline_str:
                return "test_runner"
            else:
                return "python_service"
        else:
            return "unknown"

    def discover_containers(self) -> List[Dict[str, Any]]:
        """Discover Docker containers"""
        containers = []

        try:
            # Try to get Docker container information
            result = subprocess.run(
                ["docker", "ps", "--format", "{{.ID}}|{{.Image}}|{{.Names}}|{{.Status}}|{{.Ports}}"],
                capture_output=True, text=True, timeout=10
            )

            if result.returncode == 0:
                for line in result.stdout.strip().split('\n'):
                    if line:
                        parts = line.split('|')
                        if len(parts) >= 4:
                            containers.append({
                                "id": parts[0],
                                "image": parts[1],
                                "name": parts[2],
                                "status": parts[3],
                                "ports": parts[4] if len(parts) > 4 else "",
                                "type": "docker"
                            })
            else:
                containers.append({"status": "docker_not_available", "error": result.stderr})

        except Exception as e:
            containers.append({"error": f"Container discovery failed: {e}"})

        return containers

    def discover_mcp_endpoints(self) -> List[Dict[str, Any]]:
        """Discover MCP endpoints and servers"""
        endpoints = []

        try:
            # Look for MCP server configurations
            mcp_files = list(self.root_path.rglob("*mcp*"))

            for file_path in mcp_files:
                if file_path.is_file() and file_path.suffix in ['.py', '.json', '.yaml', '.yml']:
                    endpoint_info = {
                        "path": str(file_path.relative_to(self.root_path)),
                        "type": "mcp_config" if file_path.suffix in ['.json', '.yaml', '.yml'] else "mcp_server",
                        "size_bytes": file_path.stat().st_size,
                        "last_modified": datetime.fromtimestamp(file_path.stat().st_mtime).isoformat()
                    }

                    # Try to extract endpoint information
                    if file_path.suffix == '.py':
                        try:
                            content = file_path.read_text(encoding='utf-8')
                            if 'websocket' in content.lower() or 'ws://' in content:
                                endpoint_info["transport"] = "websocket"
                            if '8765' in content:
                                endpoint_info["default_port"] = 8765
                        except:
                            pass

                    endpoints.append(endpoint_info)

        except Exception as e:
            endpoints.append({"error": f"MCP discovery failed: {e}"})

        return endpoints

    def discover_litellm_config(self) -> Dict[str, Any]:
        """Discover LiteLLM configuration"""
        config = {}

        try:
            litellm_files = [
                "config/litellm_config.yaml",
                "config/litellm_minimal.yaml",
                "litellm_config.yaml",
                "litellm.yaml"
            ]

            for config_file in litellm_files:
                file_path = self.root_path / config_file
                if file_path.exists():
                    try:
                        import yaml
                        with open(file_path, 'r') as f:
                            data = yaml.safe_load(f)

                        config[config_file] = {
                            "path": config_file,
                            "models_configured": len(data.get('model_list', [])),
                            "size_bytes": file_path.stat().st_size,
                            "last_modified": datetime.fromtimestamp(file_path.stat().st_mtime).isoformat()
                        }

                        if 'model_list' in data:
                            models = []
                            for model in data['model_list']:
                                model_info = {
                                    "model_name": model.get('model_name', 'unknown'),
                                    "litellm_params": model.get('litellm_params', {})
                                }
                                models.append(model_info)
                            config[config_file]["models"] = models

                    except Exception as e:
                        config[config_file] = {"error": f"Parse error: {e}"}

        except Exception as e:
            config["error"] = f"LiteLLM discovery failed: {e}"

        return config

    def discover_knowledge_bases(self) -> List[Dict[str, Any]]:
        """Discover knowledge base instances"""
        kb_instances = []

        try:
            # Look for knowledge base related files
            kb_paths = [
                "knowledge_base",
                "vector_store",
                "embeddings",
                "documents",
                "corpus"
            ]

            for kb_path in kb_paths:
                path = self.root_path / kb_path
                if path.exists():
                    kb_info = {
                        "path": kb_path,
                        "type": "knowledge_base",
                        "exists": True
                    }

                    if path.is_dir():
                        try:
                            files = list(path.rglob("*"))
                            kb_info.update({
                                "total_files": len([f for f in files if f.is_file()]),
                                "total_size_mb": sum(f.stat().st_size for f in files if f.is_file()) / (1024*1024),
                                "subdirectories": len([d for d in files if d.is_dir()])
                            })
                        except:
                            kb_info["analysis_error"] = "Could not analyze directory"

                    kb_instances.append(kb_info)

            # Look for vector database files
            vector_files = list(self.root_path.rglob("*.qdrant")) + list(self.root_path.rglob("*.faiss"))
            for vf in vector_files:
                kb_instances.append({
                    "path": str(vf.relative_to(self.root_path)),
                    "type": "vector_index",
                    "size_mb": vf.stat().st_size / (1024*1024)
                })

        except Exception as e:
            kb_instances.append({"error": f"Knowledge base discovery failed: {e}"})

        return kb_instances

    def discover_monitoring_endpoints(self) -> List[Dict[str, Any]]:
        """Discover monitoring and observability endpoints"""
        endpoints = []

        try:
            # Check for common monitoring ports
            monitoring_ports = [8501, 3000, 9090, 9093, 8080, 8000]

            for port in monitoring_ports:
                try:
                    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                    sock.settimeout(1)
                    result = sock.connect_ex(('localhost', port))
                    sock.close()

                    if result == 0:
                        endpoint_info = {
                            "endpoint": f"localhost:{port}",
                            "status": "listening",
                            "type": self.classify_monitoring_port(port)
                        }
                        endpoints.append(endpoint_info)
                except:
                    continue

            # Look for monitoring configuration files
            monitoring_files = list(self.root_path.rglob("*monitoring*")) + \
                             list(self.root_path.rglob("*dashboard*")) + \
                             list(self.root_path.rglob("*metrics*"))

            for mf in monitoring_files:
                if mf.is_file() and mf.suffix in ['.py', '.yaml', '.yml', '.json']:
                    endpoints.append({
                        "path": str(mf.relative_to(self.root_path)),
                        "type": "monitoring_config",
                        "size_bytes": mf.stat().st_size,
                        "last_modified": datetime.fromtimestamp(mf.stat().st_mtime).isoformat()
                    })

        except Exception as e:
            endpoints.append({"error": f"Monitoring discovery failed: {e}"})

        return endpoints

    def classify_monitoring_port(self, port: int) -> str:
        """Classify monitoring service by port"""
        port_map = {
            8501: "streamlit_dashboard",
            3000: "grafana",
            9090: "prometheus",
            9093: "alertmanager",
            8080: "generic_web",
            8000: "generic_api"
        }
        return port_map.get(port, "unknown_service")

    def analyze_code_structure(self) -> Dict[str, Any]:
        """Analyze code structure and quality metrics"""
        analysis = {}

        try:
            # Count file types
            file_types = {}
            total_loc = 0

            for file_path in self.root_path.rglob("*"):
                if file_path.is_file():
                    suffix = file_path.suffix
                    file_types[suffix] = file_types.get(suffix, 0) + 1

                    if suffix == '.py':
                        try:
                            lines = len(file_path.read_text(encoding='utf-8', errors='ignore').splitlines())
                            total_loc += lines
                        except:
                            pass

            analysis.update({
                "file_types": file_types,
                "total_python_loc": total_loc,
                "code_files": file_types.get('.py', 0)
            })

            # Directory structure analysis
            directories = {}
            for dir_path in self.root_path.rglob("*"):
                if dir_path.is_dir():
                    rel_path = dir_path.relative_to(self.root_path)
                    if len(rel_path.parts) <= 2:  # Don't go too deep
                        py_files = len(list(dir_path.glob("*.py")))
                        if py_files > 0:
                            directories[str(rel_path)] = {
                                "python_files": py_files,
                                "type": self.classify_directory(str(rel_path))
                            }

            analysis["directory_structure"] = directories

        except Exception as e:
            analysis["error"] = f"Code analysis failed: {e}"

        return analysis

    def classify_directory(self, dir_name: str) -> str:
        """Classify directory by name"""
        dir_lower = dir_name.lower()
        if 'test' in dir_lower:
            return "testing"
        elif 'config' in dir_lower:
            return "configuration"
        elif 'monitor' in dir_lower:
            return "monitoring"
        elif 'agent' in dir_lower:
            return "agents"
        elif 'orchestrat' in dir_lower:
            return "orchestration"
        elif 'security' in dir_lower:
            return "security"
        elif 'sandbox' in dir_lower:
            return "sandboxing"
        elif 'knowledge' in dir_lower:
            return "knowledge_base"
        elif 'mcp' in dir_lower:
            return "mcp_protocol"
        elif 'script' in dir_lower:
            return "automation"
        elif 'validation' in dir_lower:
            return "validation"
        else:
            return "general"

    def generate_health_summary(self) -> Dict[str, Any]:
        """Generate overall system health summary"""
        try:
            # System resource health
            cpu_percent = psutil.cpu_percent(interval=1)
            memory = psutil.virtual_memory()
            disk = psutil.disk_usage(str(self.root_path))

            health = {
                "system_resources": {
                    "cpu_usage_percent": cpu_percent,
                    "memory_usage_percent": memory.percent,
                    "disk_usage_percent": (disk.used / disk.total) * 100,
                    "available_memory_gb": memory.available / (1024**3),
                    "free_disk_gb": disk.free / (1024**3)
                },
                "service_status": {
                    "total_services": len(self.manifest.get("services", [])),
                    "running_services": len([s for s in self.manifest.get("services", []) if s.get("status") == "running"]),
                    "monitoring_endpoints": len(self.manifest.get("monitoring_endpoints", []))
                },
                "code_quality": {
                    "total_python_files": self.manifest.get("code_analysis", {}).get("code_files", 0),
                    "total_loc": self.manifest.get("code_analysis", {}).get("total_python_loc", 0)
                }
            }

            # Health scoring
            health_score = 100
            if cpu_percent > 80:
                health_score -= 10
            if memory.percent > 85:
                health_score -= 15
            if (disk.used / disk.total) * 100 > 90:
                health_score -= 20

            health["overall_health_score"] = max(0, health_score)
            health["health_status"] = "healthy" if health_score >= 80 else "warning" if health_score >= 60 else "critical"

            return health

        except Exception as e:
            return {"error": f"Health summary failed: {e}"}

    def generate_manifest(self) -> Dict[str, Any]:
        """Generate complete system manifest"""
        safe_print("[SEARCH] Discovering system components...")

        # Discovery phases
        self.manifest["repositories"] = self.discover_repositories()
        safe_print("  [OK] Repositories discovered")

        self.manifest["services"] = self.discover_services()
        safe_print("  [OK] Services discovered")

        self.manifest["containers"] = self.discover_containers()
        safe_print("  [OK] Containers discovered")

        self.manifest["mcp_endpoints"] = self.discover_mcp_endpoints()
        safe_print("  [OK] MCP endpoints discovered")

        self.manifest["litellm_config"] = self.discover_litellm_config()
        safe_print("  [OK] LiteLLM config discovered")

        self.manifest["knowledge_bases"] = self.discover_knowledge_bases()
        safe_print("  [OK] Knowledge bases discovered")

        self.manifest["monitoring_endpoints"] = self.discover_monitoring_endpoints()
        safe_print("  [OK] Monitoring endpoints discovered")

        self.manifest["code_analysis"] = self.analyze_code_structure()
        safe_print("  [OK] Code structure analyzed")

        self.manifest["health_summary"] = self.generate_health_summary()
        safe_print("  [OK] Health summary generated")

        return self.manifest

    def save_manifest(self, filename: str = "discovery/manifest.json") -> str:
        """Save manifest to file"""
        output_path = self.root_path / filename
        output_path.parent.mkdir(parents=True, exist_ok=True)

        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(self.manifest, f, indent=2, default=str)

        safe_print(f"[OK] Manifest saved to {output_path}")
        return str(output_path)

def main():
    """Main discovery function"""
    discovery = SystemDiscovery()
    manifest = discovery.generate_manifest()
    manifest_path = discovery.save_manifest()

    # Print summary
    safe_print("\n[SUMMARY] DISCOVERY SUMMARY:")
    safe_print(f"  [STATS] System: {manifest['discovery_metadata']['system_info'].get('hostname', 'unknown')}")
    safe_print(f"  [STATS] Repositories: {len(manifest['repositories'])}")
    safe_print(f"  [STATS] Services: {len(manifest['services'])}")
    safe_print(f"  [STATS] Containers: {len(manifest['containers'])}")
    safe_print(f"  [STATS] MCP Endpoints: {len(manifest['mcp_endpoints'])}")
    safe_print(f"  [STATS] Monitoring: {len(manifest['monitoring_endpoints'])}")
    safe_print(f"  [STATS] Knowledge Bases: {len(manifest['knowledge_bases'])}")
    safe_print(f"  [STATS] Python Files: {manifest['code_analysis'].get('code_files', 0)}")
    safe_print(f"  [STATS] Lines of Code: {manifest['code_analysis'].get('total_python_loc', 0):,}")
    safe_print(f"  [STATS] Health Score: {manifest['health_summary'].get('overall_health_score', 0)}/100")

    return manifest

if __name__ == "__main__":
    main()