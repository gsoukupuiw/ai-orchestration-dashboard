#!/usr/bin/env python3
"""
MCP Server Endpoint Testing Script
Tests all MCP protocol endpoints for proper functionality
"""

import asyncio
import websockets
import json
import logging
from typing import Dict, Any, List

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class MCPTestClient:
    """Test client for MCP server endpoints"""

    def __init__(self, server_url: str = "ws://localhost:8765"):
        self.server_url = server_url
        self.websocket = None
        self.request_id = 0

    async def connect(self):
        """Connect to MCP server"""
        try:
            self.websocket = await websockets.connect(self.server_url)
            logger.info(f"Connected to MCP server at {self.server_url}")
            return True
        except Exception as e:
            logger.error(f"Failed to connect to MCP server: {e}")
            return False

    async def disconnect(self):
        """Disconnect from MCP server"""
        if self.websocket:
            await self.websocket.close()
            logger.info("Disconnected from MCP server")

    def get_request_id(self) -> int:
        """Get next request ID"""
        self.request_id += 1
        return self.request_id

    async def send_request(self, method: str, params: Dict[str, Any] = None) -> Dict[str, Any]:
        """Send JSON-RPC request to MCP server"""
        if not self.websocket:
            raise RuntimeError("Not connected to server")

        request = {
            "jsonrpc": "2.0",
            "id": self.get_request_id(),
            "method": method
        }

        if params:
            request["params"] = params

        # Send request
        await self.websocket.send(json.dumps(request))
        logger.debug(f"Sent request: {method}")

        # Receive response
        response_data = await self.websocket.recv()
        response = json.loads(response_data)
        logger.debug(f"Received response for {method}: {response}")

        return response

    async def test_initialize(self) -> bool:
        """Test MCP initialize endpoint"""
        try:
            response = await self.send_request("initialize", {
                "protocolVersion": "2024-11-05",
                "capabilities": {
                    "prompts": {},
                    "resources": {},
                    "tools": {}
                },
                "clientInfo": {
                    "name": "test-client",
                    "version": "1.0.0"
                }
            })

            if response.get("result"):
                logger.info("✅ Initialize endpoint working")
                return True
            else:
                logger.error(f"Initialize failed: {response}")
                return False
        except Exception as e:
            logger.error(f"Initialize test failed: {e}")
            return False

    async def test_list_tools(self) -> bool:
        """Test tools/list endpoint"""
        try:
            response = await self.send_request("tools/list")

            if response.get("result"):
                tools = response["result"].get("tools", [])
                logger.info(f"✅ Tools/list endpoint working - found {len(tools)} tools")
                return True
            else:
                logger.error(f"Tools/list failed: {response}")
                return False
        except Exception as e:
            logger.error(f"Tools/list test failed: {e}")
            return False

    async def test_list_prompts(self) -> bool:
        """Test prompts/list endpoint"""
        try:
            response = await self.send_request("prompts/list")

            if response.get("result"):
                prompts = response["result"].get("prompts", [])
                logger.info(f"✅ Prompts/list endpoint working - found {len(prompts)} prompts")
                return True
            else:
                logger.error(f"Prompts/list failed: {response}")
                return False
        except Exception as e:
            logger.error(f"Prompts/list test failed: {e}")
            return False

    async def test_list_resources(self) -> bool:
        """Test resources/list endpoint"""
        try:
            response = await self.send_request("resources/list")

            if response.get("result"):
                resources = response["result"].get("resources", [])
                logger.info(f"✅ Resources/list endpoint working - found {len(resources)} resources")
                return True
            else:
                logger.error(f"Resources/list failed: {response}")
                return False
        except Exception as e:
            logger.error(f"Resources/list test failed: {e}")
            return False

    async def test_ping(self) -> bool:
        """Test ping endpoint"""
        try:
            response = await self.send_request("ping")

            if response.get("result"):
                logger.info("✅ Ping endpoint working")
                return True
            else:
                logger.error(f"Ping failed: {response}")
                return False
        except Exception as e:
            logger.error(f"Ping test failed: {e}")
            return False

async def start_mcp_server():
    """Start MCP server in background"""
    try:
        from mcp_servers.mcp_protocol_server import MCPServer

        # Create and start server
        server = MCPServer(host="localhost", port=8765)

        # Start server in background
        server_task = asyncio.create_task(server.start())
        logger.info("MCP server started on ws://localhost:8765")

        # Wait a moment for server to start
        await asyncio.sleep(2)

        return server_task
    except Exception as e:
        logger.error(f"Failed to start MCP server: {e}")
        return None

async def test_all_endpoints():
    """Test all MCP server endpoints"""
    logger.info("🧪 Starting MCP endpoint testing...")

    # Start MCP server
    server_task = await start_mcp_server()
    if not server_task:
        logger.error("Failed to start MCP server")
        return False

    # Create test client
    client = MCPTestClient()

    try:
        # Connect to server
        connected = await client.connect()
        if not connected:
            return False

        # Run all tests
        test_results = {}

        logger.info("Testing MCP endpoints...")

        test_results['initialize'] = await client.test_initialize()
        test_results['ping'] = await client.test_ping()
        test_results['tools/list'] = await client.test_list_tools()
        test_results['prompts/list'] = await client.test_list_prompts()
        test_results['resources/list'] = await client.test_list_resources()

        # Summary
        passed = sum(test_results.values())
        total = len(test_results)

        logger.info(f"📊 MCP Endpoint Test Results: {passed}/{total} tests passed")

        for endpoint, result in test_results.items():
            status = "✅ PASS" if result else "❌ FAIL"
            logger.info(f"  {status} {endpoint}")

        success_rate = passed / total * 100
        logger.info(f"📈 Success rate: {success_rate:.1f}%")

        # Check if we meet the ≥99% success rate requirement
        meets_requirement = success_rate >= 99.0
        requirement_status = "✅ MEETS" if meets_requirement else "❌ FAILS"
        logger.info(f"{requirement_status} requirement (≥99% success rate)")

        return meets_requirement

    except Exception as e:
        logger.error(f"Testing failed: {e}")
        return False
    finally:
        await client.disconnect()

        # Stop server
        if server_task:
            server_task.cancel()
            try:
                await server_task
            except asyncio.CancelledError:
                pass

if __name__ == "__main__":
    async def main():
        success = await test_all_endpoints()

        if success:
            logger.info("🎉 All MCP endpoint tests passed!")
        else:
            logger.error("❌ Some MCP endpoint tests failed")

    asyncio.run(main())