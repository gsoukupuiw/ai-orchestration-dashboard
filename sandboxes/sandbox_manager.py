"""
Module: sandbox_manager
Purpose: Manage secure Docker-based code execution environments with strict isolation
Responsibilities: Container lifecycle management, resource allocation, security policy enforcement
Key Dependencies: docker>=7.0.0, python-on-whales>=0.70.0
Interfaces: SandboxManager class with create_sandbox(), execute_code(), destroy_sandbox() methods
Invariants: Containers must have network isolation, resource limits must be enforced
Assumptions: Docker daemon running with sufficient privileges
Known Limitations: Maximum 50 concurrent sandboxes, 30-second execution timeout
"""

import asyncio
import json
import logging
import os
import tempfile
import time
import uuid
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple, Union
from dataclasses import dataclass, asdict
from enum import Enum
import shutil
import tarfile
import io
import hashlib

# Docker and containerization dependencies
try:
    import docker
    from docker.errors import DockerException, APIError, ContainerError
    from docker.models.containers import Container
    from docker.models.images import Image
except ImportError as e:
    logging.error(f"Docker dependencies not available: {e}")
    raise ImportError("Install docker>=7.0.0")

# Security and monitoring
import psutil
import threading
from concurrent.futures import ThreadPoolExecutor
import signal


class ExecutionLanguage(Enum):
    """Supported execution languages"""
    PYTHON = "python"
    JAVASCRIPT = "javascript"
    BASH = "bash"
    GO = "go"
    RUST = "rust"
    JAVA = "java"
    CPP = "cpp"
    CSHARP = "csharp"


class SandboxStatus(Enum):
    """Sandbox execution status"""
    CREATED = "created"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    TIMEOUT = "timeout"
    KILLED = "killed"


@dataclass
class ExecutionResult:
    """Code execution result"""
    sandbox_id: str
    status: SandboxStatus
    exit_code: int
    stdout: str
    stderr: str
    execution_time: float
    memory_usage: int
    cpu_usage: float
    files_created: List[str]
    network_attempts: List[str]
    security_violations: List[str]
    metadata: Dict[str, Any]


@dataclass
class SandboxConfig:
    """Sandbox configuration"""
    language: ExecutionLanguage
    memory_limit: str = "512m"
    cpu_quota: int = 50000  # 0.5 CPU
    cpu_period: int = 100000
    timeout: int = 30
    network_disabled: bool = True
    readonly_root: bool = False
    no_new_privileges: bool = True
    max_pids: int = 100
    max_files: int = 1000
    allowed_syscalls: Optional[List[str]] = None
    environment_variables: Optional[Dict[str, str]] = None


