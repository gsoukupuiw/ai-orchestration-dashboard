#!/usr/bin/env python3
"""
Production Hardening Suite
Integration of all production hardening components
"""

import asyncio
import logging
import os
import sys
from typing import Dict, List, Optional, Any
from datetime import datetime
from pathlib import Path

# Import hardening components
sys.path.append(str(Path(__file__).parent))

from monitoring.performance_monitor import PerformanceMonitor, AlertRule, cpu_alert, memory_alert, response_time_alert
from error_handling.error_tracker import ErrorTracker, ErrorCategory, ErrorSeverity, RecoveryStrategy
from security.security_hardening import SecurityHardening
from backup.backup_manager import BackupManager, BackupConfig

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class ProductionHardeningSuite:
    def __init__(self):
        self.performance_monitor = None
        self.error_tracker = None
        self.security_hardening = None
        self.backup_manager = None
        self.initialized = False

    async def initialize(self):
        """Initialize all hardening components"""
        logger.info("Initializing Production Hardening Suite...")

        try:
            # Initialize Performance Monitor
            alert_rules = [
                AlertRule("cpu_percent", 80.0, "gt", 60, cpu_alert),
                AlertRule("memory_percent", 80.0, "gt", 60, memory_alert),
                AlertRule("avg_response_time", 2.0, "gt", 30, response_time_alert)
            ]
            self.performance_monitor = PerformanceMonitor(alert_rules)

            # Initialize Error Tracker
            self.error_tracker = ErrorTracker()
            await self._setup_error_recovery_strategies()

            # Initialize Security Hardening
            self.security_hardening = SecurityHardening()

            # Initialize Backup Manager
            self.backup_manager = BackupManager("production_backups")
            self._setup_backup_configs()

            self.initialized = True
            logger.info("Production Hardening Suite initialized successfully")

        except Exception as e:
            logger.error(f"Failed to initialize Production Hardening Suite: {e}")
            raise

    async def _setup_error_recovery_strategies(self):
        """Setup error recovery strategies"""
        from error_handling.error_tracker import (
            database_recovery_strategy,
            network_recovery_strategy,
            sandbox_recovery_strategy
        )

        # Register recovery strategies
        self.error_tracker.register_recovery_strategy(
            ErrorCategory.DATABASE,
            RecoveryStrategy("database_reconnect", database_recovery_strategy, 3)
        )

        self.error_tracker.register_recovery_strategy(
            ErrorCategory.NETWORK,
            RecoveryStrategy("network_retry", network_recovery_strategy, 5)
        )

        self.error_tracker.register_recovery_strategy(
            ErrorCategory.SANDBOX,
            RecoveryStrategy("sandbox_restart", sandbox_recovery_strategy, 2)
        )

        # Add alert callbacks for critical errors
        async def critical_error_alert(error_event, reason):
            logger.critical(f"CRITICAL ERROR ALERT: {reason} - {error_event.id}")

        self.error_tracker.add_alert_callback(critical_error_alert)

    def _setup_backup_configs(self):
        """Setup backup configurations"""
        # Application data backup
        self.backup_manager.add_backup_config(BackupConfig(
            name="app_data",
            source_path="data",
            backup_type="file",
            retention_days=30,
            schedule_hours=[2],  # 2 AM daily
            compression=True
        ))

        # Configuration backup
        self.backup_manager.add_backup_config(BackupConfig(
            name="config_files",
            source_path="config",
            backup_type="config",
            retention_days=7,
            schedule_hours=[2, 14],  # 2 AM and 2 PM
            compression=True
        ))

        # Database backups
        self.backup_manager.add_backup_config(BackupConfig(
            name="qdrant_db",
            source_path="qdrant://localhost:6333",
            backup_type="database",
            retention_days=14,
            schedule_hours=[3],  # 3 AM daily
            compression=True
        ))

        self.backup_manager.add_backup_config(BackupConfig(
            name="neo4j_db",
            source_path="neo4j://localhost:7687",
            backup_type="database",
            retention_days=14,
            schedule_hours=[4],  # 4 AM daily
            compression=True
        ))

        self.backup_manager.add_backup_config(BackupConfig(
            name="redis_db",
            source_path="redis://localhost:6379",
            backup_type="database",
            retention_days=7,
            schedule_hours=[5],  # 5 AM daily
            compression=True
        ))

    async def start_monitoring(self):
        """Start all monitoring services"""
        if not self.initialized:
            await self.initialize()

        logger.info("Starting production monitoring services...")

        # Start performance monitoring
        monitoring_task = asyncio.create_task(
            self.performance_monitor.start_monitoring(interval_seconds=30)
        )

        return monitoring_task

    async def validate_request(self, request_data: Dict[str, Any]) -> tuple[bool, Dict[str, Any]]:
        """Validate incoming request through security hardening"""
        if not self.initialized:
            await self.initialize()

        return await self.security_hardening.validate_request(request_data)

    def track_error(self,
                   exception: Exception,
                   category: ErrorCategory = ErrorCategory.UNKNOWN,
                   severity: ErrorSeverity = ErrorSeverity.MEDIUM,
                   context: Dict[str, Any] = None) -> str:
        """Track an error through error tracker"""
        if not self.initialized:
            logger.warning("Production Hardening Suite not initialized, using basic error logging")
            logger.error(f"Error: {exception}")
            return "untracked"

        return self.error_tracker.track_error(exception, category, severity, context)

    def record_request_metrics(self, response_time: float, error: bool = False):
        """Record request metrics"""
        if self.performance_monitor:
            self.performance_monitor.record_request(response_time, error)

    async def run_backup(self, config_name: str):
        """Run a specific backup"""
        if not self.initialized:
            await self.initialize()

        return await self.backup_manager.run_backup(config_name)

    async def run_scheduled_backups(self):
        """Run scheduled backups based on current time"""
        if not self.initialized:
            await self.initialize()

        current_hour = datetime.now().hour

        for config_name, config in self.backup_manager.configs.items():
            if current_hour in config.schedule_hours:
                try:
                    logger.info(f"Running scheduled backup: {config_name}")
                    await self.backup_manager.run_backup(config_name)
                except Exception as e:
                    self.track_error(e, ErrorCategory.SYSTEM, ErrorSeverity.HIGH,
                                   {"backup_config": config_name})

    async def cleanup_old_data(self):
        """Cleanup old backups and logs"""
        if not self.initialized:
            await self.initialize()

        try:
            await self.backup_manager.cleanup_old_backups()
            logger.info("Cleanup completed successfully")
        except Exception as e:
            self.track_error(e, ErrorCategory.SYSTEM, ErrorSeverity.MEDIUM,
                           {"operation": "cleanup"})

    def get_health_status(self) -> Dict[str, Any]:
        """Get comprehensive system health status"""
        if not self.initialized:
            return {"status": "not_initialized"}

        try:
            performance_health = self.performance_monitor.get_health_status()
            error_summary = self.error_tracker.get_error_summary()
            security_status = self.security_hardening.get_security_status()
            backup_status = self.backup_manager.get_backup_status()

            overall_health = "healthy"

            # Check for critical issues
            if performance_health.get("status") == "unhealthy":
                overall_health = "unhealthy"
            elif error_summary.get("critical_errors", 0) > 0:
                overall_health = "degraded"
            elif security_status.get("blocked_requests", 0) > 10:
                overall_health = "under_attack"

            return {
                "overall_status": overall_health,
                "timestamp": datetime.now().isoformat(),
                "components": {
                    "performance": performance_health,
                    "errors": error_summary,
                    "security": security_status,
                    "backups": backup_status
                }
            }

        except Exception as e:
            logger.error(f"Failed to get health status: {e}")
            return {"status": "error", "message": str(e)}

    def export_diagnostics(self) -> Dict[str, Any]:
        """Export comprehensive diagnostics data"""
        if not self.initialized:
            return {"error": "not_initialized"}

        try:
            return {
                "timestamp": datetime.now().isoformat(),
                "performance_metrics": self.performance_monitor.export_metrics(),
                "error_events": self.error_tracker.export_errors(),
                "security_audit": self.security_hardening.export_audit_log(hours=24),
                "backup_records": [
                    {
                        "id": r.id,
                        "config": r.config_name,
                        "timestamp": r.timestamp.isoformat(),
                        "status": r.status,
                        "size": r.size_bytes
                    }
                    for r in self.backup_manager.records
                ]
            }

        except Exception as e:
            logger.error(f"Failed to export diagnostics: {e}")
            return {"error": str(e)}

    async def shutdown(self):
        """Gracefully shutdown all services"""
        logger.info("Shutting down Production Hardening Suite...")

        if self.performance_monitor:
            self.performance_monitor.stop_monitoring()

        logger.info("Production Hardening Suite shutdown complete")

