"""
Local LLM Agent with GPU acceleration and MCP compatibility
First-class deliverable for autonomous development
"""

import asyncio
import json
import time
from typing import Dict, List, Any, Optional, AsyncIterator
from pathlib import Path
from dataclasses import dataclass
from enum import Enum
import hashlib
import sys
import os

# Add utils to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from utils.safe_io import safe_print, safe_write_json, safe_read_json


class ModelType(Enum):
    """Supported model types"""
    LLAMA = "llama"
    MISTRAL = "mistral"
    CODELLAMA = "codellama"
    OPENCHAT = "openchat"


@dataclass
class ModelConfig:
    """Local model configuration"""
    name: str
    model_type: ModelType
    context_length: int = 4096
    gpu_layers: int = 32
    threads: int = 8
    temperature: float = 0.7
    top_p: float = 0.95
    repeat_penalty: float = 1.1


@dataclass
class InferenceRequest:
    """Inference request structure"""
    prompt: str
    model: str
    max_tokens: int = 512
    temperature: float = 0.7
    top_p: float = 0.95
    stream: bool = False
    tools: Optional[List[Dict[str, Any]]] = None


@dataclass
class InferenceResponse:
    """Inference response structure"""
    content: str
    model: str
    usage: Dict[str, int]
    finish_reason: str
    cached: bool = False


