#!/usr/bin/env python3
"""
Production Security Hardening
Rate limiting, request validation, audit logging, security headers
"""

import asyncio
import logging
import json
import hashlib
import time
import re
from typing import Dict, List, Optional, Any, Set
from dataclasses import dataclass, asdict
from datetime import datetime, timedelta
from collections import defaultdict, deque
from functools import wraps
import ipaddress
from urllib.parse import urlparse

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@dataclass
class SecurityEvent:
    timestamp: datetime
    event_type: str
    severity: str
    source_ip: str
    user_id: Optional[str]
    endpoint: str
    details: Dict[str, Any]
    blocked: bool = False

@dataclass
class RateLimitRule:
    name: str
    requests_per_window: int
    window_seconds: int
    identifier_type: str  # "ip", "user", "endpoint"
    action: str  # "block", "throttle", "log"

class SecurityValidator:
    def __init__(self):
        self.blocked_ips = set()
        self.suspicious_patterns = [
            r'<script[^>]*>.*?</script>',  # XSS
            r'union\s+select',  # SQL injection
            r'\.\./',  # Path traversal
            r'javascript:',  # JS injection
            r'eval\s*\(',  # Code injection
            r'system\s*\(',  # Command injection
        ]
        self.max_request_size = 10 * 1024 * 1024  # 10MB
        self.required_headers = ['user-agent', 'accept']

    def validate_request(self, request_data: Dict[str, Any]) -> tuple[bool, List[str]]:
        """Validate incoming request for security issues"""
        issues = []

        # Check request size
        if request_data.get('content_length', 0) > self.max_request_size:
            issues.append(f"Request too large: {request_data.get('content_length')} bytes")

        # Check for malicious patterns in all string fields
        for field, value in request_data.items():
            if isinstance(value, str):
                for pattern in self.suspicious_patterns:
                    if re.search(pattern, value, re.IGNORECASE):
                        issues.append(f"Suspicious pattern in {field}: {pattern}")

        # Check required headers
        headers = request_data.get('headers', {})
        for header in self.required_headers:
            if header.lower() not in [h.lower() for h in headers.keys()]:
                issues.append(f"Missing required header: {header}")

        # Check IP address
        source_ip = request_data.get('source_ip')
        if source_ip and source_ip in self.blocked_ips:
            issues.append(f"Blocked IP address: {source_ip}")

        return len(issues) == 0, issues

    def is_valid_ip(self, ip: str) -> bool:
        """Check if IP address is valid"""
        try:
            ipaddress.ip_address(ip)
            return True
        except ValueError:
            return False

    def block_ip(self, ip: str, reason: str):
        """Block an IP address"""
        if self.is_valid_ip(ip):
            self.blocked_ips.add(ip)
            logger.warning(f"Blocked IP {ip}: {reason}")

    def unblock_ip(self, ip: str):
        """Unblock an IP address"""
        if ip in self.blocked_ips:
            self.blocked_ips.remove(ip)
            logger.info(f"Unblocked IP {ip}")

class RateLimiter:
    def __init__(self):
        self.rules = []
        self.request_history = defaultdict(deque)  # identifier -> deque of timestamps

    def add_rule(self, rule: RateLimitRule):
        """Add a rate limiting rule"""
        self.rules.append(rule)
        logger.info(f"Added rate limit rule: {rule.name}")

    def check_rate_limit(self, identifier: str, endpoint: str = None) -> tuple[bool, Optional[RateLimitRule]]:
        """Check if request should be rate limited"""
        now = time.time()

        for rule in self.rules:
            # Get identifier for this rule
            if rule.identifier_type == "endpoint" and endpoint:
                key = f"{rule.identifier_type}:{endpoint}"
            else:
                key = f"{rule.identifier_type}:{identifier}"

            # Clean old requests outside window
            window_start = now - rule.window_seconds
            request_times = self.request_history[key]

            while request_times and request_times[0] < window_start:
                request_times.popleft()

            # Check if limit exceeded
            if len(request_times) >= rule.requests_per_window:
                logger.warning(f"Rate limit exceeded for {key}: {len(request_times)} requests in {rule.window_seconds}s")
                return False, rule

            # Record this request
            request_times.append(now)

        return True, None

