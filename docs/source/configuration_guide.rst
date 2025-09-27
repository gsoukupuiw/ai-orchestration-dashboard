Configuration Guide
===================

Configuration Sources
---------------------
- ``config/`` consolidates runtime profiles for agents, MCP servers, and LiteLLM.
- Environment variables defined in ``.env.template`` are consumed by orchestrator services.
- ``sandboxes/`` retains container isolation manifests for secure execution.

Customizing Builds
------------------
- Update ``docs/source/conf.py`` to register additional Sphinx extensions or theme overrides.
- Extend ``docs/generate_docs.py`` SOURCE_DIRECTORIES to incorporate new services.
- Provide OpenAPI specifications in ``config/openapi`` to integrate interactive REST references.
