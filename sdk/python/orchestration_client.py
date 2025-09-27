"""
Module: orchestration_client
Purpose: Provide a production-grade Python SDK for interacting with the AI orchestration platform.
Responsibilities: Expose typed sync and async clients that authenticate, retry, stream, and hydrate responses into domain models.
Key Dependencies: httpx for HTTP transport, pydantic for data modeling, asyncio for async orchestration, and logging for observability.
Interfaces: AsyncOrchestrationClient and OrchestrationClient public classes with execute_task, search_knowledge, execute_sandbox, get_metrics, and stream_logs APIs.
Invariants: Requests are authenticated with a bearer token, retries never exceed the configured maximum, and responses are validated before being returned to callers.
Assumptions: The orchestration API follows documented REST endpoints and returns JSON compatible with the defined models; the caller sets AI_ORCHESTRATION_TOKEN when not providing a token explicitly.
Known Limitations: The client does not yet expose administrative endpoints, and streaming retries are limited to connection establishment rather than mid-stream recovery.
"""
from __future__ import annotations

import asyncio
import logging
import os
import time
from collections.abc import AsyncIterator
from enum import Enum
from types import TracebackType
from typing import Any, Dict, List, Optional, cast

import httpx
from pydantic import BaseModel, ConfigDict, Field

__all__ = [
    "AIOrchestrationError",
    "AuthenticationError",
    "RequestError",
    "StreamingError",
    "TaskComplexity",
    "TaskStatus",
    "SearchMethod",
    "TaskRequest",
    "TaskResult",
    "SearchRequest",
    "SearchResult",
    "SandboxRequest",
    "SandboxResult",
    "SystemMetrics",
    "RetryConfig",
    "AsyncOrchestrationClient",
    "OrchestrationClient",
]


class AIOrchestrationError(RuntimeError):
    """Base exception for SDK-specific failures."""


class AuthenticationError(AIOrchestrationError):
    """Raised when authentication details are missing or rejected."""


class RequestError(AIOrchestrationError):
    """Raised when an HTTP request fails after exhausting retries."""


class StreamingError(AIOrchestrationError):
    """Raised when a streaming operation encounters transport failures."""


