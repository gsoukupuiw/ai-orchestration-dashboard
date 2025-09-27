Security Best Practices
=======================

Threat Modeling
---------------
- Harden agent sandboxes to prevent prompt injection from escalating privileges.
- Rotate machine-to-machine credentials via HashiCorp Vault or Azure Entra Agent ID integrations.
- Audit MCP interactions; persist request and response traces for 180 days.

Secure Documentation Practices
------------------------------
- Redact secrets in docstrings; reference secret identifiers instead of literal keys.
- Annotate trust boundaries within architecture diagrams using Mermaid comments.
- Enable ``todo_include_todos`` in Sphinx only for internal builds to avoid leaking TODO items externally.
