# VeriScribe -- SystemVerilog Documentation Generator

A high-grade, configurable documentation generator for SystemVerilog.
VeriScribe parses `.sv`/`.svh` files using `pyslang` (the `slang` C++ parser's
Python bindings), extracts Doxygen-style comments, and renders documentation
in HTML, PDF, and Markdown with embedded diagrams.

## Features

- **Full IEEE 1800-2017 SystemVerilog support** via the slang parser (pyslang)
- **Doxygen-style comment extraction** with `///`, `//!<`, and `/** */` syntax
- **HTML output** with responsive sidebar, dark/light themes, and full-text search
- **PDF output** via WeasyPrint with cover page and table of contents
- **Markdown output** for GitHub/GitLab with YAML front matter
- **WaveDrom timing diagrams** embedded in comments
- **Mermaid diagrams** (sequence, flowchart, state machine)
- **Auto-generated pinout diagrams** using Graphviz
- **Auto-generated UML class diagrams** for class hierarchies
- **Documentation coverage linting** with per-construct-kind reporting
- **Dev server** with file watching and auto-rebuild
- **Plugin system** for custom extensions

## Installation

```bash
pip install veriscribe
```

### Optional dependencies for diagram rendering

```bash
# Graphviz (for pinout diagrams)
# macOS
brew install graphviz
# Ubuntu/Debian
sudo apt-get install graphviz

# Mermaid CLI and WaveDrom CLI (for server-side diagram rendering)
npm install -g @mermaid-js/mermaid-cli wavedrom-cli

# watchdog (for efficient file watching in dev server)
pip install watchdog
```

## Quick Start

```bash
cd my_sv_project
veriscribe init          # Create a template veriscribe.yml
veriscribe build         # Generate documentation
veriscribe serve         # Preview at http://localhost:8080
veriscribe lint          # Check documentation coverage
```

## Comment Syntax

VeriScribe extracts Doxygen-style comments placed before SystemVerilog constructs.

### Basic tags

```systemverilog
/// @brief Short one-line description
/// Full description with **Markdown** support.
///
/// @param[in] clk System clock
/// @param[out] data Output data bus
/// @return The computed value
/// @see other_module
/// @note Implementation detail
/// @warning Important caveat
/// @deprecated Use new_module instead
/// @since 1.2.0
/// @author Jane Doe
/// @version 2.0
```

### Port documentation

```systemverilog
module my_mod (
    /// @port clk System clock (200 MHz)
    input  logic       clk,
    /// @port data_out Output data bus
    output logic [7:0] data_out
);
```

### Inline member comments

```systemverilog
typedef enum logic [1:0] {
    IDLE   = 2'b00, //!< Idle state
    ACTIVE = 2'b01, //!< Active processing
    DONE   = 2'b10  //!< Operation complete
} state_e;
```

### Embedded WaveDrom timing diagrams

```systemverilog
/// @wavedrom
/// {
///   "signal": [
///     {"name": "clk",  "wave": "p...."},
///     {"name": "data", "wave": "x.=.x", "data": ["D0"]}
///   ]
/// }
module my_pipeline (...);
```

### Embedded Mermaid diagrams

```systemverilog
/// @mermaid
/// sequenceDiagram
///     participant M as Master
///     participant S as Slave
///     M->>S: Request
///     S-->>M: Response
/// @endmermaid
interface my_bus_if (...);
```

## Configuration Reference

VeriScribe is configured via a `veriscribe.yml` file. Run `veriscribe init` to
generate a template with all options.

