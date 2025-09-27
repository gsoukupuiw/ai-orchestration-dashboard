"""
Module: quickstart
Purpose: Demonstrate synchronous and asynchronous usage of the orchestration Python SDK.
Responsibilities: Provide runnable examples covering task execution, knowledge search, sandbox execution, metrics collection, and log streaming workflows.
Key Dependencies: asyncio for async orchestration and the orchestration_client module for SDK access.
Interfaces: Exposes run_sync_example and run_async_example helper functions along with a script entry point.
Invariants: Examples assume the orchestration API is reachable at the configured base URL and the AI_ORCHESTRATION_TOKEN environment variable is defined.
Assumptions: Example responses resemble the documented schemas; placeholder task identifiers should be replaced with real IDs when streaming logs.
Known Limitations: The example does not mock network calls and will fail if the API service is unavailable or misconfigured.
"""
from __future__ import annotations

import asyncio
import logging
from typing import List

from sdk.python.orchestration_client import (
    AsyncOrchestrationClient,
    OrchestrationClient,
    SearchMethod,
    TaskComplexity,
    configure_default_logging,
)

LOGGER = logging.getLogger("sdk.examples")


def run_sync_example() -> None:
    """Run the orchestration workflows using the synchronous client."""

    LOGGER.info("Starting synchronous orchestration example")
    with OrchestrationClient() as client:
        task_result = client.execute_task(
            prompt="Summarize the latest platform metrics",
            complexity=TaskComplexity.MEDIUM,
            task_type="reporting",
        )
        LOGGER.info("Task completed", extra={"status": task_result.status, "task_id": task_result.task_id})

        search_results = client.search_knowledge(
            query="vector database",
            top_k=3,
            methods=[SearchMethod.AUTO],
        )
        LOGGER.info("Knowledge search returned %d results", len(search_results))

        sandbox_result = client.execute_sandbox(
            code="print('sandbox hello world')",
            language="python",
            timeout=5,
        )
        LOGGER.info(
            "Sandbox execution",
            extra={
                "sandbox_id": sandbox_result.sandbox_id,
                "exit_code": sandbox_result.exit_code,
            },
        )

        metrics = client.get_metrics()
        LOGGER.info(
            "System metrics",
            extra={
                "uptime_seconds": metrics.uptime_seconds,
                "active_tasks": metrics.active_tasks,
            },
        )


async def run_async_example(stream_task_id: str, methods: List[SearchMethod]) -> None:
    """Execute orchestration workflows asynchronously, including log streaming."""

    LOGGER.info("Starting asynchronous orchestration example")
    async with AsyncOrchestrationClient() as client:
        task_result = await client.execute_task(
            prompt="Draft test plan for new knowledge ingestion pipeline",
            complexity=TaskComplexity.HIGH,
            task_type="planning",
        )
        LOGGER.info("Async task completed", extra={"status": task_result.status, "task_id": task_result.task_id})

        search_results = await client.search_knowledge(
            query="graph rag implementation",
            top_k=5,
            methods=methods,
        )
        LOGGER.info("Async search returned %d results", len(search_results))

        sandbox_result = await client.execute_sandbox(
            code="import math\nprint(math.sqrt(144))",
            language="python",
            timeout=5,
        )
        LOGGER.info(
            "Async sandbox execution",
            extra={
                "sandbox_id": sandbox_result.sandbox_id,
                "exit_code": sandbox_result.exit_code,
            },
        )

        metrics = await client.get_metrics()
        LOGGER.info(
            "Async system metrics",
            extra={
                "uptime_seconds": metrics.uptime_seconds,
                "active_tasks": metrics.active_tasks,
            },
        )

        LOGGER.info("Streaming logs for task %s", stream_task_id)
        async for line in client.stream_logs(stream_task_id):
            LOGGER.info("log", extra={"line": line})


def main() -> None:
    """Entrypoint for manually running the example module."""

    configure_default_logging()
    run_sync_example()

    # Replace this placeholder with a real task identifier to stream logs from the platform.
    placeholder_task_id = "replace-with-task-id"
    asyncio.run(
        run_async_example(
            stream_task_id=placeholder_task_id,
            methods=[SearchMethod.AUTO, SearchMethod.VECTOR],
        )
    )


if __name__ == "__main__":
    main()