class SecurityMonitor:
    """Monitors sandbox for security violations"""

    def __init__(self):
        self.violations: List[str] = []
        self.network_attempts: List[str] = []
        self.file_operations: List[str] = []
        self.syscalls: List[str] = []

    def check_network_isolation(self, container: Container) -> bool:
        """Verify network isolation is enforced"""
        try:
            # Check network settings
            network_settings = container.attrs['NetworkSettings']
            if network_settings.get('Networks'):
                self.violations.append("Network access detected")
                return False
            return True
        except Exception as e:
            logging.error(f"Network check failed: {e}")
            return False

    def monitor_file_operations(self, container: Container) -> List[str]:
        """Monitor file system operations"""
        files_created = []
        try:
            # Execute command to list files created during execution
            exec_result = container.exec_run(
                "find /tmp -type f -newer /proc/1/stat 2>/dev/null || true",
                stdout=True,
                stderr=True
            )
            if exec_result.exit_code == 0:
                files_created = exec_result.output.decode().strip().split('\n')
                files_created = [f for f in files_created if f.strip()]

                # Check for suspicious file operations
                for file_path in files_created:
                    if any(suspicious in file_path for suspicious in ['/etc/', '/var/', '/usr/']):
                        self.violations.append(f"Suspicious file operation: {file_path}")

        except Exception as e:
            logging.error(f"File monitoring failed: {e}")

        return files_created

    def check_resource_limits(self, container: Container, config: SandboxConfig) -> Dict[str, Any]:
        """Check if resource limits are respected"""
        stats = {}
        try:
            # Get container stats
            container_stats = container.stats(stream=False)

            # Memory usage
            memory_stats = container_stats.get('memory_stats', {})
            memory_usage = memory_stats.get('usage', 0)
            memory_limit = memory_stats.get('limit', 0)

            # CPU usage
            cpu_stats = container_stats.get('cpu_stats', {})
            cpu_usage = self._calculate_cpu_percentage(cpu_stats, container_stats.get('precpu_stats', {}))

            stats = {
                'memory_usage_bytes': memory_usage,
                'memory_limit_bytes': memory_limit,
                'cpu_usage_percent': cpu_usage,
                'memory_usage_mb': memory_usage / (1024 * 1024),
            }

            # Check for limit violations
            if memory_limit > 0:
                memory_limit_mb = int(config.memory_limit.rstrip('mM'))
                if stats['memory_usage_mb'] > memory_limit_mb * 1.1:  # 10% tolerance
                    self.violations.append(f"Memory limit exceeded: {stats['memory_usage_mb']:.1f}MB > {memory_limit_mb}MB")

        except Exception as e:
            logging.error(f"Resource monitoring failed: {e}")

        return stats

    def _calculate_cpu_percentage(self, cpu_stats: Dict, precpu_stats: Dict) -> float:
        """Calculate CPU usage percentage"""
        try:
            cpu_delta = cpu_stats.get('cpu_usage', {}).get('total_usage', 0) - \
                       precpu_stats.get('cpu_usage', {}).get('total_usage', 0)
            system_delta = cpu_stats.get('system_cpu_usage', 0) - \
                          precpu_stats.get('system_cpu_usage', 0)

            if system_delta > 0 and cpu_delta > 0:
                num_cpus = len(cpu_stats.get('cpu_usage', {}).get('percpu_usage', [1]))
                return (cpu_delta / system_delta) * num_cpus * 100.0

        except (KeyError, ZeroDivisionError, TypeError):
            pass

        return 0.0


class LanguageRuntime:
    """Manages language-specific runtime configurations"""

    RUNTIME_CONFIGS = {
        ExecutionLanguage.PYTHON: {
            'image': 'python:3.11-alpine',
            'command': ['python', '-c'],
            'file_extension': '.py',
            'packages': ['python3', 'py3-pip'],
            'security_packages': ['python3-dev']
        },
        ExecutionLanguage.JAVASCRIPT: {
            'image': 'node:18-alpine',
            'command': ['node', '-e'],
            'file_extension': '.js',
            'packages': ['nodejs', 'npm'],
            'security_packages': []
        },
        ExecutionLanguage.BASH: {
            'image': 'alpine:latest',
            'command': ['sh', '-c'],
            'file_extension': '.sh',
            'packages': ['bash'],
            'security_packages': []
        },
        ExecutionLanguage.GO: {
            'image': 'golang:1.21-alpine',
            'command': ['go', 'run'],
            'file_extension': '.go',
            'packages': ['go'],
            'security_packages': []
        },
        ExecutionLanguage.RUST: {
            'image': 'rust:1.75-alpine',
            'command': ['rustc', '--edition=2021', '-o', '/tmp/program', '/tmp/main.rs', '&&', '/tmp/program'],
            'file_extension': '.rs',
            'packages': ['rust', 'cargo'],
            'security_packages': []
        },
        ExecutionLanguage.JAVA: {
            'image': 'openjdk:17-alpine',
            'command': ['sh', '-c', 'cd /tmp && javac Main.java && java Main'],
            'file_extension': '.java',
            'packages': ['openjdk17'],
            'security_packages': []
        }
    }

    @classmethod
    def get_runtime_config(cls, language: ExecutionLanguage) -> Dict[str, Any]:
        """Get runtime configuration for language"""
        return cls.RUNTIME_CONFIGS.get(language, {})

    @classmethod
    def prepare_code(cls, code: str, language: ExecutionLanguage) -> Tuple[str, str]:
        """Prepare code for execution"""
        config = cls.get_runtime_config(language)

        if language == ExecutionLanguage.JAVA:
            # Java requires specific class structure
            if 'public class' not in code:
                code = f"""
public class Main {{
    public static void main(String[] args) {{
        {code}
    }}
}}
"""
        elif language == ExecutionLanguage.RUST:
            # Rust requires main function
            if 'fn main()' not in code:
                code = f"""
fn main() {{
    {code}
}}
"""

        return code, config.get('file_extension', '.txt')