class AuditLogger:
    def __init__(self, log_file: Optional[str] = None):
        self.log_file = log_file
        self.events = deque(maxlen=10000)

    def log_event(self, event: SecurityEvent):
        """Log a security event"""
        self.events.append(event)

        # Log to file if specified
        if self.log_file:
            try:
                with open(self.log_file, 'a') as f:
                    f.write(json.dumps(asdict(event), default=str) + '\n')
            except Exception as e:
                logger.error(f"Failed to write audit log: {e}")

        # Log to standard logger
        severity_map = {
            "low": logger.info,
            "medium": logger.warning,
            "high": logger.error,
            "critical": logger.critical
        }

        log_func = severity_map.get(event.severity, logger.info)
        log_func(f"AUDIT: {event.event_type} from {event.source_ip} on {event.endpoint}")

    def search_events(self,
                     event_type: Optional[str] = None,
                     source_ip: Optional[str] = None,
                     time_range: Optional[tuple[datetime, datetime]] = None) -> List[SecurityEvent]:
        """Search audit events"""
        results = list(self.events)

        if event_type:
            results = [e for e in results if e.event_type == event_type]

        if source_ip:
            results = [e for e in results if e.source_ip == source_ip]

        if time_range:
            start_time, end_time = time_range
            results = [e for e in results if start_time <= e.timestamp <= end_time]

        return results

class SecurityHeadersManager:
    def __init__(self):
        self.default_headers = {
            'X-Frame-Options': 'DENY',
            'X-Content-Type-Options': 'nosniff',
            'X-XSS-Protection': '1; mode=block',
            'Strict-Transport-Security': 'max-age=31536000; includeSubDomains',
            'Content-Security-Policy': "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'",
            'Referrer-Policy': 'strict-origin-when-cross-origin',
            'Permissions-Policy': 'geolocation=(), microphone=(), camera=()'
        }

    def get_security_headers(self, endpoint: str = None) -> Dict[str, str]:
        """Get security headers for response"""
        headers = self.default_headers.copy()

        # Customize headers based on endpoint
        if endpoint and '/api/' in endpoint:
            headers['Cache-Control'] = 'no-cache, no-store, must-revalidate'
            headers['Pragma'] = 'no-cache'
            headers['Expires'] = '0'

        return headers

class SecurityHardening:
    def __init__(self):
        self.validator = SecurityValidator()
        self.rate_limiter = RateLimiter()
        self.audit_logger = AuditLogger("security_audit.log")
        self.headers_manager = SecurityHeadersManager()
        self.setup_default_rules()

    def setup_default_rules(self):
        """Setup default security rules"""
        # Rate limiting rules
        self.rate_limiter.add_rule(RateLimitRule(
            name="global_rate_limit",
            requests_per_window=100,
            window_seconds=60,
            identifier_type="ip",
            action="block"
        ))

        self.rate_limiter.add_rule(RateLimitRule(
            name="auth_rate_limit",
            requests_per_window=5,
            window_seconds=300,  # 5 minutes
            identifier_type="ip",
            action="block"
        ))

        self.rate_limiter.add_rule(RateLimitRule(
            name="api_rate_limit",
            requests_per_window=1000,
            window_seconds=3600,  # 1 hour
            identifier_type="user",
            action="throttle"
        ))

    async def validate_request(self, request_data: Dict[str, Any]) -> tuple[bool, Dict[str, Any]]:
        """Comprehensive request validation"""
        source_ip = request_data.get('source_ip', 'unknown')
        endpoint = request_data.get('endpoint', 'unknown')
        user_id = request_data.get('user_id')

        # Security validation
        is_valid, security_issues = self.validator.validate_request(request_data)

        if not is_valid:
            event = SecurityEvent(
                timestamp=datetime.now(),
                event_type="security_violation",
                severity="high",
                source_ip=source_ip,
                user_id=user_id,
                endpoint=endpoint,
                details={"issues": security_issues},
                blocked=True
            )
            self.audit_logger.log_event(event)

            # Block IP for repeated violations
            if len(security_issues) > 3:
                self.validator.block_ip(source_ip, "Multiple security violations")

            return False, {"error": "Security validation failed", "issues": security_issues}

        # Rate limiting
        rate_ok, violated_rule = self.rate_limiter.check_rate_limit(source_ip, endpoint)

        if not rate_ok:
            event = SecurityEvent(
                timestamp=datetime.now(),
                event_type="rate_limit_exceeded",
                severity="medium",
                source_ip=source_ip,
                user_id=user_id,
                endpoint=endpoint,
                details={"rule": violated_rule.name if violated_rule else "unknown"},
                blocked=True
            )
            self.audit_logger.log_event(event)

            return False, {"error": "Rate limit exceeded", "retry_after": violated_rule.window_seconds if violated_rule else 60}

        # Log successful request
        event = SecurityEvent(
            timestamp=datetime.now(),
            event_type="request_allowed",
            severity="low",
            source_ip=source_ip,
            user_id=user_id,
            endpoint=endpoint,
            details=request_data,
            blocked=False
        )
        self.audit_logger.log_event(event)

        return True, {"headers": self.headers_manager.get_security_headers(endpoint)}

    def get_security_status(self) -> Dict[str, Any]:
        """Get current security status"""
        recent_events = [e for e in self.audit_logger.events
                        if e.timestamp > datetime.now() - timedelta(hours=1)]

        blocked_events = [e for e in recent_events if e.blocked]

        return {
            "blocked_ips": len(self.validator.blocked_ips),
            "recent_events": len(recent_events),
            "blocked_requests": len(blocked_events),
            "rate_limit_rules": len(self.rate_limiter.rules),
            "security_violations": len([e for e in recent_events if e.event_type == "security_violation"])
        }

    def export_audit_log(self, hours: int = 24) -> List[Dict[str, Any]]:
        """Export audit log for analysis"""
        cutoff = datetime.now() - timedelta(hours=hours)
        recent_events = [e for e in self.audit_logger.events if e.timestamp > cutoff]
        return [asdict(event) for event in recent_events]

