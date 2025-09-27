#!/usr/bin/env python3
"""
Production Error Tracking and Recovery System
Comprehensive error handling with recovery strategies
"""

import asyncio
import logging
import json
import traceback
from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass, asdict
from datetime import datetime, timedelta
from collections import defaultdict, deque
from enum import Enum
import hashlib

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class ErrorSeverity(Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"

class ErrorCategory(Enum):
    AUTHENTICATION = "authentication"
    DATABASE = "database"
    NETWORK = "network"
    VALIDATION = "validation"
    SANDBOX = "sandbox"
    SYSTEM = "system"
    UNKNOWN = "unknown"

@dataclass
class ErrorEvent:
    id: str
    timestamp: datetime
    category: ErrorCategory
    severity: ErrorSeverity
    message: str
    traceback: str
    context: Dict[str, Any]
    count: int = 1
    first_occurrence: Optional[datetime] = None
    last_occurrence: Optional[datetime] = None
    resolved: bool = False
    resolution_strategy: Optional[str] = None

class RecoveryStrategy:
    def __init__(self, name: str, handler: Callable, max_attempts: int = 3):
        self.name = name
        self.handler = handler
        self.max_attempts = max_attempts
        self.attempt_count = 0

    async def execute(self, error_event: ErrorEvent) -> bool:
        """Execute recovery strategy"""
        self.attempt_count += 1
        try:
            if asyncio.iscoroutinefunction(self.handler):
                result = await self.handler(error_event)
            else:
                result = self.handler(error_event)
            return result
        except Exception as e:
            logger.error(f"Recovery strategy {self.name} failed: {e}")
            return False

    def can_retry(self) -> bool:
        return self.attempt_count < self.max_attempts

class ErrorTracker:
    def __init__(self):
        self.errors = {}  # error_id -> ErrorEvent
        self.error_counts = defaultdict(int)
        self.recovery_strategies = {}
        self.error_patterns = deque(maxlen=1000)
        self.alert_callbacks = []
        self.auto_recovery_enabled = True

    def track_error(self,
                   exception: Exception,
                   category: ErrorCategory = ErrorCategory.UNKNOWN,
                   severity: ErrorSeverity = ErrorSeverity.MEDIUM,
                   context: Dict[str, Any] = None) -> str:
        """Track an error occurrence"""

        # Generate error ID based on exception type and message
        error_signature = f"{type(exception).__name__}:{str(exception)}"
        error_id = hashlib.md5(error_signature.encode()).hexdigest()[:8]

        context = context or {}
        now = datetime.now()

        if error_id in self.errors:
            # Update existing error
            error_event = self.errors[error_id]
            error_event.count += 1
            error_event.last_occurrence = now
            error_event.context.update(context)
        else:
            # Create new error event
            error_event = ErrorEvent(
                id=error_id,
                timestamp=now,
                category=category,
                severity=severity,
                message=str(exception),
                traceback=traceback.format_exc(),
                context=context,
                first_occurrence=now,
                last_occurrence=now
            )
            self.errors[error_id] = error_event

        # Update patterns and counts
        self.error_counts[category] += 1
        self.error_patterns.append({
            "timestamp": now,
            "category": category.value,
            "severity": severity.value,
            "error_id": error_id
        })

        # Log the error
        self._log_error(error_event)

        # Trigger alerts if needed
        asyncio.create_task(self._check_alerts(error_event))

        # Attempt automatic recovery
        if self.auto_recovery_enabled:
            asyncio.create_task(self._attempt_recovery(error_event))

        return error_id

    def _log_error(self, error_event: ErrorEvent):
        """Log error with appropriate level"""
        log_msg = f"Error {error_event.id}: {error_event.message} (Count: {error_event.count})"

        if error_event.severity == ErrorSeverity.CRITICAL:
            logger.critical(log_msg)
        elif error_event.severity == ErrorSeverity.HIGH:
            logger.error(log_msg)
        elif error_event.severity == ErrorSeverity.MEDIUM:
            logger.warning(log_msg)
        else:
            logger.info(log_msg)

    async def _check_alerts(self, error_event: ErrorEvent):
        """Check if alerts should be triggered"""
        try:
            # Critical errors always trigger alerts
            if error_event.severity == ErrorSeverity.CRITICAL:
                await self._trigger_alert(error_event, "Critical error occurred")

            # High frequency errors trigger alerts
            elif error_event.count >= 5:
                await self._trigger_alert(error_event, f"High frequency error (count: {error_event.count})")

            # Pattern-based alerts
            recent_errors = [p for p in self.error_patterns
                           if p["timestamp"] > datetime.now() - timedelta(minutes=5)]

            if len(recent_errors) >= 10:
                await self._trigger_alert(error_event, "Error spike detected")

        except Exception as e:
            logger.error(f"Alert check failed: {e}")

    async def _trigger_alert(self, error_event: ErrorEvent, reason: str):
        """Trigger alert callbacks"""
        for callback in self.alert_callbacks:
            try:
                if asyncio.iscoroutinefunction(callback):
                    await callback(error_event, reason)
                else:
                    callback(error_event, reason)
            except Exception as e:
                logger.error(f"Alert callback failed: {e}")

    async def _attempt_recovery(self, error_event: ErrorEvent):
        """Attempt automatic recovery"""
        try:
            strategy_name = f"{error_event.category.value}_recovery"

            if strategy_name in self.recovery_strategies:
                strategy = self.recovery_strategies[strategy_name]

                if strategy.can_retry():
                    logger.info(f"Attempting recovery for {error_event.id} using {strategy.name}")
                    success = await strategy.execute(error_event)

                    if success:
                        error_event.resolved = True
                        error_event.resolution_strategy = strategy.name
                        logger.info(f"Successfully recovered error {error_event.id}")
                    else:
                        logger.warning(f"Recovery failed for error {error_event.id}")

        except Exception as e:
            logger.error(f"Recovery attempt failed: {e}")

    def register_recovery_strategy(self, category: ErrorCategory, strategy: RecoveryStrategy):
        """Register a recovery strategy for an error category"""
        self.recovery_strategies[f"{category.value}_recovery"] = strategy

    def add_alert_callback(self, callback: Callable):
        """Add alert callback function"""
        self.alert_callbacks.append(callback)

    def get_error_summary(self) -> Dict[str, Any]:
        """Get error tracking summary"""
        now = datetime.now()
        recent_errors = [e for e in self.errors.values()
                        if e.last_occurrence and e.last_occurrence > now - timedelta(hours=1)]

        return {
            "total_errors": len(self.errors),
            "recent_errors": len(recent_errors),
            "error_counts_by_category": dict(self.error_counts),
            "critical_errors": len([e for e in self.errors.values()
                                  if e.severity == ErrorSeverity.CRITICAL and not e.resolved]),
            "resolved_errors": len([e for e in self.errors.values() if e.resolved])
        }

    def get_error_details(self, error_id: str) -> Optional[Dict[str, Any]]:
        """Get details for a specific error"""
        if error_id in self.errors:
            error_event = self.errors[error_id]
            return asdict(error_event)
        return None

    def export_errors(self, include_resolved: bool = False) -> List[Dict[str, Any]]:
        """Export all errors for analysis"""
        errors = self.errors.values()
        if not include_resolved:
            errors = [e for e in errors if not e.resolved]

        return [asdict(error) for error in errors]

# Recovery strategies
async def database_recovery_strategy(error_event: ErrorEvent) -> bool:
    """Recovery strategy for database errors"""
    logger.info(f"Attempting database recovery for error {error_event.id}")

    try:
        # Check if it's a connection error
        if "connection" in error_event.message.lower():
            # Wait and retry connection
            await asyncio.sleep(2)
            # In real implementation, would attempt to reconnect
            logger.info("Database connection recovery attempted")
            return True

        # Check if it's an authentication error
        elif "authentication" in error_event.message.lower():
            # Refresh credentials
            logger.info("Database authentication recovery attempted")
            return True

    except Exception as e:
        logger.error(f"Database recovery failed: {e}")

    return False

async def network_recovery_strategy(error_event: ErrorEvent) -> bool:
    """Recovery strategy for network errors"""
    logger.info(f"Attempting network recovery for error {error_event.id}")

    try:
        # Exponential backoff for retries
        backoff_time = min(2 ** error_event.count, 30)
        await asyncio.sleep(backoff_time)

        # In real implementation, would retry the network operation
        logger.info(f"Network recovery attempted with {backoff_time}s backoff")
        return True

    except Exception as e:
        logger.error(f"Network recovery failed: {e}")

    return False

async def sandbox_recovery_strategy(error_event: ErrorEvent) -> bool:
    """Recovery strategy for sandbox errors"""
    logger.info(f"Attempting sandbox recovery for error {error_event.id}")

    try:
        # Check for resource constraints
        if "memory" in error_event.message.lower():
            logger.info("Sandbox memory recovery attempted")
            return True

        # Check for permission issues
        elif "permission" in error_event.message.lower():
            logger.info("Sandbox permission recovery attempted")
            return True

    except Exception as e:
        logger.error(f"Sandbox recovery failed: {e}")

    return False

# Alert callbacks
async def email_alert(error_event: ErrorEvent, reason: str):
    """Email alert callback (placeholder)"""
    logger.warning(f"EMAIL ALERT: {reason} - Error {error_event.id}: {error_event.message}")

async def slack_alert(error_event: ErrorEvent, reason: str):
    """Slack alert callback (placeholder)"""
    logger.warning(f"SLACK ALERT: {reason} - Error {error_event.id}: {error_event.message}")

# Example usage and testing
async def test_error_tracking():
    """Test the error tracking system"""

    # Create error tracker
    tracker = ErrorTracker()

    # Register recovery strategies
    tracker.register_recovery_strategy(
        ErrorCategory.DATABASE,
        RecoveryStrategy("database_reconnect", database_recovery_strategy, 3)
    )

    tracker.register_recovery_strategy(
        ErrorCategory.NETWORK,
        RecoveryStrategy("network_retry", network_recovery_strategy, 5)
    )

    tracker.register_recovery_strategy(
        ErrorCategory.SANDBOX,
        RecoveryStrategy("sandbox_restart", sandbox_recovery_strategy, 2)
    )

    # Add alert callbacks
    tracker.add_alert_callback(email_alert)
    tracker.add_alert_callback(slack_alert)

    # Simulate various errors
    try:
        raise ConnectionError("Database connection failed")
    except Exception as e:
        tracker.track_error(e, ErrorCategory.DATABASE, ErrorSeverity.HIGH,
                          {"database": "qdrant", "operation": "search"})

    try:
        raise TimeoutError("Network request timeout")
    except Exception as e:
        tracker.track_error(e, ErrorCategory.NETWORK, ErrorSeverity.MEDIUM,
                          {"endpoint": "/api/chat", "timeout": 30})

    try:
        raise PermissionError("Sandbox file access denied")
    except Exception as e:
        tracker.track_error(e, ErrorCategory.SANDBOX, ErrorSeverity.HIGH,
                          {"sandbox_id": "test_123", "file": "/tmp/test.txt"})

    # Simulate repeated error
    for i in range(3):
        try:
            raise ValueError("Invalid input format")
        except Exception as e:
            tracker.track_error(e, ErrorCategory.VALIDATION, ErrorSeverity.LOW)

    # Wait for recovery attempts
    await asyncio.sleep(1)

    # Get summary
    summary = tracker.get_error_summary()
    logger.info(f"Error summary: {summary}")

    # Export errors
    errors = tracker.export_errors()
    logger.info(f"Exported {len(errors)} unresolved errors")

if __name__ == "__main__":
    asyncio.run(test_error_tracking())