"""
Module: generate_docs.py
Purpose: Automate the end-to-end documentation build pipeline for the AI Orchestration project, including source analysis, artifact generation, and local delivery.
Responsibilities: Discover Python and JavaScript source files, extract docstrings and JSDoc blocks, synthesize UML diagrams, render required documentation sections, execute Sphinx builds for HTML and PDF targets, and expose a local HTTP endpoint for interactive browsing.
Key Dependencies: Relies on Python 3.10+, Sphinx 7.4+, sphinxcontrib-mermaid, sphinxcontrib-rst2pdf, pylint (pyreverse), and the standard library (argparse, ast, dataclasses, http.server, logging, pathlib, re, subprocess, textwrap).
Interfaces: Provides a command line tool with actions (build, serve, clean) invoked via `python generate_docs.py <command>`; integrates with Sphinx through the sphinx-apidoc and sphinx-build command interfaces.
Invariants: Source discovery is restricted to the repository directories declared in SOURCE_DIRECTORIES; generated files remain confined to the docs/ tree; all outputs are reproducible when invoked with identical sources and environment.
Assumptions: Sphinx extensions listed in docs/source/conf.py are installed, Graphviz-compatible rendering is available for Mermaid diagrams in browsers, and file system permissions allow creation of the docs/build and docs/source subdirectories.
Known Limitations: Does not execute user code while parsing (uses AST-based inspection); JSDoc extraction is heuristic and may miss unconventional comment styles; PDF rendering depends on rst2pdf and may defer to LaTeX if unavailable.
"""

from __future__ import annotations

# pyright: reportShadowedImports=false

import argparse
import ast
import http.server
import logging
import os
import re
import shutil
import sys
import textwrap
from dataclasses import dataclass, field
from pathlib import Path
from typing import Sequence


def _empty_str_list() -> list[str]:
    """Return a new typed empty list of strings."""

    return []


def _empty_class_doc_list() -> list["ClassDoc"]:
    """Return a new typed empty list of ClassDoc instances."""

    return []


def _empty_function_doc_list() -> list["FunctionDoc"]:
    """Return a new typed empty list of FunctionDoc instances."""

    return []


def _empty_module_doc_list() -> list["ModuleDoc"]:
    """Return a new typed empty list of ModuleDoc containers."""

    return []


def _empty_jsdoc_entry_list() -> list["JSDocEntry"]:
    """Return a new typed empty list of JSDocEntry objects."""

    return []

# -- Data structures -------------------------------------------------------------

@dataclass(slots=True)
class FunctionDoc:
    """Structured documentation elements for a standalone function."""

    name: str
    summary: str


@dataclass(slots=True)
class ClassDoc:
    """Metadata captured for a Python class definition."""

    name: str
    summary: str
    bases: list[str] = field(default_factory=_empty_str_list)
    methods: list[str] = field(default_factory=_empty_str_list)


@dataclass(slots=True)
class ModuleDoc:
    """Container for parsed module content used across documentation sections."""

    name: str
    file_path: Path
    summary: str
    classes: list[ClassDoc] = field(default_factory=_empty_class_doc_list)
    functions: list[FunctionDoc] = field(default_factory=_empty_function_doc_list)


@dataclass(slots=True)
class JSDocEntry:
    """Represents a parsed JSDoc block tied to a JavaScript symbol."""

    symbol: str
    signature: str
    description: str


# -- Constants ------------------------------------------------------------------

REPO_ROOT = Path(__file__).resolve().parents[1]
DOCS_ROOT = REPO_ROOT / "docs"
SOURCE_ROOT = DOCS_ROOT / "source"
BUILD_ROOT = DOCS_ROOT / "build"
HTML_BUILD = BUILD_ROOT / "html"
PDF_BUILD = BUILD_ROOT / "pdf"
API_REFERENCE_DIR = SOURCE_ROOT / "api_reference"
JS_REFERENCE_FILE = SOURCE_ROOT / "js_reference.rst"
MANDATORY_PAGES = {
    "getting_started.rst": "Getting Started Guide",
    "architecture_overview.rst": "Architecture Overview",
    "configuration_guide.rst": "Configuration Guide",
    "security_best_practices.rst": "Security Best Practices",
    "troubleshooting.rst": "Troubleshooting Guide",
    "performance_tuning.rst": "Performance Tuning Guide",
}
SOURCE_DIRECTORIES = [
    REPO_ROOT / "agents",
    REPO_ROOT / "orchestrator",
    REPO_ROOT / "knowledge_base",
    REPO_ROOT / "mcp_servers",
    REPO_ROOT / "integrations",
    REPO_ROOT / "sdk",
    REPO_ROOT / "monitoring",
    REPO_ROOT / "scripts",
]
MERMAID_DIAGRAM_FILE = SOURCE_ROOT / "_static" / "class_diagram.mermaid"
INDEX_FILE = SOURCE_ROOT / "index.rst"