# Security middleware decorator
def secure_endpoint(security_hardening: SecurityHardening):
    """Decorator to secure API endpoints"""
    def decorator(func):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            # Extract request data (this would be customized based on framework)
            request_data = kwargs.get('request_data', {})

            # Validate request
            is_valid, response_data = await security_hardening.validate_request(request_data)

            if not is_valid:
                return {"error": response_data["error"], "status": 403}

            # Execute original function
            try:
                result = await func(*args, **kwargs) if asyncio.iscoroutinefunction(func) else func(*args, **kwargs)

                # Add security headers to response
                if isinstance(result, dict):
                    result["headers"] = response_data.get("headers", {})

                return result
            except Exception as e:
                # Log security-related errors
                event = SecurityEvent(
                    timestamp=datetime.now(),
                    event_type="endpoint_error",
                    severity="medium",
                    source_ip=request_data.get('source_ip', 'unknown'),
                    user_id=request_data.get('user_id'),
                    endpoint=request_data.get('endpoint', 'unknown'),
                    details={"error": str(e)},
                    blocked=False
                )
                security_hardening.audit_logger.log_event(event)
                raise e

        return wrapper
    return decorator

# Example usage and testing
async def test_security_hardening():
    """Test the security hardening system"""

    security = SecurityHardening()

    # Test normal request
    normal_request = {
        "source_ip": "192.168.1.100",
        "endpoint": "/api/chat",
        "user_id": "user123",
        "headers": {"user-agent": "test-client", "accept": "application/json"},
        "content_length": 1024,
        "data": {"message": "Hello, how are you?"}
    }

    is_valid, result = await security.validate_request(normal_request)
    logger.info(f"Normal request validation: {is_valid}")

    # Test malicious request
    malicious_request = {
        "source_ip": "10.0.0.1",
        "endpoint": "/api/search",
        "headers": {"user-agent": "test-client"},
        "content_length": 2048,
        "data": {"query": "<script>alert('xss')</script> OR 1=1; DROP TABLE users;"}
    }

    is_valid, result = await security.validate_request(malicious_request)
    logger.info(f"Malicious request validation: {is_valid}")

    # Test rate limiting
    for i in range(10):
        is_valid, result = await security.validate_request(normal_request)

    logger.info(f"Rate limit test (10 requests): {is_valid}")

    # Test oversized request
    oversized_request = normal_request.copy()
    oversized_request["content_length"] = 20 * 1024 * 1024  # 20MB

    is_valid, result = await security.validate_request(oversized_request)
    logger.info(f"Oversized request validation: {is_valid}")

    # Get security status
    status = security.get_security_status()
    logger.info(f"Security status: {status}")

    # Test secured endpoint
    @secure_endpoint(security)
    async def test_endpoint(request_data):
        return {"response": "Hello World"}

    try:
        result = await test_endpoint(request_data=normal_request)
        logger.info(f"Secured endpoint result: {result}")
    except Exception as e:
        logger.error(f"Secured endpoint error: {e}")

if __name__ == "__main__":
    asyncio.run(test_security_hardening())