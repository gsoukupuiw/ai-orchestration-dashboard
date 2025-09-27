Troubleshooting Guide
=====================

Common Issues
-------------
- **Missing Dependencies**: Ensure ``pip install -r requirements.txt`` includes Sphinx extras (mermaid, rst2pdf).
- **Broken JavaScript Parsing**: Verify JSDoc comments start with ``/**`` and directly precede function declarations. Detected entries: 1
- **PDF Build Failures**: Install ``rst2pdf`` or a LaTeX distribution (MiKTeX on Windows).

Escalation Paths
----------------
- Review ``docs/build/html/`` logs for warning markers.
- Rerun the generator with ``--verbose`` to surface stack traces.
- File issues in ``tests/security_audit.md`` for compliance regressions.
