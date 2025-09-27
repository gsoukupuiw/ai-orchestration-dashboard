#!/usr/bin/env python3
"""
MCP Endpoint Soak Test
Validates ≥99% successful RPC calls during a 1-hour test period
"""

import asyncio
import json
import logging
import time
import uuid
from datetime import datetime, timedelta
from statistics import mean, stdev
from typing import Dict, List, Optional, Tuple
import websockets
from dataclasses import dataclass, asdict

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

@dataclass
class TestResult:
    """Individual test result"""
    timestamp: datetime
    endpoint: str
    success: bool
    latency_ms: float
    error_message: Optional[str] = None

@dataclass
class SoakTestStats:
    """Soak test statistics"""
    total_calls: int
    successful_calls: int
    failed_calls: int
    success_rate: float
    avg_latency_ms: float
    p95_latency_ms: float
    p99_latency_ms: float
    test_duration_minutes: float
    calls_per_minute: float

class MCPSoakTester:
    """MCP endpoint soak tester"""

    def __init__(self, server_url: str = "ws://localhost:8765",
                 test_duration_hours: float = 1.0,
                 calls_per_second: float = 2.0):
        self.server_url = server_url
        self.test_duration_hours = test_duration_hours
        self.calls_per_second = calls_per_second
        self.results: List[TestResult] = []
        self.start_time = None
        self.running = False

    async def connect_to_server(self) -> Optional[websockets.WebSocketServerProtocol]:
        """Connect to MCP server"""
        try:
            websocket = await websockets.connect(self.server_url)
            logger.info(f"Connected to MCP server at {self.server_url}")
            return websocket
        except Exception as e:
            logger.error(f"Failed to connect to MCP server: {e}")
            return None

    async def send_request(self, websocket, method: str, params: dict = None) -> Tuple[bool, float, Optional[str]]:
        """Send a single MCP request and measure response time"""
        start_time = time.perf_counter()

        try:
            request = {
                "jsonrpc": "2.0",
                "id": str(uuid.uuid4()),
                "method": method,
                "params": params or {}
            }

            await websocket.send(json.dumps(request))
            response = await asyncio.wait_for(websocket.recv(), timeout=10.0)

            end_time = time.perf_counter()
            latency_ms = (end_time - start_time) * 1000

            response_data = json.loads(response)

            if "error" in response_data:
                return False, latency_ms, response_data["error"]["message"]
            else:
                return True, latency_ms, None

        except asyncio.TimeoutError:
            end_time = time.perf_counter()
            latency_ms = (end_time - start_time) * 1000
            return False, latency_ms, "Request timeout"
        except Exception as e:
            end_time = time.perf_counter()
            latency_ms = (end_time - start_time) * 1000
            return False, latency_ms, str(e)

    async def test_endpoint(self, websocket, endpoint: str) -> TestResult:
        """Test a single endpoint"""
        success, latency_ms, error_message = await self.send_request(websocket, endpoint)

        result = TestResult(
            timestamp=datetime.now(),
            endpoint=endpoint,
            success=success,
            latency_ms=latency_ms,
            error_message=error_message
        )

        self.results.append(result)
        return result

    async def initialize_session(self, websocket) -> bool:
        """Initialize MCP session"""
        try:
            # Initialize the MCP session
            success, _, error = await self.send_request(websocket, "initialize", {
                "protocolVersion": "2024-11-05",
                "capabilities": {
                    "prompts": {},
                    "resources": {},
                    "tools": {}
                },
                "clientInfo": {
                    "name": "mcp-soak-tester",
                    "version": "1.0.0"
                }
            })

            if not success:
                logger.error(f"Failed to initialize session: {error}")
                return False

            # Send initialized notification
            await websocket.send(json.dumps({
                "jsonrpc": "2.0",
                "method": "notifications/initialized"
            }))

            return True

        except Exception as e:
            logger.error(f"Session initialization failed: {e}")
            return False

    async def run_soak_test(self) -> SoakTestStats:
        """Run the full soak test"""
        logger.info(f"🚀 Starting MCP soak test for {self.test_duration_hours} hours...")
        logger.info(f"📈 Target: {self.calls_per_second} calls/second")

        self.start_time = datetime.now()
        self.running = True
        end_time = self.start_time + timedelta(hours=self.test_duration_hours)

        # Endpoints to test
        endpoints = [
            "ping",
            "tools/list",
            "prompts/list",
            "resources/list"
        ]

        websocket = await self.connect_to_server()
        if not websocket:
            raise Exception("Could not connect to MCP server")

        # Initialize session
        if not await self.initialize_session(websocket):
            raise Exception("Could not initialize MCP session")

        call_interval = 1.0 / self.calls_per_second
        next_call_time = time.time()
        call_count = 0

        try:
            while datetime.now() < end_time and self.running:
                current_time = time.time()

                if current_time >= next_call_time:
                    # Select endpoint in round-robin fashion
                    endpoint = endpoints[call_count % len(endpoints)]

                    # Execute test
                    result = await self.test_endpoint(websocket, endpoint)

                    call_count += 1
                    next_call_time = current_time + call_interval

                    # Log progress every 100 calls
                    if call_count % 100 == 0:
                        elapsed = (datetime.now() - self.start_time).total_seconds() / 60
                        success_rate = (sum(1 for r in self.results[-100:] if r.success) /
                                      min(100, len(self.results))) * 100
                        logger.info(f"📊 Progress: {call_count} calls, {elapsed:.1f}min elapsed, "
                                  f"recent success rate: {success_rate:.1f}%")
                else:
                    # Sleep until next call time
                    await asyncio.sleep(0.01)

        except KeyboardInterrupt:
            logger.info("🛑 Soak test interrupted by user")
            self.running = False
        finally:
            await websocket.close()

        # Calculate statistics
        stats = self.calculate_statistics()
        logger.info(f"✅ Soak test completed: {stats.success_rate:.2f}% success rate")

        return stats

    def calculate_statistics(self) -> SoakTestStats:
        """Calculate test statistics"""
        if not self.results:
            return SoakTestStats(0, 0, 0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0)

        total_calls = len(self.results)
        successful_calls = sum(1 for r in self.results if r.success)
        failed_calls = total_calls - successful_calls
        success_rate = (successful_calls / total_calls) * 100 if total_calls > 0 else 0.0

        latencies = [r.latency_ms for r in self.results]
        avg_latency = mean(latencies) if latencies else 0.0

        # Calculate percentiles
        sorted_latencies = sorted(latencies)
        p95_index = int(0.95 * len(sorted_latencies)) if sorted_latencies else 0
        p99_index = int(0.99 * len(sorted_latencies)) if sorted_latencies else 0

        p95_latency = sorted_latencies[p95_index] if sorted_latencies else 0.0
        p99_latency = sorted_latencies[p99_index] if sorted_latencies else 0.0

        test_duration_minutes = ((datetime.now() - self.start_time).total_seconds() / 60
                               if self.start_time else 0.0)
        calls_per_minute = total_calls / test_duration_minutes if test_duration_minutes > 0 else 0.0

        return SoakTestStats(
            total_calls=total_calls,
            successful_calls=successful_calls,
            failed_calls=failed_calls,
            success_rate=success_rate,
            avg_latency_ms=avg_latency,
            p95_latency_ms=p95_latency,
            p99_latency_ms=p99_latency,
            test_duration_minutes=test_duration_minutes,
            calls_per_minute=calls_per_minute
        )

    def save_results(self, filename: str = None):
        """Save test results to file"""
        if not filename:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"mcp_soak_test_results_{timestamp}.json"

        stats = self.calculate_statistics()

        output_data = {
            "test_metadata": {
                "server_url": self.server_url,
                "test_duration_hours": self.test_duration_hours,
                "calls_per_second": self.calls_per_second,
                "start_time": self.start_time.isoformat() if self.start_time else None,
                "end_time": datetime.now().isoformat()
            },
            "statistics": asdict(stats),
            "results": [asdict(r) for r in self.results]
        }

        with open(filename, 'w') as f:
            json.dump(output_data, f, indent=2, default=str)

        logger.info(f"💾 Results saved to {filename}")
        return filename