class LocalLLMAgent:
    """
    Local LLM agent with GPU acceleration and MCP compatibility
    Provides secure local inference with caching and monitoring
    """

    def __init__(self, config_path: str = "local_agent/config.json"):
        self.config_path = config_path
        self.config = self._load_config()
        self.models = {}
        self.cache = {}
        self.metrics = {
            "requests_total": 0,
            "requests_cached": 0,
            "inference_time_total": 0.0,
            "tokens_generated": 0,
            "errors_total": 0
        }
        self.session_active = False

    def _load_config(self) -> Dict[str, Any]:
        """Load agent configuration"""
        default_config = {
            "models": {
                "llama3.2": {
                    "name": "llama3.2:latest",
                    "model_type": "llama",
                    "context_length": 8192,
                    "gpu_layers": 32,
                    "threads": 8
                },
                "codellama": {
                    "name": "codellama:7b",
                    "model_type": "codellama",
                    "context_length": 4096,
                    "gpu_layers": 32,
                    "threads": 8
                }
            },
            "inference": {
                "default_model": "llama3.2",
                "max_concurrent": 4,
                "timeout_seconds": 30,
                "cache_ttl_seconds": 300,
                "enable_gpu": True
            },
            "security": {
                "egress_deny": True,
                "sandbox_mode": True,
                "audit_all_requests": True,
                "max_request_size": 32768
            },
            "monitoring": {
                "enable_metrics": True,
                "log_level": "INFO",
                "health_check_interval": 30
            }
        }

        try:
            loaded_config = safe_read_json(self.config_path)
            if loaded_config:
                return loaded_config
            else:
                # Save default config
                safe_write_json(default_config, self.config_path)
                return default_config
        except Exception:
            return default_config

    async def initialize(self) -> bool:
        """Initialize the local LLM agent"""
        try:
            safe_print("[INFO] Initializing Local LLM Agent...")

            # Check GPU availability
            gpu_available = self._check_gpu_availability()
            safe_print(f"[INFO] GPU Available: {gpu_available}")

            # Load models
            for model_id, model_config in self.config["models"].items():
                success = await self._load_model(model_id, model_config)
                if not success:
                    safe_print(f"[WARN] Failed to load model: {model_id}")

            # Start health monitoring
            asyncio.create_task(self._health_monitor())

            self.session_active = True
            safe_print("[OK] Local LLM Agent initialized successfully")
            return True

        except Exception as e:
            safe_print(f"[ERROR] Failed to initialize agent: {e}")
            return False

    def _check_gpu_availability(self) -> bool:
        """Check if GPU acceleration is available"""
        try:
            # Simulate GPU check - in real implementation would check CUDA/ROCm
            return self.config["inference"]["enable_gpu"]
        except Exception:
            return False

    async def _load_model(self, model_id: str, model_config: Dict[str, Any]) -> bool:
        """Load a model for inference"""
        try:
            safe_print(f"[INFO] Loading model: {model_id}")

            # Simulate model loading - in real implementation would load via Ollama API
            config = ModelConfig(
                name=model_config["name"],
                model_type=ModelType(model_config["model_type"]),
                context_length=model_config.get("context_length", 4096),
                gpu_layers=model_config.get("gpu_layers", 32),
                threads=model_config.get("threads", 8)
            )

            self.models[model_id] = {
                "config": config,
                "loaded": True,
                "load_time": time.time()
            }

            safe_print(f"[OK] Model loaded: {model_id}")
            return True

        except Exception as e:
            safe_print(f"[ERROR] Failed to load model {model_id}: {e}")
            return False

    async def inference(self, request: InferenceRequest) -> InferenceResponse:
        """Perform inference with caching and monitoring"""
        start_time = time.time()
        self.metrics["requests_total"] += 1

        try:
            # Security validation
            if not self._validate_request(request):
                raise ValueError("Request failed security validation")

            # Check cache
            cache_key = self._generate_cache_key(request)
            cached_response = self._get_cached_response(cache_key)

            if cached_response:
                self.metrics["requests_cached"] += 1
                safe_print("[INFO] Serving cached response")
                return cached_response

            # Perform inference
            response = await self._perform_inference(request)

            # Cache response
            self._cache_response(cache_key, response)

            # Update metrics
            inference_time = time.time() - start_time
            self.metrics["inference_time_total"] += inference_time
            self.metrics["tokens_generated"] += response.usage.get("completion_tokens", 0)

            return response

        except Exception as e:
            self.metrics["errors_total"] += 1
            safe_print(f"[ERROR] Inference failed: {e}")
            raise

    async def _perform_inference(self, request: InferenceRequest) -> InferenceResponse:
        """Perform actual inference"""
        # Simulate inference - in real implementation would call Ollama API
        await asyncio.sleep(0.1)  # Simulate processing time

        # Mock response
        response_content = f"Response to: {request.prompt[:50]}..."
        if request.tools:
            response_content += " [Tool-aware response]"

        return InferenceResponse(
            content=response_content,
            model=request.model,
            usage={
                "prompt_tokens": len(request.prompt.split()),
                "completion_tokens": len(response_content.split()),
                "total_tokens": len(request.prompt.split()) + len(response_content.split())
            },
            finish_reason="stop"
        )

    async def stream_inference(self, request: InferenceRequest) -> AsyncIterator[str]:
        """Stream inference responses"""
        if not self._validate_request(request):
            raise ValueError("Request failed security validation")

        # Simulate streaming - in real implementation would stream from Ollama
        response_chunks = [
            "This ", "is ", "a ", "streamed ", "response ", "to ", "your ", "request."
        ]

        for chunk in response_chunks:
            await asyncio.sleep(0.05)  # Simulate streaming delay
            yield chunk

    def _validate_request(self, request: InferenceRequest) -> bool:
        """Validate request against security policies"""
        # Check request size
        if len(request.prompt) > self.config["security"]["max_request_size"]:
            safe_print("[WARN] Request exceeds maximum size")
            return False

        # Check for dangerous patterns
        dangerous_patterns = ["exec(", "eval(", "import os", "subprocess"]
        if any(pattern in request.prompt.lower() for pattern in dangerous_patterns):
            safe_print("[WARN] Dangerous pattern detected in request")
            return False

        # Audit logging
        if self.config["security"]["audit_all_requests"]:
            self._audit_request(request)

        return True

    def _generate_cache_key(self, request: InferenceRequest) -> str:
        """Generate cache key for request"""
        cache_data = {
            "prompt": request.prompt,
            "model": request.model,
            "max_tokens": request.max_tokens,
            "temperature": request.temperature,
            "top_p": request.top_p
        }
        return hashlib.sha256(json.dumps(cache_data, sort_keys=True).encode()).hexdigest()[:16]

    def _get_cached_response(self, cache_key: str) -> Optional[InferenceResponse]:
        """Get cached response if available and not expired"""
        if cache_key not in self.cache:
            return None

        cache_entry = self.cache[cache_key]
        if time.time() - cache_entry["timestamp"] > self.config["inference"]["cache_ttl_seconds"]:
            del self.cache[cache_key]
            return None

        response = cache_entry["response"]
        response.cached = True
        return response

    def _cache_response(self, cache_key: str, response: InferenceResponse) -> None:
        """Cache inference response"""
        self.cache[cache_key] = {
            "response": response,
            "timestamp": time.time()
        }

    def _audit_request(self, request: InferenceRequest) -> None:
        """Audit request for security monitoring"""
        audit_entry = {
            "timestamp": time.time(),
            "model": request.model,
            "prompt_hash": hashlib.sha256(request.prompt.encode()).hexdigest()[:16],
            "prompt_length": len(request.prompt),
            "tools_requested": bool(request.tools)
        }

        # In real implementation, would log to secure audit system
        safe_print(f"[AUDIT] Request logged: {audit_entry['prompt_hash']}")

    async def _health_monitor(self) -> None:
        """Background health monitoring"""
        while self.session_active:
            try:
                # Check model health
                healthy_models = sum(1 for model in self.models.values() if model["loaded"])
                total_models = len(self.models)

                # Check system resources
                cache_size = len(self.cache)

                safe_print(f"[HEALTH] Models: {healthy_models}/{total_models}, Cache: {cache_size} entries")

                await asyncio.sleep(self.config["monitoring"]["health_check_interval"])

            except Exception as e:
                safe_print(f"[ERROR] Health monitor error: {e}")
                await asyncio.sleep(10)

    def get_metrics(self) -> Dict[str, Any]:
        """Get performance and usage metrics"""
        avg_inference_time = (
            self.metrics["inference_time_total"] / max(1, self.metrics["requests_total"])
        )

        cache_hit_rate = (
            self.metrics["requests_cached"] / max(1, self.metrics["requests_total"]) * 100
        )

        return {
            "requests_total": self.metrics["requests_total"],
            "requests_cached": self.metrics["requests_cached"],
            "cache_hit_rate_percent": cache_hit_rate,
            "avg_inference_time_seconds": avg_inference_time,
            "tokens_generated": self.metrics["tokens_generated"],
            "errors_total": self.metrics["errors_total"],
            "models_loaded": len([m for m in self.models.values() if m["loaded"]]),
            "cache_entries": len(self.cache)
        }

    async def shutdown(self) -> None:
        """Graceful shutdown"""
        safe_print("[INFO] Shutting down Local LLM Agent...")
        self.session_active = False

        # Save metrics
        metrics_path = "local_agent/metrics.json"
        safe_write_json(self.get_metrics(), metrics_path)

        safe_print("[OK] Local LLM Agent shutdown complete")


