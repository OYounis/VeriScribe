"""Click CLI application for VeriScribe."""

from __future__ import annotations

import http.server
import os
import shutil
import sys
import threading
import time
from pathlib import Path
from typing import Any

import click
from rich.console import Console
from rich.table import Table

from veriscribe.config import VeriScribeConfig, load_config, merge_cli_overrides
from veriscribe.engine import VeriScribeEngine
from veriscribe.utils.version import get_version

console = Console()

_DEFAULT_CONFIG = "veriscribe.yml"

_TEMPLATE_YAML = """\
# VeriScribe Configuration
# See documentation for full reference.

project:
  name: "My Project"
  version: "0.1.0"
  description: "SystemVerilog documentation"
  author: ""
  # logo: "path/to/logo.png"

input:
  sources:
    - "**/*.sv"
    - "**/*.svh"
  exclude: []
  include_paths: []
  defines: {}
  top_modules: []
  file_encoding: "utf-8"

output:
  directory: "./docs/generated"
  formats:
    - html
  clean_before_build: true

html:
  theme: "default"
  syntax_theme: "monokai"
  search: true
  toc_depth: 3
  show_source_links: true
  show_undocumented: false
  show_private: false
  collapse_empty_sections: true

pdf:
  paper_size: "A4"
  margin: "2cm"
  cover_page: true
  toc: true
  font_family: "Noto Sans"

markdown:
  flavor: "github"
  embed_diagrams: true
  link_style: "relative"
  front_matter: true

diagrams:
  pinout:
    enabled: true
    engine: "graphviz"
    style:
      orientation: "LR"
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
  tag_prefix: "@"
  auto_brief: true
  warn_undocumented: true
  warn_missing_param: true

plugins:
  paths: []
  enabled: []

logging:
  level: "info"
  # file: "veriscribe.log"
"""

_WATCHED_EXTENSIONS = frozenset((".sv", ".svh", ".yml", ".yaml"))


@click.group()
@click.version_option(version=get_version(), prog_name="veriscribe")
def main() -> None:
    """VeriScribe -- SystemVerilog documentation generator."""


@main.command()
@click.option("--config", "config_path", default=_DEFAULT_CONFIG, help="Path to config YAML.")
@click.option("--output", default=None, help="Override output directory.")
@click.option("--format", "formats", default=None, help="Comma-separated output formats.")
@click.option("--verbose", is_flag=True, help="Enable debug logging.")
@click.option("--jobs", default=1, type=int, help="Number of parallel parsing workers.")
def build(
    config_path: str,
    output: str | None,
    formats: str | None,
    verbose: bool,
    jobs: int,
) -> None:
    """Build documentation from SystemVerilog sources."""
    try:
        cfg = load_config(Path(config_path))
    except Exception as exc:
        console.print(f"[red]Configuration error:[/red] {exc}")
        raise SystemExit(1) from exc

    cfg = merge_cli_overrides(cfg, output=output, formats=formats, verbose=verbose)

    engine = VeriScribeEngine(cfg, jobs=jobs)
    result = engine.run()

    table = Table(title="Build Summary")
    table.add_column("Metric", style="cyan")
    table.add_column("Value", style="green")
    table.add_row("Files processed", str(result.files_processed))
    table.add_row("Formats", ", ".join(result.formats_generated))
    table.add_row("Output directory", result.output_directory)
    table.add_row("Time", f"{result.elapsed_seconds:.2f}s")
    table.add_row("Errors", str(len(result.errors)))
    table.add_row("Warnings", str(len(result.warnings)))
    console.print(table)

    if result.errors:
        console.print("\n[red]Errors:[/red]")
        for err in result.errors:
            console.print(f"  {err}")


@main.command()
def init() -> None:
    """Generate a template veriscribe.yml in the current directory."""
    target = Path.cwd() / _DEFAULT_CONFIG
    if target.exists():
        console.print(f"[yellow]{_DEFAULT_CONFIG} already exists. Aborting.[/yellow]")
        sys.exit(1)
    target.write_text(_TEMPLATE_YAML, encoding="utf-8")
    console.print(f"[green]Created {_DEFAULT_CONFIG}[/green]")