class DockerSandbox:
    """Individual Docker sandbox instance"""

    def __init__(
        self,
        sandbox_id: str,
        config: SandboxConfig,
        docker_client: docker.DockerClient
    ):
        self.sandbox_id = sandbox_id
        self.config = config
        self.docker_client = docker_client
        self.container: Optional[Container] = None
        self.security_monitor = SecurityMonitor()
        self.created_at = datetime.utcnow()
        self.temp_dir: Optional[str] = None

    async def create_container(self) -> None:
        """Create secure container with hardened configuration"""
        try:
            # Get runtime configuration
            runtime_config = LanguageRuntime.get_runtime_config(self.config.language)
            image_name = runtime_config.get('image', 'alpine:latest')

            # Ensure image is available
            await self._ensure_image(image_name)

            # Create temporary directory for file exchange
            self.temp_dir = tempfile.mkdtemp(prefix=f"sandbox_{self.sandbox_id}_")

            # Security configuration (Windows Docker compatible)
            security_opt = [
                'no-new-privileges:true'
                # Note: apparmor and seccomp may not be available on Windows Docker Desktop
            ]

            # Add Linux security features only if available
            try:
                # Syscall restrictions (Linux only)
                if self.config.allowed_syscalls:
                    seccomp_profile = self._create_seccomp_profile(self.config.allowed_syscalls)
                    seccomp_file = os.path.join(self.temp_dir, 'seccomp.json')
                    with open(seccomp_file, 'w') as f:
                        json.dump(seccomp_profile, f)
                    security_opt.append(f'seccomp:{seccomp_file}')
                # For now, skip default seccomp on Windows to avoid compatibility issues
                # else:
                #     security_opt.append('seccomp:default')
            except Exception as e:
                logging.warning(f"Security features unavailable (Windows/Docker Desktop): {e}")

            # Environment variables with security defaults
            environment = {
                'HOME': '/tmp',
                'USER': 'nobody',
                'PATH': '/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin'
            }
            if self.config.environment_variables:
                # Filter dangerous environment variables
                safe_env = {k: v for k, v in self.config.environment_variables.items()
                           if not k.startswith(('LD_', 'DYLD_', 'PATH'))}
                environment.update(safe_env)

            # Create container with maximum security
            self.container = self.docker_client.containers.create(
                image=image_name,
                command=['sleep', '3600'],  # Keep alive for execution
                detach=True,
                name=f"sandbox_{self.sandbox_id}",

                # Resource limits
                mem_limit=self.config.memory_limit,
                cpu_quota=self.config.cpu_quota,
                cpu_period=self.config.cpu_period,
                pids_limit=self.config.max_pids,

                # Security settings
                security_opt=security_opt,
                cap_drop=['ALL'],  # Drop all capabilities
                cap_add=[],  # Add no capabilities back
                read_only=self.config.readonly_root,
                user='nobody:nogroup',

                # Network isolation
                network_mode='none' if self.config.network_disabled else 'bridge',
                network_disabled=self.config.network_disabled,

                # Filesystem
                tmpfs={
                    '/tmp': 'size=100M,mode=1777,exec,suid',
                    '/var/tmp': 'size=50M,mode=1777,noexec,nosuid',
                    '/run': 'size=10M,mode=0755'
                },
                volumes={
                    self.temp_dir: {'bind': '/workspace', 'mode': 'rw'}
                },

                # Process limits
                ulimits=[
                    docker.types.Ulimit(name='nproc', soft=self.config.max_pids, hard=self.config.max_pids),
                    docker.types.Ulimit(name='nofile', soft=self.config.max_files, hard=self.config.max_files),
                    docker.types.Ulimit(name='fsize', soft=100*1024*1024, hard=100*1024*1024),  # 100MB file size
                    docker.types.Ulimit(name='cpu', soft=30, hard=30),  # 30 seconds CPU time
                ],

                # Environment
                environment=environment,

                # Additional security
                privileged=False,
                devices=[],  # No device access
                device_requests=[],  # No GPU/special device access
            )

            logging.info(f"Created secure container for sandbox {self.sandbox_id}")

        except Exception as e:
            logging.error(f"Failed to create container for sandbox {self.sandbox_id}: {e}")
            raise

    async def start_container(self) -> None:
        """Start container with monitoring"""
        if not self.container:
            raise RuntimeError("Container not created")

        try:
            self.container.start()

            # Wait for container to be ready
            await asyncio.sleep(0.5)

            # Verify container is running
            self.container.reload()
            if self.container.status != 'running':
                raise RuntimeError(f"Container failed to start: {self.container.status}")

            logging.info(f"Started container for sandbox {self.sandbox_id}")

        except Exception as e:
            logging.error(f"Failed to start container for sandbox {self.sandbox_id}: {e}")
            raise

    async def execute_code(self, code: str) -> ExecutionResult:
        """Execute code in the sandbox with comprehensive monitoring"""
        if not self.container:
            raise RuntimeError("Container not created")

        start_time = time.time()
        execution_result = ExecutionResult(
            sandbox_id=self.sandbox_id,
            status=SandboxStatus.RUNNING,
            exit_code=-1,
            stdout="",
            stderr="",
            execution_time=0.0,
            memory_usage=0,
            cpu_usage=0.0,
            files_created=[],
            network_attempts=[],
            security_violations=[],
            metadata={}
        )

        try:
            # Prepare code for execution
            prepared_code, file_extension = LanguageRuntime.prepare_code(code, self.config.language)

            # Write code to container filesystem
            code_file = f"/tmp/code{file_extension}"
            self._write_code_to_container(prepared_code, code_file)

            # Get execution command
            runtime_config = LanguageRuntime.get_runtime_config(self.config.language)
            command = self._build_execution_command(runtime_config, code_file, prepared_code)

            # Execute with timeout
            execution_task = asyncio.create_task(
                self._execute_with_monitoring(command)
            )

            try:
                stdout, stderr, exit_code = await asyncio.wait_for(
                    execution_task,
                    timeout=self.config.timeout
                )

                execution_result.stdout = stdout
                execution_result.stderr = stderr
                execution_result.exit_code = exit_code
                execution_result.status = SandboxStatus.COMPLETED if exit_code == 0 else SandboxStatus.FAILED

            except asyncio.TimeoutError:
                execution_result.status = SandboxStatus.TIMEOUT
                execution_result.stderr = f"Execution timeout after {self.config.timeout} seconds"

                # Kill the container
                try:
                    self.container.kill()
                except:
                    pass

        except Exception as e:
            execution_result.status = SandboxStatus.FAILED
            execution_result.stderr = str(e)
            logging.error(f"Code execution failed for sandbox {self.sandbox_id}: {e}")

        finally:
            # Collect monitoring data
            execution_result.execution_time = time.time() - start_time

            try:
                # Get resource usage
                resource_stats = self.security_monitor.check_resource_limits(self.container, self.config)
                execution_result.memory_usage = int(resource_stats.get('memory_usage_bytes', 0))
                execution_result.cpu_usage = resource_stats.get('cpu_usage_percent', 0.0)

                # Get files created
                execution_result.files_created = self.security_monitor.monitor_file_operations(self.container)

                # Get security violations
                execution_result.security_violations = self.security_monitor.violations.copy()
                execution_result.network_attempts = self.security_monitor.network_attempts.copy()

                # Additional metadata
                execution_result.metadata = {
                    'language': self.config.language.value,
                    'container_id': self.container.id,
                    'created_at': self.created_at.isoformat(),
                    'resource_stats': resource_stats
                }

            except Exception as e:
                logging.error(f"Failed to collect monitoring data: {e}")

        return execution_result

    async def _execute_with_monitoring(self, command: List[str]) -> Tuple[str, str, int]:
        """Execute command with monitoring"""
        exec_result = self.container.exec_run(
            cmd=command,
            stdout=True,
            stderr=True,
            stdin=False,
            tty=False,
            privileged=False,
            user='nobody:nogroup',
            workdir='/tmp',
            environment={'HOME': '/tmp', 'USER': 'nobody'}
        )

        stdout = exec_result.output.decode('utf-8', errors='replace') if exec_result.output else ""
        stderr = ""
        exit_code = exec_result.exit_code

        # For commands that separate stdout/stderr
        if hasattr(exec_result, 'output') and isinstance(exec_result.output, tuple):
            stdout, stderr = exec_result.output
            stdout = stdout.decode('utf-8', errors='replace') if stdout else ""
            stderr = stderr.decode('utf-8', errors='replace') if stderr else ""

        return stdout, stderr, exit_code

    def _write_code_to_container(self, code: str, file_path: str) -> None:
        """Write code to container filesystem"""
        # Create tar archive with code
        tar_buffer = io.BytesIO()
        with tarfile.open(fileobj=tar_buffer, mode='w') as tar:
            code_info = tarfile.TarInfo(name=os.path.basename(file_path))
            code_info.size = len(code.encode('utf-8'))
            code_info.mode = 0o644
            tar.addfile(code_info, io.BytesIO(code.encode('utf-8')))

        tar_buffer.seek(0)

        # Extract to container
        self.container.put_archive('/tmp', tar_buffer)

    def _build_execution_command(
        self,
        runtime_config: Dict[str, Any],
        code_file: str,
        code: str
    ) -> List[str]:
        """Build execution command for the language"""
        base_command = runtime_config.get('command', ['cat'])

        if self.config.language == ExecutionLanguage.PYTHON:
            return ['python', '-c', code]
        elif self.config.language == ExecutionLanguage.JAVASCRIPT:
            return ['node', '-e', code]
        elif self.config.language == ExecutionLanguage.BASH:
            return ['sh', '-c', code]
        elif self.config.language == ExecutionLanguage.GO:
            return ['sh', '-c', f'cd /tmp && echo "{code}" > main.go && go run main.go']
        elif self.config.language == ExecutionLanguage.RUST:
            return ['sh', '-c', f'cd /tmp && echo "{code}" > main.rs && rustc main.rs -o program && ./program']
        elif self.config.language == ExecutionLanguage.JAVA:
            return ['sh', '-c', f'cd /tmp && echo "{code}" > Main.java && javac Main.java && java Main']
        else:
            return ['sh', '-c', code]

    def _create_seccomp_profile(self, allowed_syscalls: List[str]) -> Dict[str, Any]:
        """Create seccomp profile for syscall filtering"""
        return {
            "defaultAction": "SCMP_ACT_ERRNO",
            "architectures": ["SCMP_ARCH_X86_64"],
            "syscalls": [
                {
                    "names": allowed_syscalls,
                    "action": "SCMP_ACT_ALLOW"
                }
            ]
        }

    async def _ensure_image(self, image_name: str) -> None:
        """Ensure Docker image is available"""
        try:
            self.docker_client.images.get(image_name)
        except docker.errors.ImageNotFound:
            logging.info(f"Pulling image {image_name}...")
            self.docker_client.images.pull(image_name)

    async def cleanup(self) -> None:
        """Clean up container and resources"""
        try:
            if self.container:
                # Stop container
                try:
                    self.container.stop(timeout=5)
                except:
                    pass

                # Remove container
                try:
                    self.container.remove(force=True)
                except:
                    pass

            # Clean up temporary directory
            if self.temp_dir and os.path.exists(self.temp_dir):
                shutil.rmtree(self.temp_dir, ignore_errors=True)

            logging.info(f"Cleaned up sandbox {self.sandbox_id}")

        except Exception as e:
            logging.error(f"Cleanup failed for sandbox {self.sandbox_id}: {e}")