JS_DOC_PATTERN = re.compile(
    r"/\*\*(?P<block>.*?)\*/\s*(?P<signature>(?:async\s+)?(?:function\s+[^(]+\([^)]*\)|class\s+\w+|const\s+\w+\s*=\s*\([^)]*\)\s*=>))",
    re.DOTALL,
)
RE_WHITESPACE = re.compile(r"\s+")


# -- Utility functions ----------------------------------------------------------


def configure_logging(verbose: bool) -> None:
    """Configure application-wide logging verbosity."""

    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(level=level, format="%(levelname)s | %(message)s")


def safe_mkdir(path: Path) -> None:
    """Create a directory if it does not already exist."""

    if not path.exists():
        logging.debug("Creating directory %s", path)
        path.mkdir(parents=True, exist_ok=True)


def read_text(path: Path) -> str:
    """Read file content safely as UTF-8."""

    return path.read_text(encoding="utf-8")


def write_text(path: Path, content: str) -> None:
    """Write UTF-8 text to a file, ensuring parent directories exist."""

    safe_mkdir(path.parent)
    path.write_text(content, encoding="utf-8")
    logging.debug("Wrote file %s", path)


def sanitize_mermaid_identifier(identifier: str) -> str:
    """Convert a Python qualified name into a Mermaid-safe token."""

    return re.sub(r"[^0-9A-Za-z_]", "_", identifier)


def shorten(text: str, width: int = 120) -> str:
    """Return a shortened single-line summary."""

    return textwrap.shorten(" ".join(text.split()), width=width, placeholder="...") if text else ""


# -- Source analysis ------------------------------------------------------------


def collect_python_modules() -> list[ModuleDoc]:
    """Traverse SOURCE_DIRECTORIES and parse Python modules into structured docs."""

    modules = _empty_module_doc_list()
    for base_dir in SOURCE_DIRECTORIES:
        if not base_dir.exists():
            logging.debug("Skipping missing source directory: %s", base_dir)
            continue
        for file_path in base_dir.rglob("*.py"):
            if file_path.name.startswith("__pycache__") or "__pycache__" in file_path.parts:
                continue
            try:
                source = read_text(file_path)
            except OSError as err:
                logging.warning("Failed to read %s: %s", file_path, err)
                continue

            module_name = module_name_from_path(file_path)
            module_doc = parse_python_module(module_name, file_path, source)
            modules.append(module_doc)
    logging.info("Discovered %d Python modules", len(modules))
    modules.sort(key=lambda item: item.name)
    return modules


def module_name_from_path(file_path: Path) -> str:
    """Convert a file path into a dotted module path."""

    rel_path = file_path.relative_to(REPO_ROOT)
    return ".".join(rel_path.with_suffix("").parts)


def parse_python_module(name: str, file_path: Path, source: str) -> ModuleDoc:
    """Parse Python source into ModuleDoc using AST without executing code."""

    module_node = ast.parse(source, filename=str(file_path))
    summary = shorten(ast.get_docstring(module_node) or "")
    class_docs = _empty_class_doc_list()
    function_docs = _empty_function_doc_list()

    for node in module_node.body:
        if isinstance(node, ast.ClassDef):
            class_docs.append(parse_class(node))
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            function_docs.append(parse_function(node))

    return ModuleDoc(name=name, file_path=file_path, summary=summary, classes=class_docs, functions=function_docs)


def parse_class(node: ast.ClassDef) -> ClassDoc:
    summary = shorten(ast.get_docstring(node) or "")
    bases = [getattr(base, "id", getattr(base, "attr", "object")) for base in node.bases]
    methods = _empty_str_list()
    for child in node.body:
        if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
            methods.append(child.name)
    return ClassDoc(name=node.name, summary=summary, bases=bases, methods=methods)


def parse_function(node: ast.AST) -> FunctionDoc:
    summary = shorten(ast.get_docstring(node) or "")
    return FunctionDoc(name=getattr(node, "name", "anonymous"), summary=summary)