async def run_quick_soak_test(duration_minutes: float = 5.0):
    """Run a quick soak test for demonstration"""
    logger.info(f"🧪 Running quick {duration_minutes}-minute soak test...")

    tester = MCPSoakTester(
        test_duration_hours=duration_minutes / 60.0,
        calls_per_second=5.0  # Higher rate for quick test
    )

    stats = await tester.run_soak_test()
    tester.save_results()

    # Print results
    logger.info("📊 SOAK TEST RESULTS:")
    logger.info(f"  📞 Total calls: {stats.total_calls}")
    logger.info(f"  ✅ Successful: {stats.successful_calls}")
    logger.info(f"  ❌ Failed: {stats.failed_calls}")
    logger.info(f"  📈 Success rate: {stats.success_rate:.2f}%")
    logger.info(f"  ⏱️  Average latency: {stats.avg_latency_ms:.1f}ms")
    logger.info(f"  📊 P95 latency: {stats.p95_latency_ms:.1f}ms")
    logger.info(f"  📊 P99 latency: {stats.p99_latency_ms:.1f}ms")
    logger.info(f"  🕒 Test duration: {stats.test_duration_minutes:.1f} minutes")
    logger.info(f"  🚀 Calls per minute: {stats.calls_per_minute:.1f}")

    # Validate against requirements
    target_success_rate = 99.0
    if stats.success_rate >= target_success_rate:
        logger.info(f"✅ SUCCESS: {stats.success_rate:.2f}% ≥ {target_success_rate}% (target)")
    else:
        logger.error(f"❌ FAILED: {stats.success_rate:.2f}% < {target_success_rate}% (target)")

    return stats