class TaskComplexity(str, Enum):
    """Enumerates supported complexity levels for task execution."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class TaskStatus(str, Enum):
    """Represents lifecycle states for orchestration tasks."""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class SearchMethod(str, Enum):
    """Enumerates retrieval techniques supported by the knowledge search API."""

    AUTO = "auto"
    VECTOR = "vector"
    KEYWORD = "keyword"
    GRAPH = "graph"


class _APIModel(BaseModel):
    """Base Pydantic model enabling shared configuration for SDK schemas."""

    model_config = ConfigDict(extra="ignore", populate_by_name=True)


class TaskRequest(_APIModel):
    """Describes the payload required to execute an orchestration task."""

    prompt: str = Field(..., description="Natural language instructions for the task.")
    complexity: TaskComplexity = Field(..., description="Desired complexity level guiding the orchestration plan.")
    task_type: str = Field(..., description="Domain-specific label that selects the orchestration template.")


class TaskResult(_APIModel):
    """Represents the final state and outputs of an executed task."""

    task_id: str = Field(..., description="Server-assigned unique identifier for the task.")
    status: TaskStatus = Field(..., description="Terminal status for the task execution.")
    output: Optional[str] = Field(None, description="Primary result payload returned by the orchestration engine.")
    traceback: Optional[str] = Field(None, description="Diagnostic trace when the task fails.")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Arbitrary metadata produced by the orchestrator.")


class SearchRequest(_APIModel):
    """Payload describing a knowledge base search operation."""

    query: str = Field(..., description="Search expression supplied by the caller.")
    top_k: int = Field(..., ge=1, le=50, description="Maximum number of results requested.")
    methods: List[SearchMethod] = Field(..., min_length=1, description="Retrieval strategies to combine for the query.")


class SearchResult(_APIModel):
    """Structured representation of a single knowledge base hit."""

    document_id: str = Field(..., description="Unique identifier of the source document.")
    snippet: str = Field(..., description="Excerpt that satisfied the search query.")
    score: float = Field(..., ge=0.0, description="Relevance score assigned to the match.")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional attributes describing the result.")


class SandboxRequest(_APIModel):
    """Payload describing a sandbox code execution request."""

    code: str = Field(..., description="Source code to execute inside the sandbox.")
    language: str = Field(..., description="Programming language identifier recognizable by the sandbox.")
    timeout: Optional[int] = Field(None, ge=1, le=300, description="Maximum execution duration in seconds.")


class SandboxResult(_APIModel):
    """Summarizes the output of a sandboxed code execution."""

    sandbox_id: str = Field(..., description="Identifier of the sandbox execution instance.")
    stdout: str = Field(..., description="Captured standard output from the sandbox run.")
    stderr: str = Field(..., description="Captured standard error from the sandbox run.")
    exit_code: int = Field(..., description="Numeric exit code produced by the sandbox process.")
    duration_ms: int = Field(..., ge=0, description="Measured runtime duration in milliseconds.")


class SystemMetrics(_APIModel):
    """Aggregated platform metrics intended for monitoring and dashboards."""

    uptime_seconds: float = Field(..., ge=0.0, description="Total uptime reported by the orchestrator.")
    active_tasks: int = Field(..., ge=0, description="Number of tasks currently running.")
    average_latency_ms: float = Field(..., ge=0.0, description="Average end-to-end task latency in milliseconds.")
    token_usage_today: int = Field(..., ge=0, description="Sum of tokens processed in the current UTC day.")


class RetryConfig(_APIModel):
    """Configures exponential backoff retry semantics for client operations."""

    max_attempts: int = Field(3, ge=1, le=10, description="Maximum number of attempts per request.")
    initial_backoff: float = Field(0.5, ge=0.0, description="Initial delay before the first retry in seconds.")
    max_backoff: float = Field(10.0, ge=0.1, description="Upper bound for backoff delays in seconds.")
    multiplier: float = Field(2.0, ge=1.0, description="Factor applied to the delay after each attempt.")

    def compute_delay(self, attempt: int) -> float:
        """Calculate the delay for a given retry attempt using exponential backoff."""

        delay = self.initial_backoff * (self.multiplier ** max(attempt - 1, 0))
        return min(delay, self.max_backoff)


class _BaseClient:
    """Implements concerns shared across sync and async client variants."""

    _DEFAULT_BASE_URL = "http://localhost:8080"

    def __init__(
        self,
        *,
        base_url: Optional[str] = None,
        token: Optional[str] = None,
        timeout: float = 60.0,
        retry_config: Optional[RetryConfig] = None,
        logger: Optional[logging.Logger] = None,
    ) -> None:
        """Capture configuration shared by both sync and async clients."""

        self._base_url = base_url or self._DEFAULT_BASE_URL
        env_token = os.getenv("AI_ORCHESTRATION_TOKEN")
        self._token = token or env_token
        if not self._token:
            raise AuthenticationError(
                "AI orchestration token is required. Set AI_ORCHESTRATION_TOKEN or pass a token explicitly."
            )

        self._timeout = timeout
        self._retry_config = retry_config or RetryConfig(
            max_attempts=3,
            initial_backoff=0.5,
            max_backoff=10.0,
            multiplier=2.0,
        )
        self._logger = logger or logging.getLogger(self.__class__.__name__)
        self._logger.debug("Initialized client configuration", extra={"base_url": self._base_url})

    def _headers(self) -> Dict[str, str]:
        """Return headers shared by all outgoing requests."""

        return {
            "Authorization": f"Bearer {self._token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

    def _log_attempt(self, *, method: str, url: str, attempt: int) -> None:
        """Emit a structured log for retry attempts."""

        self._logger.warning(
            "Retrying request",
            extra={"method": method, "url": url, "attempt": attempt},
        )

    def _log_failure(self, *, method: str, url: str, error: Exception) -> None:
        """Emit a structured log entry for terminal failures."""

        self._logger.error(
            "Request failed after retries",
            extra={"method": method, "url": url, "error": repr(error)},
        )


class AsyncOrchestrationClient(_BaseClient):
    """Asyncio-native client for orchestrating AI workloads via the REST API."""

    def __init__(
        self,
        *,
        base_url: Optional[str] = None,
        token: Optional[str] = None,
        timeout: float = 60.0,
        retry_config: Optional[RetryConfig] = None,
        logger: Optional[logging.Logger] = None,
        client: Optional[httpx.AsyncClient] = None,
    ) -> None:
        """Set up the async client with optional dependency injection for testing."""

        super().__init__(
            base_url=base_url,
            token=token,
            timeout=timeout,
            retry_config=retry_config,
            logger=logger,
        )
        self._client: Optional[httpx.AsyncClient] = client
        self._owns_client: bool = client is None

    async def __aenter__(self) -> "AsyncOrchestrationClient":
        """Create the underlying HTTP client when entering the async context manager."""

        await self._ensure_client()
        return self

    async def __aexit__(
        self,
        exc_type: Optional[type[BaseException]],
        exc: Optional[BaseException],
        tb: Optional[TracebackType],
    ) -> None:
        """Ensure that resources are released when the async context exits."""

        await self.aclose()

    async def aclose(self) -> None:
        """Close the managed AsyncClient if this instance owns it."""

        if self._client and self._owns_client:
            await self._client.aclose()
            self._client = None

    async def execute_task(self, prompt: str, complexity: TaskComplexity, task_type: str) -> TaskResult:
        """Submit a task execution request to the orchestrator and return its result."""

        payload = TaskRequest(prompt=prompt, complexity=complexity, task_type=task_type)
        response_json = await self._request_json_async("POST", "/api/tasks/execute", json=payload.model_dump())
        return TaskResult.model_validate(response_json)

    async def search_knowledge(
        self,
        query: str,
        top_k: int,
        methods: List[SearchMethod],
    ) -> List[SearchResult]:
        """Query the knowledge base and return structured search results."""

        payload = SearchRequest(query=query, top_k=top_k, methods=methods)
        response_json = await self._request_json_async(
            "POST",
            "/api/knowledge/search",
            json=payload.model_dump(mode="json"),
        )
        results = response_json.get("results", [])
        return [SearchResult.model_validate(item) for item in results]

    async def execute_sandbox(self, code: str, language: str, timeout: Optional[int] = None) -> SandboxResult:
        """Run code inside the managed sandbox service and return the execution summary."""

        payload = SandboxRequest(code=code, language=language, timeout=timeout)
        response_json = await self._request_json_async(
            "POST",
            "/api/sandboxes/execute",
            json=payload.model_dump(mode="json"),
        )
        return SandboxResult.model_validate(response_json)

    async def get_metrics(self) -> SystemMetrics:
        """Fetch real-time system metrics that describe orchestration health."""

        response_json = await self._request_json_async("GET", "/api/metrics")
        return SystemMetrics.model_validate(response_json)

    async def stream_logs(self, task_id: str) -> AsyncIterator[str]:
        """Stream live log lines for a long-running task using server-sent events."""

        await self._ensure_client()
        client = self._client
        if client is None:  # pragma: no cover - defensive guard for mypy
            raise RequestError("Async HTTP client is not available.")
        url = f"/api/tasks/{task_id}/logs/stream"
        attempt = 0
        while attempt < self._retry_config.max_attempts:
            attempt += 1
            try:
                # Stream endpoints can take time to establish; using context manager keeps
                # socket lifetime tied to response scope and guarantees closure on exit.
                async with client.stream(
                    "GET",
                    url,
                    headers=self._headers(),
                    timeout=self._timeout,
                ) as response:
                    response.raise_for_status()
                    async for line in response.aiter_lines():
                        if line:
                            yield line
                    return
            except (httpx.HTTPError, httpx.HTTPStatusError) as error:
                if attempt >= self._retry_config.max_attempts:
                    self._log_failure(method="GET", url=url, error=error)
                    raise StreamingError("Streaming failed after retries.") from error
                self._log_attempt(method="GET", url=url, attempt=attempt)
                await asyncio.sleep(self._retry_config.compute_delay(attempt))

    async def _request_json_async(
        self,
        method: str,
        path: str,
        *,
        json: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Issue an HTTP request and return the decoded JSON payload."""

        response = await self._request_with_retries_async(method, path, json=json)
        try:
            data = response.json()
        except ValueError as error:  # pragma: no cover - defensive branch
            raise RequestError("Response did not contain valid JSON.") from error
        if not isinstance(data, dict):
            raise RequestError("Expected JSON object from service response.")
        return cast(Dict[str, Any], data)

    async def _request_with_retries_async(
        self,
        method: str,
        path: str,
        *,
        json: Optional[Dict[str, Any]] = None,
    ) -> httpx.Response:
        """Execute an HTTP request with exponential backoff retries."""

        await self._ensure_client()
        client = self._client
        if client is None:  # pragma: no cover - defensive guard for mypy
            raise RequestError("Async HTTP client is not available.")
        url = path
        for attempt in range(1, self._retry_config.max_attempts + 1):
            try:
                # Deferred import of json payload ensures each retry reconstructs the body.
                response = await client.request(
                    method,
                    url,
                    headers=self._headers(),
                    json=json,
                    timeout=self._timeout,
                )
                response.raise_for_status()
                return response
            except (httpx.HTTPStatusError, httpx.TransportError) as error:
                if attempt >= self._retry_config.max_attempts:
                    self._log_failure(method=method, url=url, error=error)
                    raise RequestError("Request failed after maximum retries.") from error
                self._log_attempt(method=method, url=url, attempt=attempt)
                await asyncio.sleep(self._retry_config.compute_delay(attempt + 1))
        raise RequestError("Request failed without performing any attempts.")  # pragma: no cover

    async def _ensure_client(self) -> None:
        """Instantiate the AsyncClient if this wrapper owns it."""

        if self._client is None:
            self._client = httpx.AsyncClient(base_url=self._base_url)


