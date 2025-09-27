Getting Started Guide
=====================

This guide explains how to bootstrap the documentation toolchain and validate the generated artifacts.

Prerequisites
-------------
- Python 3.10 or newer with the project requirements installed.
- Node.js 18+ for optimal client-side diagram rendering.
- Graphviz (optional) when exporting diagrams beyond Mermaid.

Quick Start
-----------
#. Install dependencies: ``pip install -r requirements.txt``.
#. From the repository root run ``python docs/generate_docs.py build`` to synthesize the documentation.
#. Serve the site locally with ``python docs/generate_docs.py serve`` and open http://localhost:8000/docs in a browser.

Automated Coverage
------------------
The generator scanned **7** Python modules across the configured packages. Missing docstrings are flagged in the API reference so teams can iteratively enrich narratives.