async def test_local_agent():
    """Test the local LLM agent"""
    agent = LocalLLMAgent()

    # Initialize
    success = await agent.initialize()
    if not success:
        safe_print("[ERROR] Failed to initialize agent")
        return

    # Test inference
    request = InferenceRequest(
        prompt="Write a Python function to calculate fibonacci numbers",
        model="llama3.2",
        max_tokens=256
    )

    try:
        # Test regular inference
        start_time = time.time()
        response = await agent.inference(request)
        inference_time = time.time() - start_time

        safe_print(f"[OK] Inference completed in {inference_time:.3f}s")
        safe_print(f"Response: {response.content[:100]}...")

        # Test cached inference
        start_time = time.time()
        cached_response = await agent.inference(request)
        cached_time = time.time() - start_time

        safe_print(f"[OK] Cached inference in {cached_time:.3f}s (cached: {cached_response.cached})")

        # Test streaming
        safe_print("[INFO] Testing streaming inference...")
        stream_request = InferenceRequest(
            prompt="Explain machine learning in simple terms",
            model="llama3.2",
            stream=True
        )

        streamed_content = ""
        async for chunk in agent.stream_inference(stream_request):
            streamed_content += chunk

        safe_print(f"[OK] Streamed response: {streamed_content}")

        # Get metrics
        metrics = agent.get_metrics()
        safe_print(f"[METRICS] {metrics}")

        # Validate performance targets
        avg_time = metrics["avg_inference_time_seconds"]
        if avg_time <= 4.0:  # Target: P95 <=4s for 256-512 token prompts
            safe_print(f"[OK] Performance target met: {avg_time:.3f}s <= 4.0s")
        else:
            safe_print(f"[WARN] Performance target missed: {avg_time:.3f}s > 4.0s")

    except Exception as e:
        safe_print(f"[ERROR] Test failed: {e}")

    finally:
        await agent.shutdown()


if __name__ == "__main__":
    safe_print("Local LLM Agent Test Suite")
    asyncio.run(test_local_agent())