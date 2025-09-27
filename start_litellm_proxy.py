#!/usr/bin/env python3
"""
LiteLLM Proxy Startup and Testing Script
Starts the LiteLLM proxy and validates model routing
"""

import asyncio
import subprocess
import time
import logging
import httpx
import json
from typing import Dict, Any, List

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class LiteLLMTester:
    """Test client for LiteLLM proxy"""

    def __init__(self, proxy_url: str = "http://localhost:4000"):
        self.proxy_url = proxy_url
        self.client = httpx.AsyncClient(timeout=30.0)

    async def test_health(self) -> bool:
        """Test proxy health endpoint"""
        try:
            response = await self.client.get(f"{self.proxy_url}/health")
            if response.status_code == 200:
                logger.info("✅ LiteLLM proxy health check passed")
                return True
            else:
                logger.error(f"Health check failed: {response.status_code}")
                return False
        except Exception as e:
            logger.error(f"Health check failed: {e}")
            return False

    async def test_models_endpoint(self) -> bool:
        """Test models listing endpoint"""
        try:
            response = await self.client.get(f"{self.proxy_url}/v1/models")
            if response.status_code == 200:
                data = response.json()
                models = data.get("data", [])
                logger.info(f"✅ Models endpoint working - {len(models)} models available")

                # Log available models
                for model in models[:5]:  # Show first 5 models
                    logger.info(f"  📄 {model.get('id')}")
                if len(models) > 5:
                    logger.info(f"  ... and {len(models) - 5} more")

                return True
            else:
                logger.error(f"Models endpoint failed: {response.status_code}")
                return False
        except Exception as e:
            logger.error(f"Models endpoint test failed: {e}")
            return False

    async def test_chat_completion(self, model: str = "gpt-3.5-turbo") -> bool:
        """Test chat completion endpoint"""
        try:
            payload = {
                "model": model,
                "messages": [
                    {"role": "user", "content": "Hello, this is a test message. Please respond with 'Test successful'"}
                ],
                "max_tokens": 50,
                "temperature": 0.1
            }

            response = await self.client.post(
                f"{self.proxy_url}/v1/chat/completions",
                json=payload,
                headers={"Content-Type": "application/json"}
            )

            if response.status_code == 200:
                data = response.json()
                content = data.get("choices", [{}])[0].get("message", {}).get("content", "")
                logger.info(f"✅ Chat completion working - Response: {content[:100]}...")
                return True
            else:
                logger.warning(f"Chat completion failed: {response.status_code} - {response.text}")
                return False
        except Exception as e:
            logger.warning(f"Chat completion test failed: {e}")
            return False

    async def close(self):
        """Close HTTP client"""
        await self.client.aclose()

def start_litellm_proxy():
    """Start LiteLLM proxy server"""
    try:
        # Start LiteLLM proxy with our config
        cmd = [
            "litellm",
            "--config", "config/litellm_config.yaml",
            "--host", "0.0.0.0",
            "--port", "4000",
            "--num_workers", "1"
        ]

        logger.info("Starting LiteLLM proxy...")
        logger.info(f"Command: {' '.join(cmd)}")

        # Start in background
        process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            cwd="C:\\AI_Orchestration"
        )

        logger.info(f"LiteLLM proxy started with PID: {process.pid}")
        return process

    except Exception as e:
        logger.error(f"Failed to start LiteLLM proxy: {e}")
        return None

async def wait_for_proxy_ready(max_wait: int = 30):
    """Wait for proxy to be ready"""
    logger.info("Waiting for LiteLLM proxy to start...")

    for i in range(max_wait):
        try:
            async with httpx.AsyncClient() as client:
                response = await client.get("http://localhost:4000/health", timeout=5.0)
                if response.status_code == 200:
                    logger.info(f"✅ LiteLLM proxy ready after {i+1} seconds")
                    return True
        except:
            pass

        await asyncio.sleep(1)

    logger.error(f"❌ LiteLLM proxy not ready after {max_wait} seconds")
    return False

async def test_litellm_proxy():
    """Test LiteLLM proxy functionality"""
    logger.info("🧪 Testing LiteLLM proxy...")

    # Start proxy
    proxy_process = start_litellm_proxy()
    if not proxy_process:
        return False

    try:
        # Wait for proxy to be ready
        ready = await wait_for_proxy_ready()
        if not ready:
            return False

        # Create tester
        tester = LiteLLMTester()

        # Run tests
        test_results = {}

        test_results['health'] = await tester.test_health()
        test_results['models'] = await tester.test_models_endpoint()

        # Only test chat completion if basic endpoints work
        if test_results['health'] and test_results['models']:
            test_results['chat_completion'] = await tester.test_chat_completion()
        else:
            test_results['chat_completion'] = False
            logger.warning("Skipping chat completion test due to failed basic tests")

        await tester.close()

        # Results summary
        passed = sum(test_results.values())
        total = len(test_results)

        logger.info(f"📊 LiteLLM Proxy Test Results: {passed}/{total} tests passed")

        for test_name, result in test_results.items():
            status = "✅ PASS" if result else "❌ FAIL"
            logger.info(f"  {status} {test_name}")

        success_rate = passed / total * 100
        logger.info(f"📈 Success rate: {success_rate:.1f}%")

        # Basic success if health and models work
        basic_success = test_results['health'] and test_results['models']

        if basic_success:
            logger.info("✅ LiteLLM proxy basic functionality confirmed")
        else:
            logger.error("❌ LiteLLM proxy basic functionality failed")

        return basic_success

    except Exception as e:
        logger.error(f"Testing failed: {e}")
        return False
    finally:
        # Stop proxy
        if proxy_process:
            logger.info("Stopping LiteLLM proxy...")
            proxy_process.terminate()
            try:
                proxy_process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proxy_process.kill()

if __name__ == "__main__":
    async def main():
        success = await test_litellm_proxy()

        if success:
            logger.info("🎉 LiteLLM proxy tests passed!")
        else:
            logger.error("❌ LiteLLM proxy tests failed")

    asyncio.run(main())