@main.command()
@click.option("--config", "config_path", default=_DEFAULT_CONFIG, help="Path to config YAML.")
@click.option("--port", default=8080, type=int, help="HTTP server port.")
def serve(config_path: str, port: int) -> None:
    """Launch a development server with auto-rebuild on file changes."""
    try:
        cfg = load_config(Path(config_path))
    except Exception as exc:
        console.print(f"[red]Configuration error:[/red] {exc}")
        raise SystemExit(1) from exc

    # Run initial build
    console.print("[cyan]Running initial build...[/cyan]")
    engine = VeriScribeEngine(cfg)
    engine.run()
    console.print("[green]Initial build complete.[/green]")

    output_dir = Path(cfg.output.directory)
    html_dir = output_dir / "html"
    serve_dir = html_dir if html_dir.exists() else output_dir

    if not serve_dir.exists():
        serve_dir.mkdir(parents=True, exist_ok=True)

    # Start HTTP server in a background thread
    original_cwd = os.getcwd()
    os.chdir(str(serve_dir))
    handler = http.server.SimpleHTTPRequestHandler
    server = http.server.HTTPServer(("localhost", port), handler)
    os.chdir(original_cwd)

    console.print(f"[green]Serving docs at http://localhost:{port}[/green]")
    console.print("Press Ctrl+C to stop.")

    server_thread = threading.Thread(target=server.serve_forever, daemon=True)
    server_thread.start()

    # File watcher with debounce
    try:
        _watch_and_rebuild_with_debounce(cfg, config_path)
    except KeyboardInterrupt:
        console.print("\n[yellow]Shutting down.[/yellow]")
        server.shutdown()


def _watch_and_rebuild_with_debounce(cfg: VeriScribeConfig, config_path: str) -> None:
    """Watch for source file changes and trigger debounced rebuilds.

    Attempts to use ``watchdog`` for efficient file system events.
    Falls back to polling if watchdog is not installed.

    Args:
        cfg: Current VeriScribe configuration.
        config_path: Path to config file (for reloading on change).
    """
    try:
        _watch_with_watchdog(cfg, config_path)
    except ImportError:
        console.print(
            "[yellow]watchdog not installed, falling back to polling. "
            "Install watchdog for better performance: pip install watchdog[/yellow]"
        )
        _watch_with_polling(cfg, config_path)


def _watch_with_watchdog(cfg: VeriScribeConfig, config_path: str) -> None:
    """Use watchdog for file system event-based watching with 500ms debounce.

    Args:
        cfg: Current VeriScribe configuration.
        config_path: Path to config file.

    Raises:
        ImportError: If watchdog is not installed.
    """
    from watchdog.events import FileSystemEventHandler
    from watchdog.observers import Observer

    debounce_timer: threading.Timer | None = None
    lock = threading.Lock()

    def _do_rebuild() -> None:
        """Execute a rebuild cycle."""
        console.print("[cyan]File changed, rebuilding...[/cyan]")
        try:
            new_cfg = load_config(Path(config_path))
            rebuild_engine = VeriScribeEngine(new_cfg)
            rebuild_engine.run()
            console.print("[green]Rebuild complete.[/green]")
        except Exception as exc:  # noqa: BLE001
            console.print(f"[red]Rebuild failed:[/red] {exc}")

    class RebuildHandler(FileSystemEventHandler):  # type: ignore[misc]
        """Debounced file system event handler that triggers rebuilds."""

        def on_modified(self, event: Any) -> None:
            """Handle file modification events.

            Args:
                event: The file system event.
            """
            if event.is_directory:
                return
            src = str(event.src_path)
            if not any(src.endswith(ext) for ext in _WATCHED_EXTENSIONS):
                return
            nonlocal debounce_timer
            with lock:
                if debounce_timer is not None:
                    debounce_timer.cancel()
                debounce_timer = threading.Timer(0.5, _do_rebuild)
                debounce_timer.start()

        def on_created(self, event: Any) -> None:
            """Handle file creation events.

            Args:
                event: The file system event.
            """
            self.on_modified(event)

    observer = Observer()
    observer.schedule(RebuildHandler(), ".", recursive=True)
    observer.start()

    try:
        while True:
            time.sleep(1)
    finally:
        observer.stop()
        observer.join()


def _watch_with_polling(cfg: VeriScribeConfig, config_path: str) -> None:
    """Poll for source file changes with 500ms interval.

    Args:
        cfg: Current VeriScribe configuration.
        config_path: Path to config file (for reloading).
    """
    from veriscribe.discovery import FileDiscovery

    discovery = FileDiscovery(cfg.input)
    last_mtimes: dict[Path, float] = {}

    while True:
        files = discovery.discover()
        changed = False
        current_mtimes: dict[Path, float] = {}
        for f in files:
            try:
                mtime = f.stat().st_mtime
            except OSError:
                continue
            current_mtimes[f] = mtime
            if f not in last_mtimes or last_mtimes[f] != mtime:
                changed = True

        if changed and last_mtimes:
            console.print("[cyan]Change detected, rebuilding...[/cyan]")
            try:
                new_cfg = load_config(Path(config_path))
                rebuild_engine = VeriScribeEngine(new_cfg)
                rebuild_engine.run()
                console.print("[green]Rebuild complete.[/green]")
            except Exception as exc:  # noqa: BLE001
                console.print(f"[red]Rebuild failed:[/red] {exc}")

        last_mtimes = current_mtimes
        time.sleep(0.5)