class SandboxManager:
    """Main sandbox manager for secure code execution"""

    def __init__(
        self,
        max_concurrent_sandboxes: int = 50,
        default_timeout: int = 30,
        max_memory: str = "512m",
        docker_url: Optional[str] = None
    ):
        self.max_concurrent_sandboxes = max_concurrent_sandboxes
        self.default_timeout = default_timeout
        self.max_memory = max_memory

        # Docker client
        self.docker_client = docker.from_env() if not docker_url else docker.DockerClient(base_url=docker_url)

        # Active sandboxes
        self.active_sandboxes: Dict[str, DockerSandbox] = {}
        self.sandbox_lock = asyncio.Lock()

        # Thread pool for blocking operations
        self.executor = ThreadPoolExecutor(max_workers=10)

        # Cleanup task
        self.cleanup_task: Optional[asyncio.Task] = None

    async def start(self) -> None:
        """Start sandbox manager"""
        # Verify Docker is available
        try:
            self.docker_client.ping()
            logging.info("Docker connection established")
        except Exception as e:
            logging.error(f"Docker connection failed: {e}")
            raise

        # Start cleanup task
        self.cleanup_task = asyncio.create_task(self._periodic_cleanup())

        logging.info(f"Sandbox Manager started (max concurrent: {self.max_concurrent_sandboxes})")

    async def stop(self) -> None:
        """Stop sandbox manager and cleanup"""
        # Cancel cleanup task
        if self.cleanup_task:
            self.cleanup_task.cancel()

        # Cleanup all active sandboxes
        async with self.sandbox_lock:
            cleanup_tasks = []
            for sandbox in list(self.active_sandboxes.values()):
                cleanup_tasks.append(sandbox.cleanup())

            if cleanup_tasks:
                await asyncio.gather(*cleanup_tasks, return_exceptions=True)

            self.active_sandboxes.clear()

        # Shutdown executor
        self.executor.shutdown(wait=True)

        logging.info("Sandbox Manager stopped")

    async def execute_sandboxed(
        self,
        code: str,
        language: ExecutionLanguage,
        config: Optional[SandboxConfig] = None
    ) -> ExecutionResult:
        """Execute code in secure sandbox"""

        # Check concurrent limit
        async with self.sandbox_lock:
            if len(self.active_sandboxes) >= self.max_concurrent_sandboxes:
                raise RuntimeError(f"Maximum concurrent sandboxes exceeded: {self.max_concurrent_sandboxes}")

        # Use default config if not provided
        if not config:
            config = SandboxConfig(
                language=language,
                memory_limit=self.max_memory,
                timeout=self.default_timeout
            )

        # Create sandbox
        sandbox_id = str(uuid.uuid4())
        sandbox = DockerSandbox(sandbox_id, config, self.docker_client)

        try:
            # Register sandbox
            async with self.sandbox_lock:
                self.active_sandboxes[sandbox_id] = sandbox

            # Create and start container
            await sandbox.create_container()
            await sandbox.start_container()

            # Execute code
            result = await sandbox.execute_code(code)

            logging.info(f"Sandbox {sandbox_id} execution completed: {result.status.value}")
            return result

        except Exception as e:
            logging.error(f"Sandbox execution failed for {sandbox_id}: {e}")
            result = ExecutionResult(
                sandbox_id=sandbox_id,
                status=SandboxStatus.FAILED,
                exit_code=-1,
                stdout="",
                stderr=str(e),
                execution_time=0.0,
                memory_usage=0,
                cpu_usage=0.0,
                files_created=[],
                network_attempts=[],
                security_violations=[],
                metadata={"error": str(e)}
            )
            return result

        finally:
            # Cleanup sandbox
            try:
                await sandbox.cleanup()
            except Exception as e:
                logging.error(f"Sandbox cleanup failed: {e}")

            # Unregister sandbox
            async with self.sandbox_lock:
                self.active_sandboxes.pop(sandbox_id, None)

    async def get_sandbox_status(self, sandbox_id: str) -> Optional[Dict[str, Any]]:
        """Get status of active sandbox"""
        async with self.sandbox_lock:
            sandbox = self.active_sandboxes.get(sandbox_id)
            if not sandbox:
                return None

            return {
                'sandbox_id': sandbox_id,
                'language': sandbox.config.language.value,
                'created_at': sandbox.created_at.isoformat(),
                'container_id': sandbox.container.id if sandbox.container else None,
                'container_status': sandbox.container.status if sandbox.container else None
            }

    async def list_active_sandboxes(self) -> List[Dict[str, Any]]:
        """List all active sandboxes"""
        async with self.sandbox_lock:
            statuses = []
            for sandbox_id in list(self.active_sandboxes.keys()):
                status = await self.get_sandbox_status(sandbox_id)
                if status:
                    statuses.append(status)
            return statuses

    async def kill_sandbox(self, sandbox_id: str) -> bool:
        """Force kill a sandbox"""
        async with self.sandbox_lock:
            sandbox = self.active_sandboxes.get(sandbox_id)
            if not sandbox:
                return False

            try:
                if sandbox.container:
                    sandbox.container.kill()
                await sandbox.cleanup()
                del self.active_sandboxes[sandbox_id]
                return True
            except Exception as e:
                logging.error(f"Failed to kill sandbox {sandbox_id}: {e}")
                return False

    async def get_manager_stats(self) -> Dict[str, Any]:
        """Get sandbox manager statistics"""
        async with self.sandbox_lock:
            return {
                'active_sandboxes': len(self.active_sandboxes),
                'max_concurrent': self.max_concurrent_sandboxes,
                'default_timeout': self.default_timeout,
                'default_memory': self.max_memory,
                'docker_available': self._check_docker_health()
            }

    def _check_docker_health(self) -> bool:
        """Check Docker daemon health"""
        try:
            self.docker_client.ping()
            return True
        except:
            return False

    async def _periodic_cleanup(self) -> None:
        """Periodic cleanup of stale sandboxes"""
        while True:
            try:
                await asyncio.sleep(60)  # Run every minute

                current_time = datetime.utcnow()
                stale_sandboxes = []

                async with self.sandbox_lock:
                    for sandbox_id, sandbox in list(self.active_sandboxes.items()):
                        # Check if sandbox is older than 5 minutes
                        age = current_time - sandbox.created_at
                        if age > timedelta(minutes=5):
                            stale_sandboxes.append(sandbox_id)

                # Cleanup stale sandboxes
                for sandbox_id in stale_sandboxes:
                    await self.kill_sandbox(sandbox_id)
                    logging.info(f"Cleaned up stale sandbox: {sandbox_id}")

            except asyncio.CancelledError:
                break
            except Exception as e:
                logging.error(f"Cleanup task error: {e}")