# Example usage and testing
async def test_production_hardening():
    """Test the production hardening suite"""
    suite = ProductionHardeningSuite()

    try:
        # Initialize
        await suite.initialize()

        # Test request validation
        test_request = {
            "source_ip": "192.168.1.100",
            "endpoint": "/api/test",
            "user_id": "test_user",
            "headers": {"user-agent": "test-client", "accept": "application/json"},
            "content_length": 1024,
            "data": {"message": "Hello World"}
        }

        is_valid, result = await suite.validate_request(test_request)
        logger.info(f"Request validation result: {is_valid}")

        # Test error tracking
        try:
            raise ValueError("Test error for tracking")
        except Exception as e:
            error_id = suite.track_error(e, ErrorCategory.VALIDATION, ErrorSeverity.LOW)
            logger.info(f"Tracked error with ID: {error_id}")

        # Test metrics recording
        suite.record_request_metrics(0.5, error=False)
        suite.record_request_metrics(1.2, error=True)

        # Test backup (would run actual backup in production)
        logger.info("Testing backup configuration...")

        # Get health status
        health = suite.get_health_status()
        logger.info(f"Health status: {health['overall_status']}")

        # Start monitoring for a short time
        logger.info("Starting monitoring for 10 seconds...")
        monitoring_task = await suite.start_monitoring()

        # Let it run briefly
        await asyncio.sleep(10)

        # Export diagnostics
        diagnostics = suite.export_diagnostics()
        logger.info(f"Exported diagnostics with {len(diagnostics)} components")

    except Exception as e:
        logger.error(f"Production hardening test failed: {e}")

    finally:
        await suite.shutdown()

if __name__ == "__main__":
    asyncio.run(test_production_hardening())