def collect_js_docs() -> list[JSDocEntry]:
    """Parse JavaScript files for JSDoc comments."""

    entries = _empty_jsdoc_entry_list()
    js_dirs = [path for path in SOURCE_DIRECTORIES if path.suffix in {".js", ""}]
    for base_dir in js_dirs:
        if not base_dir.exists():
            continue
        for file_path in base_dir.rglob("*.js"):
            try:
                content = read_text(file_path)
            except OSError as err:
                logging.warning("Failed to read %s: %s", file_path, err)
                continue
            for match in JS_DOC_PATTERN.finditer(content):
                block = clean_js_block(match.group("block"))
                signature = RE_WHITESPACE.sub(" ", match.group("signature").strip())
                symbol = derive_symbol_name(signature)
                entries.append(JSDocEntry(symbol=symbol, signature=signature, description=block))
    logging.info("Discovered %d JSDoc entries", len(entries))
    return entries


def clean_js_block(block: str) -> str:
    """Normalize a JSDoc comment block by removing leading stars and excess whitespace."""

    lines = [line.strip(" *") for line in block.strip().splitlines()]
    cleaned = "\n".join(line for line in lines if line)
    return cleaned


def derive_symbol_name(signature: str) -> str:
    """Infer a symbol name from a JavaScript signature string."""

    parts = signature.replace("(", " ").replace("=", " ").split()
    return parts[1] if len(parts) > 1 else signature[:30]


# -- Diagram generation ---------------------------------------------------------


def render_class_diagram(modules: Sequence[ModuleDoc]) -> str:
    """Generate a Mermaid class diagram from module metadata."""

    lines: list[str] = ["classDiagram"]
    for module in modules:
        module_prefix = sanitize_mermaid_identifier(module.name)
        for cls in module.classes:
            class_name = f"{module_prefix}_{cls.name}"
            lines.append(f"    class {class_name} {{")
            summary = cls.summary or "No summary provided."
            lines.append(f"        %% {shorten(summary, 80)}")
            for method in cls.methods[:10]:
                lines.append(f"        +{method}()")
            lines.append("    }")
            for base in cls.bases:
                lines.append(f"    {sanitize_mermaid_identifier(base)} <|-- {class_name}")
    if len(lines) == 1:
        lines.append("    class Placeholder {\n        <<empty>> No classes discovered\n    }")
    return "\n".join(lines)


# -- Content generation ---------------------------------------------------------


def build_index_page() -> None:
    """Render the root index.rst with required table of contents."""

    toc_entries = [Path(name).stem for name in MANDATORY_PAGES]
    toc_entries.extend(["api_reference/index", "js_reference"])
    lines = [
        "AI Orchestration Documentation",
        "==============================",
        "",
        "Welcome to the comprehensive technical documentation generated from the AI Orchestration codebase.",
        "",
        ".. toctree::",
        "   :maxdepth: 2",
        "   :caption: Contents",
        "",
    ]
    lines.extend(f"   {entry}" for entry in toc_entries)
    lines.append("")
    write_text(INDEX_FILE, "\n".join(lines))


def build_python_summary_table(modules: Sequence[ModuleDoc]) -> str:
    """Create an rst list-table summarizing Python modules."""

    if not modules:
        return "No Python modules were discovered in the configured source directories."
    lines: list[str] = [".. list-table:: Python Modules", "   :header-rows: 1", "", "   * - Module", "     - Summary"]
    for module in modules:
        summary = module.summary or "No module docstring found."
        lines.append(f"   * - ``{module.name}``")
        lines.append(f"     - {summary}")
    return "\n".join(lines) + "\n"


def build_js_summary_table(entries: Sequence[JSDocEntry]) -> str:
    """Create an rst list-table summarizing JavaScript documentation."""

    if not entries:
        return "No JavaScript JSDoc comments were detected."
    lines: list[str] = [".. list-table:: JavaScript APIs", "   :header-rows: 1", "", "   * - Symbol", "     - Description"]
    for entry in entries:
        summary = shorten(entry.description, 100) or "No description provided."
        lines.append(f"   * - ``{entry.symbol}``")
        lines.append(f"     - {summary}")
    return "\n".join(lines)


