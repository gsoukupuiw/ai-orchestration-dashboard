#!/usr/bin/env python3
"""
Final Validation Suite
Comprehensive production readiness testing and certification
"""

import asyncio
import logging
import json
import time
import statistics
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, asdict
from datetime import datetime
from pathlib import Path
import concurrent.futures

# Import all components for validation
from enhanced_testing_framework import EnhancedTestFramework
from production_hardening_suite import ProductionHardeningSuite
from knowledge_base.hybrid_knowledge_base import VectorStore, GraphStore
from sandboxes.sandbox_manager import SandboxManager, ExecutionLanguage
from config.secrets_manager import SecretsManager
import simple_ai_proxy

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@dataclass
class ValidationResult:
    test_name: str
    status: str  # "PASS", "FAIL", "WARNING"
    score: float  # 0.0 to 100.0
    execution_time: float
    details: Dict[str, Any]
    issues: List[str]
    recommendations: List[str]

@dataclass
class CertificationReport:
    timestamp: datetime
    overall_score: float
    certification_level: str  # "PRODUCTION_READY", "NEEDS_WORK", "NOT_READY"
    test_results: List[ValidationResult]
    summary: Dict[str, Any]
    critical_issues: List[str]
    recommendations: List[str]

class FinalValidationSuite:
    def __init__(self):
        self.test_results = []
        self.production_suite = ProductionHardeningSuite()
        self.testing_framework = EnhancedTestFramework()

    async def run_comprehensive_validation(self) -> CertificationReport:
        """Run complete validation suite for production readiness"""
        logger.info("Starting Final Validation Suite for Production Certification")
        start_time = time.time()

        # Initialize production suite
        await self.production_suite.initialize()

        try:
            # Phase 1: Core Infrastructure Validation
            infrastructure_result = await self._validate_infrastructure()
            self.test_results.append(infrastructure_result)

            # Phase 2: Security Certification
            security_result = await self._validate_security()
            self.test_results.append(security_result)

            # Phase 3: Performance Certification
            performance_result = await self._validate_performance()
            self.test_results.append(performance_result)

            # Phase 4: Reliability & Recovery Testing
            reliability_result = await self._validate_reliability()
            self.test_results.append(reliability_result)

            # Phase 5: Data Integrity & Backup Validation
            data_integrity_result = await self._validate_data_integrity()
            self.test_results.append(data_integrity_result)

            # Phase 6: Operational Readiness
            operational_result = await self._validate_operational_readiness()
            self.test_results.append(operational_result)

            # Phase 7: Load Testing Under Stress
            load_test_result = await self._validate_load_testing()
            self.test_results.append(load_test_result)

            # Generate certification report
            report = self._generate_certification_report()

            total_time = time.time() - start_time
            logger.info(f"Final Validation completed in {total_time:.2f}s")
            logger.info(f"Certification Level: {report.certification_level}")
            logger.info(f"Overall Score: {report.overall_score:.1f}/100")

            return report

        except Exception as e:
            logger.error(f"Final validation failed: {e}")
            raise

    async def _validate_infrastructure(self) -> ValidationResult:
        """Validate core infrastructure components"""
        logger.info("Validating Infrastructure...")
        start_time = time.time()

        issues = []
        details = {}
        score = 100.0

        try:
            # Test all database connections with real operations
            vector_store = VectorStore(api_key="secure_qdrant_key_123")
            await vector_store.initialize_collection()

            graph_store = GraphStore(
                uri="bolt://localhost:7687",
                user="neo4j",
                password="testpass123"
            )

            # Perform real operations
            test_embedding = [0.1] * 384
            await vector_store.add_document(
                "infrastructure_test",
                test_embedding,
                {"test": "infrastructure_validation", "timestamp": datetime.now().isoformat()}
            )

            search_results = await vector_store.search("infrastructure", top_k=1)
            if not search_results:
                issues.append("Vector search returned no results")
                score -= 10

            # Test graph operations
            graph_results = graph_store.search("test", top_k=1)
            details["vector_search_count"] = len(search_results)
            details["graph_search_count"] = len(graph_results)

            # Test sandbox execution
            sandbox_manager = SandboxManager()
            result = await sandbox_manager.execute_sandboxed(
                code="print('Infrastructure test'); import os; print(f'Working dir: {os.getcwd()}')",
                language=ExecutionLanguage.PYTHON
            )

            if result.status.value != "completed":
                issues.append(f"Sandbox execution failed: {result.stderr}")
                score -= 15

            details["sandbox_execution"] = {
                "status": result.status.value,
                "exit_code": result.exit_code,
                "execution_time": result.execution_time
            }

            # Test secrets management
            secrets = SecretsManager()
            test_secret = secrets.get_secret("QDRANT_API_KEY")
            if not test_secret:
                issues.append("Secrets management not working")
                score -= 10

            details["secrets_available"] = bool(test_secret)

        except Exception as e:
            issues.append(f"Infrastructure validation error: {e}")
            score -= 25

        execution_time = time.time() - start_time
        status = "PASS" if score >= 90 else "FAIL" if score < 70 else "WARNING"

        return ValidationResult(
            test_name="Infrastructure Validation",
            status=status,
            score=score,
            execution_time=execution_time,
            details=details,
            issues=issues,
            recommendations=["Ensure all database connections are stable"] if issues else []
        )

    async def _validate_security(self) -> ValidationResult:
        """Comprehensive security validation"""
        logger.info("Validating Security...")
        start_time = time.time()

        issues = []
        details = {}
        score = 100.0

        try:
            # Test rate limiting
            for i in range(15):  # Should trigger rate limit
                test_request = {
                    "source_ip": "10.0.0.1",
                    "endpoint": "/api/test",
                    "headers": {"user-agent": "test-client", "accept": "application/json"},
                    "content_length": 1024,
                    "data": {"message": f"Test request {i}"}
                }

                is_valid, result = await self.production_suite.validate_request(test_request)

            # The last requests should be rate limited
            if is_valid:
                issues.append("Rate limiting not working properly")
                score -= 20

            # Test malicious input detection
            malicious_requests = [
                {"data": {"input": "<script>alert('xss')</script>"}},
                {"data": {"query": "'; DROP TABLE users; --"}},
                {"data": {"path": "../../../etc/passwd"}},
                {"data": {"eval": "eval(malicious_code)"}}
            ]

            blocked_count = 0
            for malicious in malicious_requests:
                test_request = {
                    "source_ip": "192.168.1.200",
                    "endpoint": "/api/validate",
                    "headers": {"user-agent": "test-client", "accept": "application/json"},
                    "content_length": len(str(malicious)),
                    **malicious
                }

                is_valid, result = await self.production_suite.validate_request(test_request)
                if not is_valid:
                    blocked_count += 1

            if blocked_count < len(malicious_requests):
                issues.append(f"Only {blocked_count}/{len(malicious_requests)} malicious requests blocked")
                score -= 15

            details["rate_limiting_working"] = not is_valid
            details["malicious_blocked"] = f"{blocked_count}/{len(malicious_requests)}"

            # Test security headers
            security_status = self.production_suite.security_hardening.get_security_status()
            details["security_events"] = security_status.get("recent_events", 0)
            details["blocked_requests"] = security_status.get("blocked_requests", 0)

        except Exception as e:
            issues.append(f"Security validation error: {e}")
            score -= 30

        execution_time = time.time() - start_time
        status = "PASS" if score >= 90 else "FAIL" if score < 70 else "WARNING"

        return ValidationResult(
            test_name="Security Validation",
            status=status,
            score=score,
            execution_time=execution_time,
            details=details,
            issues=issues,
            recommendations=["Review security configurations"] if issues else []
        )

    async def _validate_performance(self) -> ValidationResult:
        """Comprehensive performance validation under load"""
        logger.info("Validating Performance...")
        start_time = time.time()

        issues = []
        details = {}
        score = 100.0

        try:
            # Performance benchmarks
            response_times = []
            error_count = 0

            # Test concurrent requests
            async def single_request():
                req_start = time.time()
                try:
                    # Simulate realistic workload
                    vector_store = VectorStore(api_key="secure_qdrant_key_123")
                    results = await vector_store.search("performance test", top_k=5)

                    sandbox_manager = SandboxManager()
                    result = await sandbox_manager.execute_sandboxed(
                        code="import time; time.sleep(0.1); print('Performance test')",
                        language=ExecutionLanguage.PYTHON
                    )

                    response_time = time.time() - req_start
                    return response_time, result.status.value == "completed"

                except Exception as e:
                    return time.time() - req_start, False

            # Run concurrent load test
            concurrent_requests = 20
            tasks = [single_request() for _ in range(concurrent_requests)]
            results = await asyncio.gather(*tasks, return_exceptions=True)

            for result in results:
                if isinstance(result, Exception):
                    error_count += 1
                    response_times.append(5.0)  # Penalty time
                else:
                    response_time, success = result
                    response_times.append(response_time)
                    if not success:
                        error_count += 1

            # Calculate performance metrics
            avg_response_time = statistics.mean(response_times)
            p95_response_time = sorted(response_times)[int(len(response_times) * 0.95)]
            p99_response_time = sorted(response_times)[int(len(response_times) * 0.99)]
            error_rate = error_count / len(results) * 100

            # Performance thresholds
            if avg_response_time > 2.0:
                issues.append(f"Average response time too high: {avg_response_time:.3f}s")
                score -= 15

            if p95_response_time > 5.0:
                issues.append(f"P95 response time too high: {p95_response_time:.3f}s")
                score -= 10

            if error_rate > 5.0:
                issues.append(f"Error rate too high: {error_rate:.1f}%")
                score -= 20

            details["avg_response_time"] = avg_response_time
            details["p95_response_time"] = p95_response_time
            details["p99_response_time"] = p99_response_time
            details["error_rate"] = error_rate
            details["concurrent_requests"] = concurrent_requests

            # Memory and CPU usage check
            health_status = self.production_suite.get_health_status()
            performance_health = health_status.get("components", {}).get("performance", {})

            if performance_health.get("status") == "unhealthy":
                issues.append("System performance indicators show unhealthy state")
                score -= 10

            details["system_health"] = performance_health.get("status", "unknown")

        except Exception as e:
            issues.append(f"Performance validation error: {e}")
            score -= 30

        execution_time = time.time() - start_time
        status = "PASS" if score >= 90 else "FAIL" if score < 70 else "WARNING"

        return ValidationResult(
            test_name="Performance Validation",
            status=status,
            score=score,
            execution_time=execution_time,
            details=details,
            issues=issues,
            recommendations=["Optimize slow operations", "Scale resources if needed"] if issues else []
        )

    async def _validate_reliability(self) -> ValidationResult:
        """Test system reliability and recovery capabilities"""
        logger.info("Validating Reliability & Recovery...")
        start_time = time.time()

        issues = []
        details = {}
        score = 100.0

        try:
            # Test error tracking and recovery
            original_error_count = len(self.production_suite.error_tracker.errors)

            # Simulate various error scenarios
            error_scenarios = [
                (ConnectionError("Database connection lost"), "database"),
                (TimeoutError("Request timeout"), "network"),
                (PermissionError("Access denied"), "security"),
                (ValueError("Invalid input"), "validation")
            ]

            tracked_errors = []
            for error, category in error_scenarios:
                try:
                    raise error
                except Exception as e:
                    from error_handling.error_tracker import ErrorCategory, ErrorSeverity
                    category_map = {
                        "database": ErrorCategory.DATABASE,
                        "network": ErrorCategory.NETWORK,
                        "security": ErrorCategory.SYSTEM,
                        "validation": ErrorCategory.VALIDATION
                    }

                    error_id = self.production_suite.track_error(
                        e,
                        category_map.get(category, ErrorCategory.UNKNOWN),
                        ErrorSeverity.MEDIUM
                    )
                    tracked_errors.append(error_id)

            # Wait for recovery attempts
            await asyncio.sleep(2)

            new_error_count = len(self.production_suite.error_tracker.errors)
            errors_tracked = new_error_count - original_error_count

            if errors_tracked < len(error_scenarios):
                issues.append("Not all errors were properly tracked")
                score -= 15

            details["errors_tracked"] = errors_tracked
            details["expected_errors"] = len(error_scenarios)

            # Test circuit breaker functionality
            circuit_breaker = self.production_suite.performance_monitor.get_circuit_breaker("test_service")

            # Simulate failures to trigger circuit breaker
            async def failing_service():
                raise Exception("Service unavailable")

            for i in range(7):  # Should trigger circuit breaker
                try:
                    await circuit_breaker.call(failing_service)
                except Exception:
                    pass

            if circuit_breaker.state != "OPEN":
                issues.append("Circuit breaker not functioning properly")
                score -= 15

            details["circuit_breaker_state"] = circuit_breaker.state

            # Test monitoring and alerting
            health_status = self.production_suite.get_health_status()
            if health_status.get("overall_status") == "error":
                issues.append("Health monitoring not working properly")
                score -= 10

            details["health_monitoring"] = health_status.get("overall_status")

        except Exception as e:
            issues.append(f"Reliability validation error: {e}")
            score -= 25

        execution_time = time.time() - start_time
        status = "PASS" if score >= 90 else "FAIL" if score < 70 else "WARNING"

        return ValidationResult(
            test_name="Reliability & Recovery Validation",
            status=status,
            score=score,
            execution_time=execution_time,
            details=details,
            issues=issues,
            recommendations=["Improve error recovery mechanisms"] if issues else []
        )

    async def _validate_data_integrity(self) -> ValidationResult:
        """Validate data integrity and backup systems"""
        logger.info("Validating Data Integrity & Backups...")
        start_time = time.time()

        issues = []
        details = {}
        score = 100.0

        try:
            # Test data consistency across stores
            test_data = {
                "id": "integrity_test_001",
                "content": "Data integrity validation test",
                "timestamp": datetime.now().isoformat(),
                "metadata": {"test_type": "validation", "version": "1.0"}
            }

            # Add data to vector store
            vector_store = VectorStore(api_key="secure_qdrant_key_123")
            test_embedding = [0.1] * 384
            await vector_store.add_document(
                test_data["content"],
                test_embedding,
                test_data["metadata"]
            )

            # Verify data retrieval
            search_results = await vector_store.search("integrity validation", top_k=1)
            if not search_results:
                issues.append("Data not properly stored in vector database")
                score -= 15

            details["vector_data_stored"] = len(search_results) > 0

            # Test backup functionality
            backup_manager = self.production_suite.backup_manager

            # Check backup configurations
            config_count = len(backup_manager.configs)
            if config_count < 3:  # Should have at least 3 backup configs
                issues.append(f"Insufficient backup configurations: {config_count}")
                score -= 10

            details["backup_configs"] = config_count

            # Test backup creation (would be full backup in production)
            try:
                # Simulate config backup
                from backup.backup_manager import BackupConfig
                test_config = BackupConfig(
                    name="validation_test",
                    source_path="config",
                    backup_type="config",
                    retention_days=1,
                    schedule_hours=[datetime.now().hour],
                    compression=True
                )
                backup_manager.add_backup_config(test_config)

                backup_record = await backup_manager.run_backup("validation_test")

                if backup_record.status != "completed":
                    issues.append(f"Backup failed: {backup_record.error_message}")
                    score -= 20
                else:
                    details["test_backup_size"] = backup_record.size_bytes
                    details["test_backup_verification"] = backup_record.verification_status

            except Exception as backup_error:
                issues.append(f"Backup test failed: {backup_error}")
                score -= 15

            # Test data validation integrity
            data_validation_tests = [
                ("valid_json", '{"test": "data"}'),
                ("invalid_json", '{"test": invalid}'),
                ("sql_injection", "'; DROP TABLE test; --"),
                ("xss_attempt", "<script>alert('test')</script>")
            ]

            validation_results = {}
            for test_name, test_input in data_validation_tests:
                try:
                    # Use security validation
                    test_request = {
                        "source_ip": "192.168.1.100",
                        "endpoint": "/api/validate",
                        "headers": {"user-agent": "test", "accept": "application/json"},
                        "content_length": len(test_input),
                        "data": {"input": test_input}
                    }

                    is_valid, result = await self.production_suite.validate_request(test_request)
                    validation_results[test_name] = is_valid

                except Exception as e:
                    validation_results[test_name] = f"error: {e}"

            # Check that malicious inputs are rejected
            malicious_blocked = not validation_results.get("sql_injection", False) and not validation_results.get("xss_attempt", False)
            if not malicious_blocked:
                issues.append("Malicious input not properly blocked")
                score -= 15

            details["validation_results"] = validation_results

        except Exception as e:
            issues.append(f"Data integrity validation error: {e}")
            score -= 25

        execution_time = time.time() - start_time
        status = "PASS" if score >= 90 else "FAIL" if score < 70 else "WARNING"

        return ValidationResult(
            test_name="Data Integrity & Backup Validation",
            status=status,
            score=score,
            execution_time=execution_time,
            details=details,
            issues=issues,
            recommendations=["Implement additional data validation checks"] if issues else []
        )

    async def _validate_operational_readiness(self) -> ValidationResult:
        """Validate operational readiness and monitoring"""
        logger.info("Validating Operational Readiness...")
        start_time = time.time()

        issues = []
        details = {}
        score = 100.0

        try:
            # Test comprehensive monitoring
            diagnostics = self.production_suite.export_diagnostics()

            required_components = ["performance_metrics", "error_events", "security_audit", "backup_records"]
            missing_components = [comp for comp in required_components if comp not in diagnostics]

            if missing_components:
                issues.append(f"Missing diagnostic components: {missing_components}")
                score -= 15

            details["diagnostic_components"] = list(diagnostics.keys())

            # Test health check endpoints
            health_status = self.production_suite.get_health_status()

            required_health_components = ["performance", "errors", "security", "backups"]
            health_components = health_status.get("components", {})
            missing_health = [comp for comp in required_health_components if comp not in health_components]

            if missing_health:
                issues.append(f"Missing health check components: {missing_health}")
                score -= 10

            details["health_components"] = list(health_components.keys())
            details["overall_health"] = health_status.get("overall_status")

            # Test logging and audit trails
            audit_data = self.production_suite.security_hardening.export_audit_log(hours=1)
            if len(audit_data) == 0:
                issues.append("No audit logs generated")
                score -= 10

            details["audit_events"] = len(audit_data)

            # Test performance metrics collection
            performance_metrics = self.production_suite.performance_monitor.export_metrics()
            if len(performance_metrics) == 0:
                issues.append("No performance metrics collected")
                score -= 10

            details["performance_metrics_count"] = len(performance_metrics)

            # Test error tracking
            error_summary = self.production_suite.error_tracker.get_error_summary()
            details["error_tracking"] = {
                "total_errors": error_summary.get("total_errors", 0),
                "recent_errors": error_summary.get("recent_errors", 0),
                "resolved_errors": error_summary.get("resolved_errors", 0)
            }

            # Test backup status
            backup_status = self.production_suite.backup_manager.get_backup_status()
            if backup_status.get("total_configs", 0) < 3:
                issues.append("Insufficient backup configurations for production")
                score -= 10

            details["backup_status"] = backup_status

            # Test secrets management
            secrets_manager = SecretsManager()
            required_secrets = ["QDRANT_API_KEY", "NEO4J_PASSWORD", "REDIS_PASSWORD"]
            missing_secrets = []

            for secret in required_secrets:
                if not secrets_manager.get_secret(secret):
                    missing_secrets.append(secret)

            if missing_secrets:
                issues.append(f"Missing required secrets: {missing_secrets}")
                score -= 15

            details["secrets_configured"] = len(required_secrets) - len(missing_secrets)

        except Exception as e:
            issues.append(f"Operational readiness validation error: {e}")
            score -= 25

        execution_time = time.time() - start_time
        status = "PASS" if score >= 90 else "FAIL" if score < 70 else "WARNING"

        return ValidationResult(
            test_name="Operational Readiness Validation",
            status=status,
            score=score,
            execution_time=execution_time,
            details=details,
            issues=issues,
            recommendations=["Set up comprehensive monitoring dashboards"] if issues else []
        )

    async def _validate_load_testing(self) -> ValidationResult:
        """Comprehensive load testing under stress"""
        logger.info("Validating Load Testing...")
        start_time = time.time()

        issues = []
        details = {}
        score = 100.0

        try:
            # High-intensity load test
            concurrent_users = 50
            requests_per_user = 10
            total_requests = concurrent_users * requests_per_user

            logger.info(f"Running load test: {concurrent_users} concurrent users, {requests_per_user} requests each")

            response_times = []
            error_count = 0
            successful_requests = 0

            async def user_simulation(user_id: int):
                """Simulate a user making multiple requests"""
                user_response_times = []
                user_errors = 0

                for request_num in range(requests_per_user):
                    request_start = time.time()

                    try:
                        # Simulate realistic mixed workload
                        operations = [
                            self._simulate_vector_search,
                            self._simulate_graph_query,
                            self._simulate_sandbox_execution
                        ]

                        # Choose random operation
                        import random
                        operation = random.choice(operations)

                        success = await operation(f"user_{user_id}_req_{request_num}")

                        response_time = time.time() - request_start
                        user_response_times.append(response_time)

                        if not success:
                            user_errors += 1

                        # Small delay between requests
                        await asyncio.sleep(0.01)

                    except Exception as e:
                        response_time = time.time() - request_start
                        user_response_times.append(response_time)
                        user_errors += 1

                return user_response_times, user_errors

            # Run concurrent user simulations
            tasks = [user_simulation(i) for i in range(concurrent_users)]
            user_results = await asyncio.gather(*tasks, return_exceptions=True)

            # Aggregate results
            for result in user_results:
                if isinstance(result, Exception):
                    error_count += requests_per_user
                    response_times.extend([10.0] * requests_per_user)  # Penalty time
                else:
                    user_times, user_errors = result
                    response_times.extend(user_times)
                    error_count += user_errors
                    successful_requests += requests_per_user - user_errors

            # Calculate performance metrics
            avg_response_time = statistics.mean(response_times)
            p95_response_time = sorted(response_times)[int(len(response_times) * 0.95)]
            p99_response_time = sorted(response_times)[int(len(response_times) * 0.99)]
            error_rate = (error_count / total_requests) * 100
            throughput = successful_requests / (time.time() - start_time)

            # Load test thresholds (stricter for load testing)
            if avg_response_time > 1.0:
                issues.append(f"Average response time under load too high: {avg_response_time:.3f}s")
                score -= 20

            if p95_response_time > 3.0:
                issues.append(f"P95 response time under load too high: {p95_response_time:.3f}s")
                score -= 15

            if error_rate > 2.0:
                issues.append(f"Error rate under load too high: {error_rate:.1f}%")
                score -= 25

            if throughput < 10.0:  # requests per second
                issues.append(f"Throughput too low: {throughput:.1f} req/s")
                score -= 15

            details.update({
                "concurrent_users": concurrent_users,
                "total_requests": total_requests,
                "successful_requests": successful_requests,
                "avg_response_time": avg_response_time,
                "p95_response_time": p95_response_time,
                "p99_response_time": p99_response_time,
                "error_rate": error_rate,
                "throughput_rps": throughput
            })

            # System stability check during load
            health_status = self.production_suite.get_health_status()
            if health_status.get("overall_status") in ["unhealthy", "error"]:
                issues.append("System became unstable under load")
                score -= 20

            details["system_stability"] = health_status.get("overall_status")

        except Exception as e:
            issues.append(f"Load testing validation error: {e}")
            score -= 30

        execution_time = time.time() - start_time
        status = "PASS" if score >= 90 else "FAIL" if score < 70 else "WARNING"

        return ValidationResult(
            test_name="Load Testing Validation",
            status=status,
            score=score,
            execution_time=execution_time,
            details=details,
            issues=issues,
            recommendations=["Optimize performance bottlenecks", "Scale infrastructure"] if issues else []
        )

    async def _simulate_vector_search(self, context: str) -> bool:
        """Simulate vector search operation"""
        try:
            vector_store = VectorStore(api_key="secure_qdrant_key_123")
            results = await vector_store.search(f"load test {context}", top_k=3)
            return len(results) >= 0  # Success if no exception
        except Exception:
            return False

    async def _simulate_graph_query(self, context: str) -> bool:
        """Simulate graph query operation"""
        try:
            graph_store = GraphStore(
                uri="bolt://localhost:7687",
                user="neo4j",
                password="testpass123"
            )
            results = graph_store.search(f"load test {context}", top_k=3)
            return len(results) >= 0
        except Exception:
            return False

    async def _simulate_sandbox_execution(self, context: str) -> bool:
        """Simulate sandbox execution"""
        try:
            sandbox_manager = SandboxManager()
            result = await sandbox_manager.execute_sandboxed(
                code=f"print('Load test: {context}'); result = 1 + 1; print(f'Result: {{result}}')",
                language=ExecutionLanguage.PYTHON
            )
            return result.status.value == "completed" and result.exit_code == 0
        except Exception:
            return False

    def _generate_certification_report(self) -> CertificationReport:
        """Generate final certification report"""

        # Calculate overall score
        total_score = sum(result.score for result in self.test_results)
        overall_score = total_score / len(self.test_results) if self.test_results else 0

        # Determine certification level
        if overall_score >= 95:
            certification_level = "PRODUCTION_READY"
        elif overall_score >= 85:
            certification_level = "NEEDS_MINOR_WORK"
        elif overall_score >= 70:
            certification_level = "NEEDS_MAJOR_WORK"
        else:
            certification_level = "NOT_READY"

        # Collect critical issues
        critical_issues = []
        all_recommendations = []

        for result in self.test_results:
            if result.status == "FAIL":
                critical_issues.extend(result.issues)
            all_recommendations.extend(result.recommendations)

        # Generate summary
        summary = {
            "total_tests": len(self.test_results),
            "passed_tests": len([r for r in self.test_results if r.status == "PASS"]),
            "failed_tests": len([r for r in self.test_results if r.status == "FAIL"]),
            "warning_tests": len([r for r in self.test_results if r.status == "WARNING"]),
            "total_execution_time": sum(r.execution_time for r in self.test_results),
            "average_score": overall_score
        }

        return CertificationReport(
            timestamp=datetime.now(),
            overall_score=overall_score,
            certification_level=certification_level,
            test_results=self.test_results,
            summary=summary,
            critical_issues=critical_issues,
            recommendations=list(set(all_recommendations))  # Remove duplicates
        )

    def export_certification_report(self, report: CertificationReport, file_path: Optional[str] = None) -> str:
        """Export certification report to file"""

        if file_path is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            file_path = f"production_certification_report_{timestamp}.json"

        # Convert report to serializable format
        report_data = asdict(report)

        # Convert datetime objects to strings
        def convert_datetime(obj):
            if isinstance(obj, datetime):
                return obj.isoformat()
            elif isinstance(obj, dict):
                return {k: convert_datetime(v) for k, v in obj.items()}
            elif isinstance(obj, list):
                return [convert_datetime(item) for item in obj]
            return obj

        serializable_report = convert_datetime(report_data)

        with open(file_path, 'w') as f:
            json.dump(serializable_report, f, indent=2)

        logger.info(f"Certification report exported to: {file_path}")
        return file_path

