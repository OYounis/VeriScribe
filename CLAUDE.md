# VeriScribe — SystemVerilog Documentation Generator

## About This Project

VeriScribe is a high-grade, configurable documentation generator for SystemVerilog.
It parses `.sv`/`.svh` files using `pyslang` (the `slang` C++ parser's Python bindings),
extracts Doxygen-style comments, and renders documentation in HTML, PDF, and Markdown —
with WaveDrom waveforms, Mermaid diagrams, Graphviz pinout diagrams, and UML class diagrams.

## Quick Facts

- **Language**: Python 3.11+
- **Parser**: pyslang (Python bindings for slang C++ SystemVerilog parser)
- **CLI framework**: click
- **Config**: pydantic v2 + PyYAML
- **Templates**: Jinja2
- **PDF**: WeasyPrint
- **Diagrams**: graphviz (Python), wavedrom, mermaid-cli
- **Test runner**: pytest
- **Linter**: ruff
- **Type checker**: mypy --strict
- **Package format**: pyproject.toml with hatchling

## Key Directories

```
veriscribe/              # Main Python package
├── cli.py               # Click CLI (build, init, serve, lint, version)
├── config.py            # Pydantic config models + YAML loader
├── engine.py            # Orchestrator pipeline
├── discovery.py         # File glob discovery
├── parser/              # pyslang wrapper, AST visitors, trivia extraction
├── comments/            # Doxygen parser, WaveDrom/Mermaid extraction
├── model/               # Doc model dataclasses, registry, hierarchy
├── diagrams/            # Pinout (graphviz), UML, WaveDrom/Mermaid render
├── renderers/
│   ├── html/            # Jinja2 templates, CSS, JS, search index
│   ├── pdf/             # WeasyPrint renderer + print CSS
│   └── markdown/        # GitHub/GitLab Markdown renderer
├── plugins/             # Plugin hook system
├── static/              # CSS, JS, fonts for HTML output
└── utils/               # Logger, file utils, version
tests/
├── conftest.py
├── test_parser.py
├── test_comments.py
├── test_model.py
├── test_diagrams.py
├── test_renderers.py
├── e2e/
│   └── test_full_pipeline.py
└── fixtures/
    └── sample_design/   # Real SV files for E2E tests
```

## Code Standards

- `from __future__ import annotations` in every file
- Complete type hints on all function signatures — no `Any` unless wrapping untyped externals
- Google-style docstrings on all public functions and classes (Args/Returns/Raises)
- Module-level docstrings on every file
- Use `pathlib.Path` everywhere, never raw strings for paths
- Absolute imports only: `from veriscribe.config import SVDocConfig`
- Pydantic models use `model_config = ConfigDict(strict=True)`
- Line length: 100 characters (ruff)
- Target: Python 3.11+

## Common Commands

```bash
# Development
pip install -e ".[dev]"           # Install in dev mode
pytest tests/ -v                  # Run all tests
pytest tests/ -v --cov=veriscribe # Run with coverage
ruff check veriscribe/            # Lint
ruff format veriscribe/           # Format
mypy veriscribe/ --strict         # Type check

# Using the tool
veriscribe init                   # Generate template veriscribe.yml
veriscribe build                  # Build docs (reads veriscribe.yml)
veriscribe build --format html,pdf --verbose
veriscribe serve --port 8080      # Dev server with hot reload
veriscribe lint                   # Doc coverage report
veriscribe version                # Version + dependency info

# Packaging
python -m build                   # Build wheel + sdist
pip install dist/*.whl            # Test install
```

## Architecture Notes

The build pipeline flows in strict order:
1. **Discovery** → find .sv/.svh files from glob patterns
2. **Parse** → pyslang compilation, AST visitor extracts SymbolInfo trees
3. **Comment extraction** → Doxygen parser + comment-to-AST association
4. **Model building** → merge SymbolInfo + DocComment into typed entities, register in DocRegistry
5. **Diagram generation** → pinout (Graphviz), UML (Mermaid), WaveDrom, Mermaid
6. **Rendering** → HTML (Jinja2), PDF (WeasyPrint from HTML), Markdown

Cross-cutting contracts (if you change these, downstream code breaks):
- `SymbolInfo` (parser → model builder)
- `DocComment` (comment parser → model builder)
- `DocumentedEntity` and subclasses (model → diagrams, renderers)
- `DocRegistry` (model → diagrams, renderers)
- `SVDocConfig` (config → everything)

## Agent Architecture

This project is built with 7 specialized agents (see `.claude/agents/`).
Each agent owns a distinct subsystem. Run them in dependency order:
Agent 0 (Scaffold) → Agents 1+2 (parallel) → Agent 3 → Agent 4 → Agent 5 → Agent 6

## Important Patterns

- **Error tolerance**: Parse/diagram errors log warnings but never crash the build
- **Parallel parsing**: `concurrent.futures.ProcessPoolExecutor` for `--jobs N`
- **Plugin hooks**: Observer pattern in `plugins/hooks.py` — on_config_loaded, on_model_built, on_pre_render, on_post_render
- **Diagram fallback**: If graphviz/wavedrom-cli/mmdc not installed, fall back to client-side JS in HTML
- **Config merging**: YAML file → Pydantic defaults → CLI overrides
