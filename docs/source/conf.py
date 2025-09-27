"""
Module: conf.py
Purpose: Configure the Sphinx documentation build pipeline for the AI Orchestration repository, enforce documentation standards, and expose project metadata for downstream automation.
Responsibilities: Define Sphinx extensions, build paths, theme settings, cross-references, diagram renderers, and autodocumentation options required by the automated documentation generator.
Key Dependencies: Relies on Sphinx 7.4.0 or later, sphinx_rtd_theme, sphinxcontrib-mermaid, sphinxcontrib.rst2pdf, and standard library modules (pathlib, datetime, importlib.metadata).
Interfaces: Consumed by Sphinx via the conf.py import contract when running sphinx-build targets for HTML, PDF, and auxiliary outputs; exports configuration variables such as extensions, html_theme, napoleon settings, and mermaid parameters.
Invariants: Paths resolve relative to the docs/source directory; all extensions listed must be importable at runtime; the build must remain deterministic across platforms by avoiding environment-specific configuration.
Assumptions: The repository is located two levels above this file, optional components (mermaid, rst2pdf) are installed per requirements, and the documentation generator script will ensure missing directories are created before invoking Sphinx.
Known Limitations: No custom event hooks are registered; additional Sphinx extensions must be appended manually; mermaid rendering requires node-compatible environment for client-side diagrams.
"""

from __future__ import annotations

import importlib.metadata
import os
from datetime import datetime
from pathlib import Path

# -- Path setup -----------------------------------------------------------------

this_file = Path(__file__).resolve()
project_root = (this_file.parents[2]).resolve()
os.environ.setdefault("SPHINX_APIDOC_OPTIONS", "members,undoc-members,show-inheritance")

import sys  # noqa: E402  pylint: disable=wrong-import-position

sys.path.insert(0, str(project_root))

# -- Project information ---------------------------------------------------------

project = "AI Orchestration"
try:
    version = importlib.metadata.version("langgraph")
except importlib.metadata.PackageNotFoundError:
    version = "0.0.dev"
release = version
copyright = f"{datetime.utcnow():%Y}, AI Orchestration Team"
author = "AI Orchestration Engineering"

# -- General configuration -------------------------------------------------------

extensions = [
    "sphinx.ext.autodoc",
    "sphinx.ext.autosummary",
    "sphinx.ext.coverage",
    "sphinx.ext.doctest",
    "sphinx.ext.duration",
    "sphinx.ext.graphviz",
    "sphinx.ext.ifconfig",
    "sphinx.ext.intersphinx",
    "sphinx.ext.napoleon",
    "sphinx.ext.todo",
    "sphinx.ext.viewcode",
    "sphinxcontrib.mermaid",
    "rst2pdf.pdfbuilder",
]

templates_path = ["_templates"]
exclude_patterns = [
    "_build",
    "Thumbs.db",
    ".DS_Store",
    "**/tests/*",
    "**/node_modules/*",
]

language = "en"

# -- Options for HTML output -----------------------------------------------------

html_theme = "sphinx_rtd_theme"
html_static_path = ["_static"]
html_title = f"{project} Documentation"
html_baseurl = "/docs/"
html_theme_options = {
    "collapse_navigation": False,
    "style_external_links": True,
    "navigation_depth": 4,
}

# -- Autodoc and Napoleon settings ----------------------------------------------

autodoc_default_options = {
    "members": True,
    "undoc-members": True,
    "private-members": False,
    "show-inheritance": True,
    "inherited-members": True,
}
autodoc_member_order = "bysource"
autosummary_generate = True
napoleon_google_docstring = True
napoleon_numpy_docstring = False
napoleon_include_init_with_doc = True
napoleon_use_param = True
napoleon_use_ivar = True

# -- Mermaid diagram settings ----------------------------------------------------

mermaid_version = "10.9.0"
mermaid_init_js = "{}"

# -- Intersphinx mappings --------------------------------------------------------

intersphinx_mapping = {
    "python": ("https://docs.python.org/3", {}),
    "sphinx": ("https://www.sphinx-doc.org/en/master", {}),
}

# -- PDF builder settings --------------------------------------------------------

pdf_documents = [
    ("index", "AI-Orchestration", "AI Orchestration Documentation", author),
]
pdf_stylesheets = ["sphinx", "kerning"]

# -- Additional configuration ----------------------------------------------------

todo_include_todos = True
numfig = True
smartquotes = False