```yaml
project:
  name: "My SoC"
  version: "1.0.0"
  description: "Top-level SoC documentation"
  author: "ASIC Team"
  # logo: "path/to/logo.png"

input:
  sources:
    - "rtl/**/*.sv"
    - "rtl/**/*.svh"
  exclude:
    - "**/tb_*.sv"
  include_paths:
    - "rtl/includes"
  defines:
    SYNTHESIS: "1"
  top_modules:
    - "soc_top"
  file_encoding: "utf-8"

output:
  directory: "./docs/generated"
  formats:
    - html
    - markdown
    # - pdf
  clean_before_build: true

html:
  theme: "default"            # "default" or custom theme name
  syntax_theme: "monokai"     # Pygments theme for code highlighting
  search: true                # Generate search index
  toc_depth: 3                # Table of contents depth (1-6)
  show_source_links: true     # Link back to source file
  show_undocumented: false    # Show constructs without comments
  show_private: false         # Show local/protected members
  collapse_empty_sections: true
  # custom_css: "path/to/custom.css"
  # custom_js: "path/to/custom.js"
  # favicon: "path/to/favicon.ico"
  nav_order:
    - packages
    - modules
    - interfaces
    - classes
    - functions

pdf:
  paper_size: "A4"            # "A4" or "letter"
  margin: "2cm"
  cover_page: true
  toc: true
  font_family: "Noto Sans"

markdown:
  flavor: "github"            # "github", "gitlab", or "standard"
  embed_diagrams: true
  link_style: "relative"      # "relative" or "absolute"
  front_matter: true          # YAML front matter on each page

diagrams:
  pinout:
    enabled: true
    engine: "graphviz"
    style:
      orientation: "LR"       # "LR" (left-right) or "TB" (top-bottom)
      show_widths: true
  uml:
    enabled: true
    engine: "mermaid"
    show_methods: true
    show_properties: true
  wavedrom:
    enabled: true
  mermaid:
    enabled: true

comments:
  style: "doxygen"
  tag_prefix: "@"             # "@" or "\"
  auto_brief: true            # First line is brief if no @brief tag
  warn_undocumented: true
  warn_missing_param: true

plugins:
  paths: []
  enabled: []

logging:
  level: "info"               # "debug", "info", "warning", "error"
  # file: "veriscribe.log"
```

## CLI Reference

### `veriscribe build`

Build documentation from SystemVerilog sources.

```
veriscribe build [OPTIONS]

Options:
  --config PATH    Path to config YAML (default: veriscribe.yml)
  --output PATH    Override output directory
  --format TEXT    Comma-separated output formats (html,pdf,markdown)
  --verbose        Enable debug logging
  --jobs N         Number of parallel parsing workers (default: 1)
```

### `veriscribe init`

Generate a template `veriscribe.yml` in the current directory.

```
veriscribe init
```

### `veriscribe serve`

Launch a development server with file watching and auto-rebuild.

```
veriscribe serve [OPTIONS]

Options:
  --config PATH    Path to config YAML (default: veriscribe.yml)
  --port N         HTTP server port (default: 8080)
```

The server watches for changes to `.sv`, `.svh`, and `.yml` files with a
500ms debounce. If `watchdog` is installed, it uses efficient file system
events; otherwise it falls back to polling.

### `veriscribe lint`

Report documentation coverage with a per-construct-kind breakdown.

```
veriscribe lint [OPTIONS]

Options:
  --config PATH    Path to config YAML (default: veriscribe.yml)
```

Outputs a table showing total and documented counts for each construct kind
(modules, classes, interfaces, etc.) with colour-coded coverage percentages.
Lists up to 20 undocumented entities.

### `veriscribe version`

Print VeriScribe version, Python version, and dependency status.

```
veriscribe version
```

## Development

```bash
# Clone and install in dev mode
git clone https://github.com/your-org/veriscribe.git
cd veriscribe
pip install -e ".[dev]"

# Run tests
pytest tests/ -v

# Run with coverage
pytest tests/ -v --cov=veriscribe

# Lint
ruff check veriscribe/

# Format
ruff format veriscribe/

# Type check
mypy veriscribe/ --strict
```

## Architecture

The build pipeline flows in strict order:

1. **Discovery** -- find `.sv`/`.svh` files from glob patterns
2. **Parse** -- pyslang compilation, AST visitor extracts SymbolInfo trees
3. **Comment extraction** -- Doxygen parser + comment-to-AST association
4. **Model building** -- merge SymbolInfo + DocComment into typed entities
5. **Diagram generation** -- pinout (Graphviz), UML (Mermaid), WaveDrom
6. **Rendering** -- HTML (Jinja2), PDF (WeasyPrint), Markdown

## License

AGPL