def render_getting_started(modules: Sequence[ModuleDoc]) -> str:
    """Compose the Getting Started guide content."""

    title = MANDATORY_PAGES["getting_started.rst"]
    lines = [
        title,
        "=" * len(title),
        "",
        "This guide explains how to bootstrap the documentation toolchain and validate the generated artifacts.",
        "",
        "Prerequisites",
        "-------------",
        "- Python 3.10 or newer with the project requirements installed.",
        "- Node.js 18+ for optimal client-side diagram rendering.",
        "- Graphviz (optional) when exporting diagrams beyond Mermaid.",
        "",
        "Quick Start",
        "-----------",
        "#. Install dependencies: ``pip install -r requirements.txt``.",
        "#. From the repository root run ``python docs/generate_docs.py build`` to synthesize the documentation.",
        "#. Serve the site locally with ``python docs/generate_docs.py serve`` and open http://localhost:8000/docs in a browser.",
        "",
        "Automated Coverage",
        "------------------",
        f"The generator scanned **{len(modules)}** Python modules across the configured packages. Missing docstrings are flagged in the API reference so teams can iteratively enrich narratives.",
        "",
    ]
    return "\n".join(lines).strip() + "\n"


def render_architecture_overview(modules: Sequence[ModuleDoc]) -> str:
    """Compose the architecture overview page, embedding UML diagrams."""

    diagram_text = render_class_diagram(modules)
    write_text(MERMAID_DIAGRAM_FILE, diagram_text)
    title = MANDATORY_PAGES["architecture_overview.rst"]
    table = build_python_summary_table(modules).rstrip()
    lines = [
        title,
        "=" * len(title),
        "",
        "System Perspective",
        "------------------",
        "The AI Orchestration platform is organized into modular domains (agents, orchestration, knowledge, monitoring) that collaborate through the Model Context Protocol and shared storage abstractions.",
        "",
        "High-Level Component Diagram",
        "----------------------------",
        "",
        ".. mermaid:: _static/class_diagram.mermaid",
        "   :caption: UML class relationships extracted from the codebase",
        "",
        "Module Summaries",
        "----------------",
        "",
    ]
    lines.extend(table.splitlines())
    lines.append("")
    return "\n".join(lines).strip() + "\n"


def render_configuration_guide() -> str:
    """Generate the configuration guide scaffold."""

    title = MANDATORY_PAGES["configuration_guide.rst"]
    lines = [
        title,
        "=" * len(title),
        "",
        "Configuration Sources",
        "---------------------",
        "- ``config/`` consolidates runtime profiles for agents, MCP servers, and LiteLLM.",
        "- Environment variables defined in ``.env.template`` are consumed by orchestrator services.",
        "- ``sandboxes/`` retains container isolation manifests for secure execution.",
        "",
        "Customizing Builds",
        "------------------",
        "- Update ``docs/source/conf.py`` to register additional Sphinx extensions or theme overrides.",
        "- Extend ``docs/generate_docs.py`` SOURCE_DIRECTORIES to incorporate new services.",
        "- Provide OpenAPI specifications in ``config/openapi`` to integrate interactive REST references.",
        "",
    ]
    return "\n".join(lines).strip() + "\n"


def render_security_best_practices() -> str:
    """Construct the security guidance page."""

    title = MANDATORY_PAGES["security_best_practices.rst"]
    lines = [
        title,
        "=" * len(title),
        "",
        "Threat Modeling",
        "---------------",
        "- Harden agent sandboxes to prevent prompt injection from escalating privileges.",
        "- Rotate machine-to-machine credentials via HashiCorp Vault or Azure Entra Agent ID integrations.",
        "- Audit MCP interactions; persist request and response traces for 180 days.",
        "",
        "Secure Documentation Practices",
        "------------------------------",
        "- Redact secrets in docstrings; reference secret identifiers instead of literal keys.",
        "- Annotate trust boundaries within architecture diagrams using Mermaid comments.",
        "- Enable ``todo_include_todos`` in Sphinx only for internal builds to avoid leaking TODO items externally.",
        "",
    ]
    return "\n".join(lines).strip() + "\n"