async def run_full_soak_test():
    """Run the full 1-hour soak test"""
    logger.info("🚀 Starting FULL 1-hour MCP soak test...")

    tester = MCPSoakTester(
        test_duration_hours=1.0,
        calls_per_second=2.0
    )

    stats = await tester.run_soak_test()
    tester.save_results()

    # Print results
    logger.info("📊 FULL SOAK TEST RESULTS:")
    logger.info(f"  📞 Total calls: {stats.total_calls}")
    logger.info(f"  ✅ Successful: {stats.successful_calls}")
    logger.info(f"  ❌ Failed: {stats.failed_calls}")
    logger.info(f"  📈 Success rate: {stats.success_rate:.2f}%")
    logger.info(f"  ⏱️  Average latency: {stats.avg_latency_ms:.1f}ms")
    logger.info(f"  📊 P95 latency: {stats.p95_latency_ms:.1f}ms")
    logger.info(f"  📊 P99 latency: {stats.p99_latency_ms:.1f}ms")
    logger.info(f"  🕒 Test duration: {stats.test_duration_minutes:.1f} minutes")
    logger.info(f"  🚀 Calls per minute: {stats.calls_per_minute:.1f}")

    # Validate against requirements
    target_success_rate = 99.0
    if stats.success_rate >= target_success_rate:
        logger.info(f"✅ SUCCESS: {stats.success_rate:.2f}% ≥ {target_success_rate}% (target)")
        logger.info("🎉 MCP soak test PASSED!")
    else:
        logger.error(f"❌ FAILED: {stats.success_rate:.2f}% < {target_success_rate}% (target)")
        logger.error("💥 MCP soak test FAILED!")

    return stats

if __name__ == "__main__":
    import sys

    if len(sys.argv) > 1 and sys.argv[1] == "--quick":
        asyncio.run(run_quick_soak_test(duration_minutes=2.0))
    elif len(sys.argv) > 1 and sys.argv[1] == "--full":
        asyncio.run(run_full_soak_test())
    else:
        # Default to quick test for demonstration
        asyncio.run(run_quick_soak_test(duration_minutes=2.0))