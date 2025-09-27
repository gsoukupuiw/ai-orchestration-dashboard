#!/usr/bin/env python3
"""
Multi-Agent AI Orchestration System - Primary Initialization Script
====================================================================

Purpose:
    This script serves as the principal initialization mechanism for the complete
    multi-agent orchestration infrastructure. It implements a deterministic 
    initialization sequence that validates environmental prerequisites, establishes
    service dependencies, and orchestrates the startup of all system components
    in accordance with architectural specifications.

Architectural Principles:
    - Fail-fast validation: Environmental requirements verified before initialization
    - Idempotent operations: Safe for repeated execution without side effects
    - Graceful degradation: Non-critical service failures permit partial operation
    - Observable initialization: Comprehensive logging of all startup operations

Author: AI Orchestration System
Version: 1.0.0
Last Modified: September 26, 2025
"""

import os
import sys
import json
import time
import logging
import subprocess
import asyncio
import signal
import argparse
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass, field
from datetime import datetime
import psutil
import socket
from subprocess import Popen
from types import FrameType

# Establish project root and configure path resolution
PROJECT_ROOT = Path("C:/AI_Orchestration")
sys.path.insert(0, str(PROJECT_ROOT))

# Configure structured logging with both file and console handlers
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s | %(levelname)-8s | %(name)-20s | %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S',
    handlers=[
        logging.FileHandler(PROJECT_ROOT / "logs" / "initialization.log"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)

@dataclass
class ServiceDefinition:
    """
    Encapsulates service configuration and dependency metadata.
    
    Attributes:
        name: Canonical service identifier
        type: Service categorization (docker|process|api|local)
        command: Execution command or Docker image specification
        port: Network port binding (if applicable)
        health_check: Health validation endpoint or command
        dependencies: Ordered list of prerequisite services
        critical: System operation contingent on service availability
        startup_timeout: Maximum initialization duration (seconds)
        environment: Required environment variables
    """
    name: str
    type: str
    command: List[str]
    port: Optional[int] = None
    health_check: Optional[str] = None
    dependencies: List[str] = field(default_factory=list)
    critical: bool = True
    startup_timeout: int = 60
    environment: Dict[str, str] = field(default_factory=dict)

class SystemInitializer:
    """
    Orchestrates the comprehensive initialization sequence for the multi-agent system.
    
    This class implements a sophisticated initialization pipeline that manages
    service dependencies, validates environmental requirements, and ensures
    proper startup sequencing of all system components.
    """
    
    def __init__(self, config_path: Optional[Path] = None):
        """
        Initialize the system orchestrator with configuration parameters.
        
        Args:
            config_path: Path to system configuration file (optional)
        """
        self.project_root = PROJECT_ROOT
        self.config_path = config_path or self.project_root / "config" / "system_config.yaml"
        self.services: Dict[str, ServiceDefinition] = {}
        self.running_processes: Dict[str, Popen[Any]] = {}
        self.initialization_metrics: Dict[str, Any] = {
            "start_time": datetime.now(),
            "services_started": [],
            "services_failed": [],
            "warnings": [],
            "validation_results": {}
        }
        
        # Load service definitions
        self._load_service_definitions()
        
        logger.info("System Initializer instantiated with %d service definitions", len(self.services))
    
    def _load_service_definitions(self):
        """
        Load service configurations from definition file or use defaults.
        
        This method establishes the service dependency graph and initialization
        parameters for all system components.
        """
        # Define core services with dependency relationships
        self.services = {
            "docker": ServiceDefinition(
                name="docker",
                type="docker",
                command=["docker", "info"],
                health_check="docker info",
                dependencies=[],
                critical=True,
                startup_timeout=30
            ),
            "ollama": ServiceDefinition(
                name="ollama",
                type="api",
                command=["ollama", "serve"],
                port=11434,
                health_check="http://localhost:11434/api/tags",
                dependencies=[],
                critical=False,  # Can fallback to cloud models
                startup_timeout=60
            ),
            "litellm": ServiceDefinition(
                name="litellm",
                type="process",
                command=[sys.executable, "-m", "litellm", 
                        "--config", str(self.project_root / "config" / "litellm_config.yaml"),
                        "--port", "8000"],
                port=8000,
                health_check="http://localhost:8000/health",
                dependencies=[],
                critical=True,
                startup_timeout=45
            ),
            "mcp_server": ServiceDefinition(
                name="mcp_server",
                type="process",
                command=["node", str(self.project_root / "mcp_servers" / "orchestration_server.js")],
                port=3000,
                health_check="http://localhost:3000/health",
                dependencies=["npm_packages"],
                critical=True,
                startup_timeout=30
            ),
            "knowledge_base": ServiceDefinition(
                name="knowledge_base",
                type="process",
                command=[sys.executable, str(self.project_root / "knowledge_base" / "hybrid_knowledge_base.py")],
                port=9092,
                health_check="http://localhost:9092/health",
                dependencies=["vector_db"],
                critical=True,
                startup_timeout=60
            ),
            "integration_hub": ServiceDefinition(
                name="integration_hub",
                type="process",
                command=[sys.executable, str(self.project_root / "integrations" / "unified_integration.py")],
                port=8080,
                health_check="http://localhost:8080/health",
                dependencies=["docker", "litellm", "mcp_server"],
                critical=True,
                startup_timeout=45
            ),
            "sandboxes": ServiceDefinition(
                name="sandboxes",
                type="docker",
                command=["docker-compose", "-f", str(self.project_root / "sandboxes" / "docker-compose.yml"), "up", "-d"],
                health_check="docker ps | grep sandbox",
                dependencies=["docker"],
                critical=False,
                startup_timeout=120
            )
        }
    
    async def validate_environment(self) -> Tuple[bool, List[str]]:
        """
        Perform comprehensive environmental validation.
        
        This method verifies all prerequisite conditions including:
        - Software dependencies (Python, Node.js, Docker)
        - Hardware resources (CPU, Memory, GPU)
        - Network availability (ports, connectivity)
        - File system permissions
        
        Returns:
            Tuple containing validation status and list of issues
        """
        issues = []
        validations = {
            "python_version": False,
            "nodejs_available": False,
            "docker_available": False,
            "gpu_available": False,
            "ports_available": False,
            "disk_space": False,
            "memory_available": False
        }
        
        logger.info("Commencing environmental validation sequence")
        
        # Python version validation (≥3.9 required)
        python_version = sys.version_info
        if python_version.major >= 3 and python_version.minor >= 9:
            validations["python_version"] = True
            logger.info("Python version validated: %d.%d.%d", *python_version[:3])
        else:
            issues.append(f"Python 3.9+ required (found {python_version.major}.{python_version.minor})")
        
        # Node.js availability
        try:
            result = subprocess.run(["node", "--version"], capture_output=True, text=True, timeout=5)
            if result.returncode == 0:
                validations["nodejs_available"] = True
                logger.info("Node.js validated: %s", result.stdout.strip())
            else:
                issues.append("Node.js not available or not in PATH")
        except (subprocess.SubprocessError, FileNotFoundError):
            issues.append("Node.js installation not detected")
        
        # Docker availability and daemon status
        try:
            result = subprocess.run(["docker", "info"], capture_output=True, text=True, timeout=10)
            if result.returncode == 0:
                validations["docker_available"] = True
                logger.info("Docker daemon validated and operational")
            else:
                issues.append("Docker daemon not running or not accessible")
        except (subprocess.SubprocessError, FileNotFoundError):
            issues.append("Docker installation not detected")
        
        # GPU availability (NVIDIA)
        try:
            result = subprocess.run(
                ["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"],
                capture_output=True, text=True, timeout=5
            )
            if result.returncode == 0:
                validations["gpu_available"] = True
                gpu_info = result.stdout.strip()
                logger.info("GPU validated: %s", gpu_info)
            else:
                logger.warning("GPU not available - will use CPU for local models")
        except (subprocess.SubprocessError, FileNotFoundError):
            logger.warning("NVIDIA drivers not installed - GPU acceleration unavailable")
        
        # Port availability validation
        required_ports = [3000, 8000, 8080, 9090, 9091, 9092, 11434]
        occupied_ports = []
        for port in required_ports:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            result = sock.connect_ex(('localhost', port))
            sock.close()
            if result == 0:
                occupied_ports.append(port)
        
        if not occupied_ports:
            validations["ports_available"] = True
            logger.info("All required ports available")
        else:
            issues.append(f"Ports already in use: {occupied_ports}")
        
        # Disk space validation (minimum 10GB required)
        disk_usage = psutil.disk_usage(str(self.project_root))
        available_gb = disk_usage.free / (1024**3)
        if available_gb >= 10:
            validations["disk_space"] = True
            logger.info("Disk space validated: %.1f GB available", available_gb)
        else:
            issues.append(f"Insufficient disk space: {available_gb:.1f} GB (10 GB required)")
        
        # Memory validation (minimum 8GB available)
        memory = psutil.virtual_memory()
        available_memory_gb = memory.available / (1024**3)
        if available_memory_gb >= 8:
            validations["memory_available"] = True
            logger.info("Memory validated: %.1f GB available", available_memory_gb)
        else:
            issues.append(f"Insufficient memory: {available_memory_gb:.1f} GB (8 GB required)")
        
        # Store validation results
        self.initialization_metrics["validation_results"] = validations
        
        # Determine overall validation status
        critical_validations = ["python_version", "docker_available", "ports_available", "disk_space", "memory_available"]
        all_critical_passed = all(validations[v] for v in critical_validations)
        
        if issues:
            logger.warning("Environmental validation completed with %d issues", len(issues))
            for issue in issues:
                logger.warning("  - %s", issue)
        else:
            logger.info("Environmental validation completed successfully")
        
        return (all_critical_passed, issues)
    
    async def initialize_service(self, service_name: str) -> bool:
        """
        Initialize a specific service with dependency resolution.
        
        This method implements a recursive initialization strategy that ensures
        all service dependencies are satisfied before attempting to start the
        target service.
        
        Args:
            service_name: Identifier of the service to initialize
            
        Returns:
            Boolean indicating successful initialization
        """
        if service_name not in self.services:
            logger.error("Service '%s' not defined in service registry", service_name)
            return False
        
        service = self.services[service_name]
        
        # Check if already running
        if service_name in self.running_processes:
            logger.info("Service '%s' already initialized", service_name)
            return True
        
        # Initialize dependencies first
        for dependency in service.dependencies:
            logger.info("Initializing dependency '%s' for service '%s'", dependency, service_name)
            if not await self.initialize_service(dependency):
                logger.error("Failed to initialize dependency '%s' for service '%s'", dependency, service_name)
                if service.critical:
                    return False
        
        logger.info("Starting service '%s' (type: %s)", service_name, service.type)
        
        try:
            if service.type == "process":
                # Start as subprocess
                env = os.environ.copy()
                env.update(service.environment)
                
                process = subprocess.Popen(
                    service.command,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    env=env,
                    cwd=str(self.project_root)
                )
                
                self.running_processes[service_name] = process
                
                # Wait for service to become healthy
                if await self._wait_for_health(service, timeout=service.startup_timeout):
                    self.initialization_metrics["services_started"].append(service_name)
                    logger.info("Service '%s' initialized successfully", service_name)
                    return True
                else:
                    logger.error("Service '%s' failed health check", service_name)
                    if service.critical:
                        return False
                        
            elif service.type == "docker":
                # Execute Docker command
                result = subprocess.run(service.command, capture_output=True, text=True)
                if result.returncode == 0:
                    self.initialization_metrics["services_started"].append(service_name)
                    logger.info("Docker service '%s' initialized successfully", service_name)
                    return True
                else:
                    logger.error("Docker service '%s' failed: %s", service_name, result.stderr)
                    if service.critical:
                        return False
                        
            elif service.type == "api":
                # Check if API is already available
                if await self._check_health(service):
                    self.initialization_metrics["services_started"].append(service_name)
                    logger.info("API service '%s' already available", service_name)
                    return True
                else:
                    logger.warning("API service '%s' not available", service_name)
                    if service.critical:
                        return False
                        
        except Exception as e:
            logger.error("Exception during service '%s' initialization: %s", service_name, e)
            self.initialization_metrics["services_failed"].append(service_name)
            if service.critical:
                return False
        
        return True
    
    async def _wait_for_health(self, service: ServiceDefinition, timeout: int) -> bool:
        """
        Wait for service to pass health check.
        
        Implements exponential backoff retry logic while waiting for service
        to become healthy.
        
        Args:
            service: Service definition with health check parameters
            timeout: Maximum wait duration in seconds
            
        Returns:
            Boolean indicating health check success
        """
        start_time = time.time()
        retry_interval = 1
        
        while time.time() - start_time < timeout:
            if await self._check_health(service):
                return True
            
            await asyncio.sleep(retry_interval)
            retry_interval = min(retry_interval * 1.5, 10)  # Exponential backoff with cap
        
        return False
    
    async def _check_health(self, service: ServiceDefinition) -> bool:
        """
        Execute health check for a service.
        
        Args:
            service: Service definition with health check parameters
            
        Returns:
            Boolean indicating service health status
        """
        if not service.health_check:
            return True  # No health check defined, assume healthy
        
        try:
            if service.health_check.startswith("http"):
                # HTTP health check
                import httpx
                async with httpx.AsyncClient(timeout=5.0) as client:
                    response = await client.get(service.health_check)
                    return response.status_code == 200
            else:
                # Command-based health check
                result = subprocess.run(
                    service.health_check.split(),
                    capture_output=True,
                    timeout=5
                )
                return result.returncode == 0
        except Exception:
            return False
    
    async def initialize_system(self) -> bool:
        """
        Execute complete system initialization sequence.
        
        This method orchestrates the entire initialization pipeline including:
        1. Environmental validation
        2. Service dependency resolution
        3. Ordered service initialization
        4. System verification
        
        Returns:
            Boolean indicating successful system initialization
        """
        logger.info("=" * 80)
        logger.info("MULTI-AGENT AI ORCHESTRATION SYSTEM INITIALIZATION")
        logger.info("=" * 80)
        logger.info("Initialization commenced at: %s", self.initialization_metrics["start_time"])
        
        # Phase 1: Environmental Validation
        logger.info("\n[Phase 1/4] Environmental Validation")
        validation_passed, issues = await self.validate_environment()
        
        if not validation_passed:
            logger.error("Environmental validation failed. Cannot proceed with initialization.")
            logger.error("Please resolve the following issues:")
            for issue in issues:
                logger.error("  - %s", issue)
            return False
        
        # Phase 2: Core Service Initialization
        logger.info("\n[Phase 2/4] Core Service Initialization")
        core_services = ["docker", "ollama", "litellm", "mcp_server"]
        
        for service in core_services:
            if not await self.initialize_service(service):
                if self.services[service].critical:
                    logger.error("Critical service '%s' initialization failed", service)
                    return False
        
        # Phase 3: Application Layer Initialization
        logger.info("\n[Phase 3/4] Application Layer Initialization")
        app_services = ["knowledge_base", "integration_hub", "sandboxes"]
        
        for service in app_services:
            if not await self.initialize_service(service):
                if self.services[service].critical:
                    logger.error("Critical service '%s' initialization failed", service)
                    return False
        
        # Phase 4: System Verification
        logger.info("\n[Phase 4/4] System Verification")
        verification_passed = await self._verify_system_state()
        
        # Generate initialization report
        self._generate_initialization_report()
        
        if verification_passed:
            logger.info("=" * 80)
            logger.info("SYSTEM INITIALIZATION COMPLETED SUCCESSFULLY")
            logger.info("=" * 80)
            logger.info("System ready for operation")
            return True
        else:
            logger.error("System verification failed")
            return False
    
    async def _verify_system_state(self) -> bool:
        """
        Perform comprehensive system state verification.
        
        This method validates that all critical services are operational
        and that the system meets the specified success criteria.
        
        Returns:
            Boolean indicating verification success
        """
        logger.info("Executing system state verification")
        
        # Check critical services
        critical_services = [s for s in self.services.values() if s.critical]
        all_critical_running = all(
            s.name in self.initialization_metrics["services_started"]
            for s in critical_services
        )
        
        if not all_critical_running:
            logger.error("Not all critical services are running")
            return False
        
        # Verify API endpoints
        api_endpoints = [
            ("Integration Hub", "http://localhost:8080/health"),
            ("LiteLLM Proxy", "http://localhost:8000/health"),
            ("MCP Server", "http://localhost:3000/health")
        ]
        
        for name, endpoint in api_endpoints:
            try:
                import httpx
                async with httpx.AsyncClient(timeout=5.0) as client:
                    response = await client.get(endpoint)
                    if response.status_code == 200:
                        logger.info("API endpoint verified: %s", name)
                    else:
                        logger.error("API endpoint unhealthy: %s (status: %d)", name, response.status_code)
                        return False
            except Exception as e:
                logger.error("API endpoint unreachable: %s - %s", name, e)
                return False
        
        logger.info("System state verification completed successfully")
        return True
    
    def _generate_initialization_report(self):
        """
        Generate comprehensive initialization report.
        
        This method produces a detailed report documenting the initialization
        process, service status, and any issues encountered.
        """
        report_path = self.project_root / "logs" / "initialization_report.json"
        
        # Calculate initialization duration
        duration = (datetime.now() - self.initialization_metrics["start_time"]).total_seconds()
        
        report = {
            "timestamp": datetime.now().isoformat(),
            "duration_seconds": duration,
            "services_started": self.initialization_metrics["services_started"],
            "services_failed": self.initialization_metrics["services_failed"],
            "warnings": self.initialization_metrics["warnings"],
            "validation_results": self.initialization_metrics["validation_results"],
            "success_rate": len(self.initialization_metrics["services_started"]) / len(self.services) * 100
        }
        
        with open(report_path, "w") as f:
            json.dump(report, f, indent=2)
        
        logger.info("Initialization report generated: %s", report_path)
    
    async def shutdown_system(self):
        """
        Execute graceful system shutdown.
        
        This method performs an ordered shutdown of all services, ensuring
        proper resource cleanup and state persistence.
        """
        logger.info("Initiating graceful system shutdown")
        
        # Shutdown in reverse dependency order
    shutdown_order: List[str] = list(reversed(self.initialization_metrics["services_started"]))

        for service_name in shutdown_order:
            process: Optional[Popen[Any]] = self.running_processes.get(service_name)
            if not process:
                continue

            logger.info("Stopping service: %s", service_name)

            if process.poll() is None:
                process.terminate()

                try:
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    logger.warning(
                        "Service '%s' did not terminate gracefully; forcing termination", service_name
                    )
                    process.kill()
            else:
                logger.info("Service '%s' already stopped", service_name)

            # Ensure pipes are released to prevent handle leaks on Windows
            if process.stdout:
                process.stdout.close()
            if process.stderr:
                process.stderr.close()

            self.running_processes.pop(service_name, None)

        self.running_processes.clear()
        logger.info("System shutdown completed")

async def main() -> int:
    """
    Main execution entry point for system initialization.
    """
    parser = argparse.ArgumentParser(
        description="Multi-Agent AI Orchestration System Initializer"
    )
    parser.add_argument(
        "--config",
        type=Path,
        help="Path to system configuration file"
    )
    parser.add_argument(
        "--skip-validation",
        action="store_true",
        help="Skip environmental validation (not recommended)"
    )
    
    args = parser.parse_args()
    
    # Create logs directory if not exists
    (PROJECT_ROOT / "logs").mkdir(exist_ok=True)
    
    shutdown_event = asyncio.Event()

    # Initialize system
    initializer = SystemInitializer(config_path=args.config)
    
    # Setup signal handlers for graceful shutdown
    def signal_handler(signum: int, frame: Optional[FrameType]):
        logger.info("Shutdown signal received (signal: %s)", signum)
        if not shutdown_event.is_set():
            shutdown_event.set()
    
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    exit_code = 0
    try:
        # Execute initialization
        success = await initializer.initialize_system()
        
        if success:
            logger.info("System initialization successful - entering operational state")
            # Keep the system running while listening for shutdown events
            try:
                while not shutdown_event.is_set():
                    try:
                        await asyncio.wait_for(shutdown_event.wait(), timeout=60)
                    except asyncio.TimeoutError:
                        # Placeholder for periodic health checks or telemetry
                        continue
            except asyncio.CancelledError:
                logger.info("Operational loop cancelled, beginning shutdown")
        else:
            logger.error("System initialization failed")
            exit_code = 1

    except KeyboardInterrupt:
        logger.info("Keyboard interrupt received, initiating shutdown")
        shutdown_event.set()
    except Exception as e:
        logger.error("Fatal error during system initialization: %s", e)
        exit_code = 1
    finally:
        await initializer.shutdown_system()

    return exit_code

if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
