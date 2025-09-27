#!/usr/bin/env python3
"""
Production Performance Monitor
Real-time monitoring with alerting and circuit breakers
"""

import asyncio
import time
import logging
import json
from typing import Dict, List, Optional, Callable, Any
from dataclasses import dataclass, asdict
from datetime import datetime, timedelta
from collections import deque, defaultdict
import psutil
import aiohttp
from contextlib import asynccontextmanager

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@dataclass
class PerformanceMetrics:
    timestamp: datetime
    cpu_percent: float
    memory_percent: float
    disk_usage_percent: float
    network_io: Dict[str, int]
    request_count: int
    error_count: int
    avg_response_time: float
    p95_response_time: float
    active_connections: int

@dataclass
class AlertRule:
    metric_name: str
    threshold: float
    operator: str  # "gt", "lt", "eq"
    duration_seconds: int
    alert_callback: Optional[Callable] = None

class CircuitBreaker:
    def __init__(self, failure_threshold: int = 5, recovery_timeout: int = 60):
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.failure_count = 0
        self.last_failure_time = None
        self.state = "CLOSED"  # CLOSED, OPEN, HALF_OPEN

    async def call(self, func: Callable, *args, **kwargs):
        if self.state == "OPEN":
            if self._should_attempt_reset():
                self.state = "HALF_OPEN"
            else:
                raise Exception("Circuit breaker is OPEN")

        try:
            result = await func(*args, **kwargs) if asyncio.iscoroutinefunction(func) else func(*args, **kwargs)
            self._on_success()
            return result
        except Exception as e:
            self._on_failure()
            raise e

    def _should_attempt_reset(self) -> bool:
        return (
            self.last_failure_time and
            datetime.now() - self.last_failure_time > timedelta(seconds=self.recovery_timeout)
        )

    def _on_success(self):
        self.failure_count = 0
        self.state = "CLOSED"

    def _on_failure(self):
        self.failure_count += 1
        self.last_failure_time = datetime.now()
        if self.failure_count >= self.failure_threshold:
            self.state = "OPEN"