# Main execution
async def main():
    """Run final validation suite"""
    validator = FinalValidationSuite()

    try:
        # Run comprehensive validation
        report = await validator.run_comprehensive_validation()

        # Export report
        report_file = validator.export_certification_report(report)

        # Print summary
        print("\n" + "="*80)
        print("PRODUCTION CERTIFICATION REPORT")
        print("="*80)
        print(f"Timestamp: {report.timestamp}")
        print(f"Overall Score: {report.overall_score:.1f}/100")
        print(f"Certification Level: {report.certification_level}")
        print()

        print("Test Results:")
        for result in report.test_results:
            status_symbol = "✓" if result.status == "PASS" else "✗" if result.status == "FAIL" else "⚠"
            print(f"  {status_symbol} {result.test_name}: {result.status} ({result.score:.1f}/100)")

        print()
        print(f"Summary:")
        print(f"  Total Tests: {report.summary['total_tests']}")
        print(f"  Passed: {report.summary['passed_tests']}")
        print(f"  Failed: {report.summary['failed_tests']}")
        print(f"  Warnings: {report.summary['warning_tests']}")
        print(f"  Total Execution Time: {report.summary['total_execution_time']:.2f}s")

        if report.critical_issues:
            print()
            print("Critical Issues:")
            for issue in report.critical_issues:
                print(f"  - {issue}")

        if report.recommendations:
            print()
            print("Recommendations:")
            for rec in report.recommendations:
                print(f"  - {rec}")

        print()
        print(f"Full report saved to: {report_file}")
        print("="*80)

        return report.certification_level == "PRODUCTION_READY"

    except Exception as e:
        logger.error(f"Validation failed: {e}")
        return False

    finally:
        await validator.production_suite.shutdown()

if __name__ == "__main__":
    success = asyncio.run(main())
    exit(0 if success else 1)