def render_troubleshooting(entries: Sequence[JSDocEntry]) -> str:
    """Assemble the troubleshooting page."""

    title = MANDATORY_PAGES["troubleshooting.rst"]
    js_status = f"Detected entries: {len(entries)}" if entries else "No entries detected; add JSDoc blocks to expose JS APIs."
    lines = [
        title,
        "=" * len(title),
        "",
        "Common Issues",
        "-------------",
        "- **Missing Dependencies**: Ensure ``pip install -r requirements.txt`` includes Sphinx extras (mermaid, rst2pdf).",
        f"- **Broken JavaScript Parsing**: Verify JSDoc comments start with ``/**`` and directly precede function declarations. {js_status}",
        "- **PDF Build Failures**: Install ``rst2pdf`` or a LaTeX distribution (MiKTeX on Windows).",
        "",
        "Escalation Paths",
        "----------------",
        "- Review ``docs/build/html/`` logs for warning markers.",
        "- Rerun the generator with ``--verbose`` to surface stack traces.",
        "- File issues in ``tests/security_audit.md`` for compliance regressions.",
        "",
    ]
    return "\n".join(lines).strip() + "\n"


def render_performance_tuning(modules: Sequence[ModuleDoc]) -> str:
    """Craft the performance tuning guide."""

    title = MANDATORY_PAGES["performance_tuning.rst"]
    lines = [
        title,
        "=" * len(title),
        "",
        "Build Optimization",
        "------------------",
        "- Enable incremental builds with ``sphinx-build -a -E`` only during full refresh cycles to avoid unnecessary parsing.",
        "- Cache UML intermediate artifacts in ``docs/build/uml`` if rendering costs grow.",
        "- Use the ``--jobs`` flag for ``sphinx-build`` to parallelize documentation generation on multicore hosts.",
        "",
        "Runtime Profiling",
        "-----------------",
        "- Instrument API doc generation to flag modules lacking docstrings; address highest call-volume modules first.",
        "- Inspect ``tests/performance_results.json`` to correlate orchestration latency with documentation drift.",
        "",
    ]
    return "\n".join(lines).strip() + "\n"


def render_js_reference(entries: Sequence[JSDocEntry]) -> str:
    """Produce the JavaScript API reference page."""

    header = "JavaScript API Reference"
    lines = [header, "=" * len(header), ""]
    if not entries:
        lines.append("No JSDoc annotations were discovered in the configured JavaScript sources.")
    else:
        for entry in entries:
            lines.append(entry.symbol)
            lines.append("-" * len(entry.symbol))
            lines.append(f"Signature:: {entry.signature}")
            lines.append("")
            lines.append(textwrap.indent(entry.description, "   "))
            lines.append("")
    return "\n".join(lines).strip() + "\n"


# -- Sphinx orchestration -------------------------------------------------------


def ensure_structure() -> None:
    """Create base directory layout and placeholder templates."""

    for path in [DOCS_ROOT, SOURCE_ROOT, BUILD_ROOT, HTML_BUILD, PDF_BUILD, SOURCE_ROOT / "_static", SOURCE_ROOT / "_templates", API_REFERENCE_DIR]:
        safe_mkdir(path)
    build_index_page()


def generate_content(modules: Sequence[ModuleDoc], entries: Sequence[JSDocEntry]) -> None:
    """Write all required section files to the docs/source directory."""

    write_text(SOURCE_ROOT / "getting_started.rst", render_getting_started(modules))
    write_text(SOURCE_ROOT / "architecture_overview.rst", render_architecture_overview(modules))
    write_text(SOURCE_ROOT / "configuration_guide.rst", render_configuration_guide())
    write_text(SOURCE_ROOT / "security_best_practices.rst", render_security_best_practices())
    write_text(SOURCE_ROOT / "troubleshooting.rst", render_troubleshooting(entries))
    write_text(SOURCE_ROOT / "performance_tuning.rst", render_performance_tuning(modules))
    write_text(JS_REFERENCE_FILE, render_js_reference(entries))


def generate_api_reference(modules: Sequence[ModuleDoc]) -> None:
    """Invoke sphinx-apidoc to build the API reference scaffolding."""

    if not modules:
        logging.warning("No Python modules found; skipping sphinx-apidoc generation.")
        return
    from sphinx.ext import apidoc

    args = [
        "-o",
        str(API_REFERENCE_DIR),
        "--force",
        "--module-first",
        "--separate",
        str(REPO_ROOT),
    ]
    logging.debug("Running sphinx-apidoc with args: %s", args)
    apidoc.main(args)

    valid_modules = {module.name for module in modules}
    for rst in API_REFERENCE_DIR.glob("*.rst"):
        if rst.stem in {"index", "modules", "sdk"}:
            continue
        if rst.stem in valid_modules:
            continue
        if any(name.startswith(f"{rst.stem}.") for name in valid_modules):
            continue
        rst.unlink(missing_ok=True)

    prune_duplicate_automodule_blocks(modules)
    write_sdk_package_summaries(modules)
    add_noindex_to_modules(["sdk.python.orchestration_client"])
    write_api_index()