class PerformanceMonitor:
    def __init__(self, alert_rules: List[AlertRule] = None):
        self.metrics_history = deque(maxlen=1000)
        self.alert_rules = alert_rules or []
        self.circuit_breakers = {}
        self.response_times = deque(maxlen=100)
        self.request_count = 0
        self.error_count = 0
        self.active_connections = 0
        self.monitoring = False

    async def start_monitoring(self, interval_seconds: int = 30):
        """Start continuous performance monitoring"""
        self.monitoring = True
        logger.info("Starting performance monitoring...")

        while self.monitoring:
            try:
                metrics = await self._collect_metrics()
                self.metrics_history.append(metrics)
                await self._check_alerts(metrics)

                logger.info(f"Metrics: CPU {metrics.cpu_percent:.1f}%, "
                          f"Memory {metrics.memory_percent:.1f}%, "
                          f"Requests {metrics.request_count}, "
                          f"Errors {metrics.error_count}, "
                          f"Avg Response {metrics.avg_response_time:.3f}s")

                await asyncio.sleep(interval_seconds)
            except Exception as e:
                logger.error(f"Monitoring error: {e}")
                await asyncio.sleep(interval_seconds)

    def stop_monitoring(self):
        """Stop performance monitoring"""
        self.monitoring = False
        logger.info("Performance monitoring stopped")

    async def _collect_metrics(self) -> PerformanceMetrics:
        """Collect current system metrics"""

        # System metrics
        cpu_percent = psutil.cpu_percent(interval=1)
        memory = psutil.virtual_memory()
        disk = psutil.disk_usage('/')
        net_io = psutil.net_io_counters()

        # Response time metrics
        avg_response_time = sum(self.response_times) / len(self.response_times) if self.response_times else 0
        p95_response_time = sorted(self.response_times)[int(len(self.response_times) * 0.95)] if self.response_times else 0

        return PerformanceMetrics(
            timestamp=datetime.now(),
            cpu_percent=cpu_percent,
            memory_percent=memory.percent,
            disk_usage_percent=disk.percent,
            network_io={
                "bytes_sent": net_io.bytes_sent,
                "bytes_recv": net_io.bytes_recv
            },
            request_count=self.request_count,
            error_count=self.error_count,
            avg_response_time=avg_response_time,
            p95_response_time=p95_response_time,
            active_connections=self.active_connections
        )

    async def _check_alerts(self, metrics: PerformanceMetrics):
        """Check alert rules against current metrics"""
        for rule in self.alert_rules:
            try:
                metric_value = getattr(metrics, rule.metric_name, None)
                if metric_value is None:
                    continue

                triggered = False
                if rule.operator == "gt" and metric_value > rule.threshold:
                    triggered = True
                elif rule.operator == "lt" and metric_value < rule.threshold:
                    triggered = True
                elif rule.operator == "eq" and metric_value == rule.threshold:
                    triggered = True

                if triggered and rule.alert_callback:
                    await self._execute_alert(rule, metric_value)

            except Exception as e:
                logger.error(f"Alert check error for {rule.metric_name}: {e}")

    async def _execute_alert(self, rule: AlertRule, value: float):
        """Execute alert callback"""
        try:
            if asyncio.iscoroutinefunction(rule.alert_callback):
                await rule.alert_callback(rule, value)
            else:
                rule.alert_callback(rule, value)
        except Exception as e:
            logger.error(f"Alert callback error: {e}")

    def record_request(self, response_time: float, error: bool = False):
        """Record request metrics"""
        self.request_count += 1
        self.response_times.append(response_time)
        if error:
            self.error_count += 1

    def get_circuit_breaker(self, name: str) -> CircuitBreaker:
        """Get or create circuit breaker"""
        if name not in self.circuit_breakers:
            self.circuit_breakers[name] = CircuitBreaker()
        return self.circuit_breakers[name]

    @asynccontextmanager
    async def monitor_request(self, service_name: str = "default"):
        """Context manager to monitor individual requests"""
        start_time = time.time()
        self.active_connections += 1

        try:
            yield
            response_time = time.time() - start_time
            self.record_request(response_time, error=False)
        except Exception as e:
            response_time = time.time() - start_time
            self.record_request(response_time, error=True)
            raise e
        finally:
            self.active_connections -= 1

    def get_health_status(self) -> Dict[str, Any]:
        """Get current health status"""
        if not self.metrics_history:
            return {"status": "unknown", "reason": "no_metrics"}

        latest = self.metrics_history[-1]

        # Define health thresholds
        if latest.cpu_percent > 90:
            return {"status": "unhealthy", "reason": "high_cpu", "value": latest.cpu_percent}
        if latest.memory_percent > 90:
            return {"status": "unhealthy", "reason": "high_memory", "value": latest.memory_percent}
        if latest.disk_usage_percent > 90:
            return {"status": "unhealthy", "reason": "high_disk", "value": latest.disk_usage_percent}
        if latest.avg_response_time > 5.0:
            return {"status": "unhealthy", "reason": "slow_response", "value": latest.avg_response_time}
        if latest.error_count > 10:
            return {"status": "unhealthy", "reason": "high_errors", "value": latest.error_count}

        return {"status": "healthy", "metrics": asdict(latest)}

    def export_metrics(self) -> List[Dict[str, Any]]:
        """Export metrics for external monitoring systems"""
        return [asdict(metric) for metric in self.metrics_history]

# Default alert callbacks
async def cpu_alert(rule: AlertRule, value: float):
    logger.warning(f"CPU ALERT: {value:.1f}% exceeds threshold {rule.threshold}%")

async def memory_alert(rule: AlertRule, value: float):
    logger.warning(f"MEMORY ALERT: {value:.1f}% exceeds threshold {rule.threshold}%")

async def response_time_alert(rule: AlertRule, value: float):
    logger.warning(f"RESPONSE TIME ALERT: {value:.3f}s exceeds threshold {rule.threshold}s")

# Example usage and testing
async def test_monitoring():
    """Test the performance monitoring system"""

    # Define alert rules
    alert_rules = [
        AlertRule("cpu_percent", 80.0, "gt", 60, cpu_alert),
        AlertRule("memory_percent", 80.0, "gt", 60, memory_alert),
        AlertRule("avg_response_time", 2.0, "gt", 30, response_time_alert)
    ]

    monitor = PerformanceMonitor(alert_rules)

    # Test request monitoring
    async with monitor.monitor_request("test_service"):
        await asyncio.sleep(0.1)  # Simulate request processing

    # Test circuit breaker
    breaker = monitor.get_circuit_breaker("test_service")

    try:
        async def failing_function():
            raise Exception("Service unavailable")

        # This should trigger circuit breaker after failures
        for i in range(6):
            try:
                await breaker.call(failing_function)
            except Exception:
                pass

        logger.info(f"Circuit breaker state: {breaker.state}")

    except Exception as e:
        logger.info(f"Expected circuit breaker exception: {e}")

    # Collect and display metrics
    metrics = await monitor._collect_metrics()
    logger.info(f"Current metrics: {asdict(metrics)}")

    # Check health status
    health = monitor.get_health_status()
    logger.info(f"Health status: {health}")

if __name__ == "__main__":
    asyncio.run(test_monitoring())