@main.command()
@click.option("--config", "config_path", default=_DEFAULT_CONFIG, help="Path to config YAML.")
def lint(config_path: str) -> None:
    """Check documentation coverage and report undocumented entities."""
    try:
        cfg = load_config(Path(config_path))
    except Exception as exc:
        console.print(f"[red]Configuration error:[/red] {exc}")
        raise SystemExit(1) from exc

    from veriscribe.discovery import FileDiscovery

    discovery = FileDiscovery(cfg.input)
    files = discovery.discover()

    if not files:
        console.print("[yellow]No source files found.[/yellow]")
        return

    # Attempt to parse and build model for real coverage stats
    engine = VeriScribeEngine(cfg)
    parse_results = engine._parse_files(files)

    # If the engine can build a model, use real stats
    try:
        doc_comments = engine._extract_comments(parse_results)
        registry_result = engine._build_model(parse_results, doc_comments)
    except Exception:  # noqa: BLE001
        registry_result = None

    if registry_result is not None:
        _print_registry_coverage(registry_result)
    else:
        # Fallback: file-level summary
        _print_file_summary(files)


def _print_registry_coverage(registry: Any) -> None:
    """Print per-kind documentation coverage from a DocRegistry.

    Args:
        registry: A ``DocRegistry`` instance.
    """
    from veriscribe.model.registry import DocRegistry

    if not isinstance(registry, DocRegistry):
        console.print("[yellow]Could not compute coverage statistics.[/yellow]")
        return

    stats = registry.statistics()

    table = Table(title="Documentation Coverage")
    table.add_column("Kind", style="cyan")
    table.add_column("Total", justify="right")
    table.add_column("Documented", justify="right")
    table.add_column("Coverage", justify="right")

    for kind_name, (total, documented) in sorted(stats.by_kind.items()):
        pct = (documented / total * 100) if total > 0 else 100.0
        if pct >= 80:
            color = "green"
        elif pct >= 50:
            color = "yellow"
        else:
            color = "red"
        table.add_row(kind_name, str(total), str(documented), f"[{color}]{pct:.0f}%[/{color}]")

    table.add_row(
        "TOTAL",
        str(stats.total_entities),
        str(stats.documented_entities),
        f"{stats.coverage_percent:.0f}%",
        style="bold",
    )

    console.print(table)

    if stats.undocumented:
        console.print(f"\n[yellow]Undocumented entities ({len(stats.undocumented)}):[/yellow]")
        for name in stats.undocumented[:20]:
            console.print(f"  - {name}")
        if len(stats.undocumented) > 20:
            console.print(f"  ... and {len(stats.undocumented) - 20} more")


def _print_file_summary(files: list[Path]) -> None:
    """Print a simple file-level summary when registry is unavailable.

    Args:
        files: List of discovered source files.
    """
    table = Table(title="Documentation Coverage (file-level)")
    table.add_column("File", style="cyan")
    table.add_column("Size", justify="right")

    for f in files:
        try:
            size = f.stat().st_size
        except OSError:
            size = 0
        table.add_row(str(f.name), f"{size:,} bytes")

    console.print(table)
    console.print(f"\n[cyan]Total files:[/cyan] {len(files)}")


@main.command()
def version() -> None:
    """Print VeriScribe version and dependency info."""
    ver = get_version()
    console.print(f"[bold]VeriScribe[/bold] {ver}")
    console.print(f"Python {sys.version}")
    console.print()

    # Check optional dependencies.
    deps: list[tuple[str, str]] = [
        ("pyslang", "pyslang"),
        ("click", "click"),
        ("pyyaml", "yaml"),
        ("pydantic", "pydantic"),
        ("jinja2", "jinja2"),
        ("weasyprint", "weasyprint"),
        ("pygments", "pygments"),
        ("graphviz", "graphviz"),
        ("rich", "rich"),
        ("lunr", "lunr"),
        ("watchdog", "watchdog"),
    ]

    table = Table(title="Dependencies")
    table.add_column("Package", style="cyan")
    table.add_column("Status", style="green")

    for name, module_name in deps:
        try:
            mod = __import__(module_name)
            mod_ver = getattr(mod, "__version__", getattr(mod, "VERSION", "installed"))
            table.add_row(name, str(mod_ver))
        except ImportError:
            table.add_row(name, "[red]not installed[/red]")

    console.print(table)

    # Check external tools.
    for tool in ("graphviz (dot)", "npx"):
        cmd = "dot" if "dot" in tool else tool
        found = shutil.which(cmd)
        status = f"[green]{found}[/green]" if found else "[red]not found[/red]"
        console.print(f"  {tool}: {status}")