def write_api_index() -> None:
    """Create an index.rst inside api_reference to expose generated modules."""

    pages = sorted(
        rst.stem
        for rst in API_REFERENCE_DIR.glob("*.rst")
        if rst.stem not in {"index", "sdk"}
    )
    lines = [
    "API Reference",
    "=============",
        "",
        ".. toctree::",
        "   :maxdepth: 2",
        "",
    ]
    lines.extend(f"   {page}" for page in pages)
    lines.append("")
    write_text(API_REFERENCE_DIR / "index.rst", "\n".join(lines))


def write_sdk_package_summaries(modules: Sequence[ModuleDoc]) -> None:
    """Rewrite select SDK package RST files to avoid duplicate autodoc outputs."""

    packages = {
        "sdk": "The root ``sdk`` package primarily re-exports the concrete client implementations.",
        "sdk.python": "The ``sdk.python`` package exposes the Python client. Child modules are documented individually to avoid duplicate anchors.",
    }

    for package, description in packages.items():
        rst_path = API_REFERENCE_DIR / f"{package}.rst"
        if not rst_path.exists():
            continue

        children = _collect_child_docs(package, modules)
        lines = [
            f"{package} package",
            "=" * (len(package) + 8),
            "",
            ".. note::",
            f"   {description}",
            "",
        ]

        if children:
            lines.extend([
                ".. toctree::",
                "   :maxdepth: 2",
                "",
            ])
            lines.extend(f"   {child}" for child in children)
            lines.append("")

        write_text(rst_path, "\n".join(lines))


def _collect_child_docs(package: str, modules: Sequence[ModuleDoc]) -> list[str]:
    prefix = f"{package}."
    children = _empty_str_list()

    for module in modules:
        name = module.name
        if not name.startswith(prefix):
            continue

        remainder = name[len(prefix) :]
        if remainder in {"__init__", "_version"}:
            continue

        child = package
        if remainder:
            child = f"{package}.{remainder.split('.', 1)[0]}"

        rst_path = API_REFERENCE_DIR / f"{child}.rst"
        if rst_path.exists() and child not in children:
            children.append(child)

    children.sort()
    return children


def add_noindex_to_modules(module_names: Sequence[str]) -> None:
    """Inject :noindex: into selected automodule directives."""

    for module_name in module_names:
        rst_path = API_REFERENCE_DIR / f"{module_name}.rst"
        if not rst_path.exists():
            continue

        lines = rst_path.read_text(encoding="utf-8").splitlines()
        modified = False
        for index, line in enumerate(lines):
            if line.strip().startswith(".. automodule::"):
                # Look ahead for existing :noindex:
                insertion_point = index + 1
                while insertion_point < len(lines) and lines[insertion_point].startswith("   :"):
                    if lines[insertion_point].strip() == ":noindex:":
                        modified = False
                        break
                    insertion_point += 1
                else:
                    lines.insert(insertion_point, "   :noindex:")
                    modified = True
                break

        if modified:
            write_text(rst_path, "\n".join(lines) + "\n")


def prune_duplicate_automodule_blocks(modules: Sequence[ModuleDoc]) -> None:
    """Remove automodule blocks for packages that simply re-export submodules."""

    module_names = {module.name for module in modules}
    packages_with_submodules = {
        name
        for name in module_names
        if any(other.startswith(f"{name}.") for other in module_names)
    }
    pattern_cache: dict[str, re.Pattern[str]] = {}
    for candidate in API_REFERENCE_DIR.glob("*.rst"):
        content = read_text(candidate)
        match = re.search(r"\.\. automodule::\s+([\w\.]+)", content)
        if not match:
            continue
        module_name = match.group(1)
        if module_name not in packages_with_submodules:
            continue
        pattern = pattern_cache.get(module_name)
        if pattern is None:
            pattern = re.compile(rf"\n?\.\. automodule::\s+{re.escape(module_name)}\n(?:[ \t].*\n)*", re.MULTILINE)
            pattern_cache[module_name] = pattern
        new_content = pattern.sub("\n", content, count=1).strip() + "\n"
        if new_content != content:
            write_text(candidate, new_content)


