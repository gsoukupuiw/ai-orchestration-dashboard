"""
Module: sdk.__init__
Purpose: Provide namespace initialization for the SDK package hierarchy.
Responsibilities: Expose high-level exports that downstream consumers can import directly from sdk.
Key Dependencies: Relies on the python subpackage for concrete client implementations.
Interfaces: Re-exports AsyncOrchestrationClient and OrchestrationClient for ergonomic imports.
Invariants: Import side effects are limited to symbol exposure; no runtime initialization occurs.
Assumptions: The python subpackage defines the orchestration_client module with the documented APIs.
Known Limitations: Nested packages beyond sdk.python require explicit imports to access specialized utilities.
"""
from importlib import metadata

from sdk.python.orchestration_client import AsyncOrchestrationClient, OrchestrationClient

try:
	__version__ = metadata.version("ai-orchestration-sdk")
except metadata.PackageNotFoundError:  # pragma: no cover - best-effort metadata lookup during local development
	__version__ = "0.0.0"

__all__ = ["AsyncOrchestrationClient", "OrchestrationClient", "__version__"]
