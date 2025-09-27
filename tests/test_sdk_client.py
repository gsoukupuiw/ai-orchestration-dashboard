"""
Module: tests.test_sdk_client
Purpose: Validate the Python SDK client against mocked orchestration service behaviors covering sync, async, retries, and streaming scenarios.
Responsibilities: Provide deterministic pytest coverage for SDK request serialization, response parsing, retry semantics, streaming, and authentication enforcement.
Key Dependencies: pytest for assertions, httpx MockTransport for request stubbing, and the orchestration_client module under test.
Interfaces: Exposes pytest test functions that simulate API interactions without performing live network calls.
Invariants: Each test isolates environment variables and httpx transports, ensuring no shared mutable state between cases.
Assumptions: The orchestration API adheres to the documented schema and HTTP semantics; streaming endpoints emit newline-delimited text payloads.
Known Limitations: Tests exercise representative scenarios rather than the exhaustive API surface; streaming tests rely on in-memory stubs instead of real sockets.
"""
from __future__ import annotations

import json
from collections import deque
from typing import Deque, Dict

import httpx
import pytest

from sdk.python.orchestration_client import (
    AuthenticationError,
    AsyncOrchestrationClient,
    OrchestrationClient,
    RetryConfig,
    SearchMethod,
    TaskComplexity,
    TaskResult,
)


@pytest.fixture(autouse=True)
def _token_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Ensure every test case has a deterministic bearer token set in the environment."""

    monkeypatch.setenv("AI_ORCHESTRATION_TOKEN", "test-token")


def _build_mock_transport(responses: Dict[str, httpx.Response]) -> httpx.MockTransport:
    """Construct a MockTransport that maps request paths to predefined responses."""

    def handler(request: httpx.Request) -> httpx.Response:
        response = responses.get(request.url.path)
        if response is None:
            return httpx.Response(404, request=request)
        return response

    return httpx.MockTransport(handler)


def test_sync_execute_task_success() -> None:
    """The synchronous client should deserialize task execution responses."""

    transport = _build_mock_transport(
        {
            "/api/tasks/execute": httpx.Response(
                200,
                json={
                    "task_id": "task-123",
                    "status": "completed",
                    "output": "result",
                    "metadata": {"duration_ms": 1200},
                },
            )
        }
    )
    http_client = httpx.Client(base_url="http://test", transport=transport)
    client = OrchestrationClient(token="explicit-token", client=http_client)
    result = client.execute_task("demo", TaskComplexity.LOW, "unit-test")
    assert isinstance(result, TaskResult)
    assert result.task_id == "task-123"
    assert result.metadata["duration_ms"] == 1200
    client.close()


@pytest.mark.asyncio
async def test_async_execute_task_retries(monkeypatch: pytest.MonkeyPatch) -> None:
    """Async client should retry failed requests according to the configured backoff."""

    attempts: Deque[int] = deque()

    def handler(request: httpx.Request) -> httpx.Response:
        attempts.append(1)
        if len(attempts) < 2:
            return httpx.Response(500, request=request)
        return httpx.Response(
            200,
            json={
                "task_id": "task-async",
                "status": "completed",
                "output": "async",
                "metadata": {},
            },
            request=request,
        )

    transport = httpx.MockTransport(handler)
    http_client = httpx.AsyncClient(base_url="http://test", transport=transport)
    retry = RetryConfig(max_attempts=3, initial_backoff=0.0, max_backoff=0.1, multiplier=1.0)
    async with AsyncOrchestrationClient(client=http_client, retry_config=retry) as client:
        result = await client.execute_task("demo", TaskComplexity.MEDIUM, "unit-test")
    assert result.task_id == "task-async"
    assert len(attempts) == 2


def test_sync_search_knowledge_returns_models() -> None:
    """Knowledge search should materialize SearchResult instances for the sync client."""

    transport = _build_mock_transport(
        {
            "/api/knowledge/search": httpx.Response(
                200,
                json={
                    "results": [
                        {
                            "document_id": "doc-1",
                            "snippet": "example",
                            "score": 0.9,
                            "metadata": {"source": "kb"},
                        }
                    ]
                },
            )
        }
    )
    http_client = httpx.Client(base_url="http://test", transport=transport)
    client = OrchestrationClient(client=http_client)
    results = client.search_knowledge("vector", top_k=1, methods=[SearchMethod.AUTO])
    assert len(results) == 1
    assert results[0].document_id == "doc-1"
    client.close()


@pytest.mark.asyncio
async def test_async_stream_logs_yields_lines() -> None:
    """stream_logs should emit each newline-delimited record from the streaming endpoint."""

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/tasks/task-stream/logs/stream":
            return httpx.Response(
                200,
                content=b"line-one\nline-two",
                headers={"Content-Type": "text/plain"},
                request=request,
            )
        return httpx.Response(200, json={}, request=request)

    transport = httpx.MockTransport(handler)
    http_client = httpx.AsyncClient(base_url="http://test", transport=transport)
    lines = []
    async with AsyncOrchestrationClient(client=http_client) as client:
        async for entry in client.stream_logs("task-stream"):
            lines.append(entry)
    assert lines == ["line-one", "line-two"]


def test_missing_token_raises_authentication_error(monkeypatch: pytest.MonkeyPatch) -> None:
    """Constructing a client without a token should raise AuthenticationError."""

    monkeypatch.delenv("AI_ORCHESTRATION_TOKEN", raising=False)
    with pytest.raises(AuthenticationError):
        OrchestrationClient(token=None, client=httpx.Client())


def test_configure_default_logging_runs_without_error() -> None:
    """Logging helper should configure the root logger and be safe to call repeatedly."""

    from sdk.python.orchestration_client import configure_default_logging

    configure_default_logging()
    configure_default_logging()


@pytest.mark.asyncio
async def test_async_execute_sandbox_passes_timeout() -> None:
    """Sandbox execution should respect caller-provided timeout values."""

    payload: Dict[str, Dict[str, object]] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        payload["body"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(
            200,
            json={
                "sandbox_id": "sbx-1",
                "stdout": "ok",
                "stderr": "",
                "exit_code": 0,
                "duration_ms": 100,
            },
            request=request,
        )

    transport = httpx.MockTransport(handler)
    http_client = httpx.AsyncClient(base_url="http://test", transport=transport)
    async with AsyncOrchestrationClient(client=http_client) as client:
        await client.execute_sandbox("print()", "python", timeout=30)
    assert payload["body"]["timeout"] == 30