def build_sphinx(builder: str, output_dir: Path, *, warning_is_error: bool = True) -> None:
    """Execute sphinx-build for the specified builder."""

    from sphinx.cmd.build import build_main

    args = [
        "-b",
        builder,
        str(SOURCE_ROOT),
        str(output_dir),
    ]
    if warning_is_error:
        args.insert(0, "-W")
        args.insert(1, "--keep-going")
    logging.debug("Invoking sphinx-build with args: %s", args)
    status = build_main(args)
    if status != 0:
        raise RuntimeError(f"sphinx-build exited with status {status} for builder {builder}")


def build_documentation(modules: Sequence[ModuleDoc], entries: Sequence[JSDocEntry]) -> None:
    """Generate all documentation artifacts (HTML + PDF)."""

    ensure_structure()
    generate_content(modules, entries)
    generate_api_reference(modules)
    build_sphinx("html", HTML_BUILD)
    try:
        build_sphinx("pdf", PDF_BUILD, warning_is_error=False)
    except Exception as err:  # pylint: disable=broad-except
        logging.warning("PDF build failed: %s", err)


# -- Serving --------------------------------------------------------------------


class DocsRequestHandler(http.server.SimpleHTTPRequestHandler):
    """HTTP handler that maps /docs requests to the generated HTML directory."""

    def translate_path(self, path: str) -> str:  # noqa: D401
        if path.startswith("/docs"):
            relative = path[len("/docs") :].lstrip("/")
        else:
            relative = path.lstrip("/")
        if not relative or relative.endswith("/"):
            relative = os.path.join(relative, "index.html")
        resolved = (HTML_BUILD / relative).resolve()
        return str(resolved)

    def log_message(self, format: str, *args: object) -> None:  # noqa: D401  # pylint: disable=redefined-builtin
        logging.info("HTTP %s", format % args)


def serve_docs(port: int, open_browser: bool) -> None:
    """Start an HTTP server exposing the documentation at /docs."""

    if not HTML_BUILD.exists():
        raise FileNotFoundError("HTML documentation not found. Run the build command first.")

    server = http.server.ThreadingHTTPServer(("", port), DocsRequestHandler)
    logging.info("Serving documentation at http://localhost:%s/docs", port)

    if open_browser:
        import webbrowser

        webbrowser.open(f"http://localhost:{port}/docs", new=2)

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        logging.info("Shutting down documentation server.")
    finally:
        server.server_close()


# -- Cleanup --------------------------------------------------------------------


def clean() -> None:
    """Remove generated build artifacts."""

    if BUILD_ROOT.exists():
        shutil.rmtree(BUILD_ROOT)
        logging.info("Removed build directory %s", BUILD_ROOT)
    for artifact in [API_REFERENCE_DIR, MERMAID_DIAGRAM_FILE, JS_REFERENCE_FILE]:
        if artifact.is_dir():
            shutil.rmtree(artifact)
        elif artifact.exists():
            artifact.unlink()
        logging.debug("Removed artifact %s", artifact)


# -- CLI ------------------------------------------------------------------------


def parse_args(argv: Sequence[str]) -> argparse.Namespace:
    """Parse command line arguments."""

    parser = argparse.ArgumentParser(description="Automated documentation generator for AI Orchestration.")
    parser.add_argument("command", choices=["build", "serve", "clean"], help="Action to perform.")
    parser.add_argument("--port", type=int, default=8000, help="Port for the serve command (default: 8000).")
    parser.add_argument("--open-browser", action="store_true", help="Open the default browser after starting the server.")
    parser.add_argument("--verbose", action="store_true", help="Enable verbose logging output.")
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    """Program entry point."""

    args = parse_args(argv or sys.argv[1:])
    configure_logging(args.verbose)

    if args.command == "clean":
        clean()
        return 0

    modules = collect_python_modules()
    js_entries = collect_js_docs()

    if args.command == "build":
        build_documentation(modules, js_entries)
        logging.info("Documentation build completed. HTML output: %s", HTML_BUILD)
        return 0

    if args.command == "serve":
        # Ensure docs exist; build on demand if missing.
        if not HTML_BUILD.exists():
            logging.info("HTML documentation not found; building before serving...")
            build_documentation(modules, js_entries)
        serve_docs(args.port, args.open_browser)
        return 0

    logging.error("Unknown command: %s", args.command)
    return 1


if __name__ == "__main__":
    sys.exit(main())