# Example usage and testing
async def example_usage():
    """Example usage of Sandbox Manager"""

    # Create sandbox manager
    sandbox_manager = SandboxManager(max_concurrent_sandboxes=10)
    await sandbox_manager.start()

    try:
        # Test Python code execution
        python_code = """
import sys
print("Hello from Python sandbox!")
print(f"Python version: {sys.version}")
print("This is a secure execution environment.")

# Try some operations
numbers = [1, 2, 3, 4, 5]
result = sum(x**2 for x in numbers)
print(f"Sum of squares: {result}")
"""

        result = await sandbox_manager.execute_sandboxed(
            code=python_code,
            language=ExecutionLanguage.PYTHON
        )

        print(f"Python execution result:")
        print(f"Status: {result.status.value}")
        print(f"Exit code: {result.exit_code}")
        print(f"Stdout: {result.stdout}")
        print(f"Stderr: {result.stderr}")
        print(f"Execution time: {result.execution_time:.3f}s")
        print(f"Memory usage: {result.memory_usage / 1024 / 1024:.1f}MB")
        print(f"Security violations: {result.security_violations}")

        # Test JavaScript code execution
        js_code = """
console.log("Hello from JavaScript sandbox!");
console.log("Node.js version:", process.version);

const fibonacci = (n) => {
    if (n <= 1) return n;
    return fibonacci(n-1) + fibonacci(n-2);
};

console.log("Fibonacci(10):", fibonacci(10));
"""

        result = await sandbox_manager.execute_sandboxed(
            code=js_code,
            language=ExecutionLanguage.JAVASCRIPT
        )

        print(f"\nJavaScript execution result:")
        print(f"Status: {result.status.value}")
        print(f"Stdout: {result.stdout}")

        # Test malicious code (should be contained)
        malicious_code = """
import os
import subprocess

# Try to access host system (should fail)
try:
    os.system("ls /etc/passwd")
    print("ERROR: Should not have access to host system!")
except Exception as e:
    print(f"Good: Host access blocked - {e}")

# Try network access (should fail)
try:
    subprocess.run(["ping", "-c", "1", "google.com"], check=True)
    print("ERROR: Should not have network access!")
except Exception as e:
    print(f"Good: Network access blocked - {e}")

print("Security test completed")
"""

        result = await sandbox_manager.execute_sandboxed(
            code=malicious_code,
            language=ExecutionLanguage.PYTHON
        )

        print(f"\nSecurity test result:")
        print(f"Status: {result.status.value}")
        print(f"Stdout: {result.stdout}")
        print(f"Security violations: {result.security_violations}")

        # Get manager statistics
        stats = await sandbox_manager.get_manager_stats()
        print(f"\nSandbox manager stats: {stats}")

    finally:
        await sandbox_manager.stop()


if __name__ == "__main__":
    # Configure logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )

    # Run example
    asyncio.run(example_usage())