class OrchestrationClient(_BaseClient):
    """Synchronous counterpart of the orchestration client for blocking workflows."""

    def __init__(
        self,
        *,
        base_url: Optional[str] = None,
        token: Optional[str] = None,
        timeout: float = 60.0,
        retry_config: Optional[RetryConfig] = None,
        logger: Optional[logging.Logger] = None,
        client: Optional[httpx.Client] = None,
    ) -> None:
        """Configure the sync client while allowing HTTP client injection for tests."""

        super().__init__(
            base_url=base_url,
            token=token,
            timeout=timeout,
            retry_config=retry_config,
            logger=logger,
        )
        self._client: Optional[httpx.Client] = client
        self._owns_client: bool = client is None

    def __enter__(self) -> "OrchestrationClient":
        """Create the underlying HTTP client for use within a context manager."""

        self._ensure_client()
        return self

    def __exit__(
        self,
        exc_type: Optional[type[BaseException]],
        exc: Optional[BaseException],
        tb: Optional[TracebackType],
    ) -> None:
        """Release owned resources when leaving the context manager."""

        self.close()

    def close(self) -> None:
        """Close the managed Client to free sockets and TCP connections."""

        if self._client and self._owns_client:
            self._client.close()
            self._client = None

    def execute_task(self, prompt: str, complexity: TaskComplexity, task_type: str) -> TaskResult:
        """Synchronously execute a task and return its structured result."""

        payload = TaskRequest(prompt=prompt, complexity=complexity, task_type=task_type)
        response_json = self._request_json_sync("POST", "/api/tasks/execute", json=payload.model_dump())
        return TaskResult.model_validate(response_json)

    def search_knowledge(
        self,
        query: str,
        top_k: int,
        methods: List[SearchMethod],
    ) -> List[SearchResult]:
        """Synchronously query the knowledge base and return search results."""

        payload = SearchRequest(query=query, top_k=top_k, methods=methods)
        response_json = self._request_json_sync(
            "POST",
            "/api/knowledge/search",
            json=payload.model_dump(mode="json"),
        )
        results = response_json.get("results", [])
        return [SearchResult.model_validate(item) for item in results]

    def execute_sandbox(self, code: str, language: str, timeout: Optional[int] = None) -> SandboxResult:
        """Execute code in the sandbox environment and return the outcome."""

        payload = SandboxRequest(code=code, language=language, timeout=timeout)
        response_json = self._request_json_sync(
            "POST",
            "/api/sandboxes/execute",
            json=payload.model_dump(mode="json"),
        )
        return SandboxResult.model_validate(response_json)

    def get_metrics(self) -> SystemMetrics:
        """Synchronously retrieve orchestration metrics."""

        response_json = self._request_json_sync("GET", "/api/metrics")
        return SystemMetrics.model_validate(response_json)

    def _request_json_sync(
        self,
        method: str,
        path: str,
        *,
        json: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Issue a blocking HTTP request and parse the JSON response."""

        response = self._request_with_retries_sync(method, path, json=json)
        try:
            data = response.json()
        except ValueError as error:  # pragma: no cover - defensive branch
            raise RequestError("Response did not contain valid JSON.") from error
        if not isinstance(data, dict):
            raise RequestError("Expected JSON object from service response.")
        return cast(Dict[str, Any], data)

    def _request_with_retries_sync(
        self,
        method: str,
        path: str,
        *,
        json: Optional[Dict[str, Any]] = None,
    ) -> httpx.Response:
        """Execute a blocking HTTP request with exponential backoff retries."""

        self._ensure_client()
        client = self._client
        if client is None:  # pragma: no cover - defensive guard for mypy
            raise RequestError("HTTP client is not available.")
        url = path
        for attempt in range(1, self._retry_config.max_attempts + 1):
            try:
                # httpx client handles connection pooling; we simply reissue the request
                # according to the configured backoff contract.
                response = client.request(
                    method,
                    url,
                    headers=self._headers(),
                    json=json,
                    timeout=self._timeout,
                )
                response.raise_for_status()
                return response
            except (httpx.HTTPStatusError, httpx.TransportError) as error:
                if attempt >= self._retry_config.max_attempts:
                    self._log_failure(method=method, url=url, error=error)
                    raise RequestError("Request failed after maximum retries.") from error
                self._log_attempt(method=method, url=url, attempt=attempt)
                time.sleep(self._retry_config.compute_delay(attempt + 1))
        raise RequestError("Request failed without performing any attempts.")  # pragma: no cover

    def _ensure_client(self) -> None:
        """Instantiate the Client if this wrapper owns it."""

        if self._client is None:
            self._client = httpx.Client(base_url=self._base_url)


def configure_default_logging(level: int = logging.INFO) -> None:
    """Configure a basic logging handler suitable for quick-start scripts."""

    logging.basicConfig(level=level, format="%(asctime)s %(name)s %(levelname)s %(message)s")
