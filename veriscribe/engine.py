"""Pipeline orchestrator for VeriScribe documentation generation."""

from __future__ import annotations

import shutil
import time
from dataclasses import dataclass, field
from pathlib import Path

from rich.console import Console
from rich.progress import Progress

from veriscribe.comments.comment_associator import CommentAssociator
from veriscribe.comments.doxygen_parser import DocComment, DoxygenParser
from veriscribe.config import VeriScribeConfig
from veriscribe.diagrams import DiagramEngine
from veriscribe.discovery import FileDiscovery
from veriscribe.model.builder import ModelBuilder
from veriscribe.model.registry import DocRegistry
from veriscribe.parser._types import ParseResult
from veriscribe.parser.sv_parser import SVParser
from veriscribe.renderers.base import get_renderer
from veriscribe.utils.logger import get_logger, setup_logging

_log = get_logger(__name__)


@dataclass
class BuildResult:
    """Summary of a documentation build run.

    Attributes:
        files_processed: Number of source files parsed.
        formats_generated: Output formats that were rendered.
        output_directory: Where the output was written.
        elapsed_seconds: Wall-clock time for the full pipeline.
        errors: Non-fatal error messages collected during the build.
        warnings: Warning messages collected during the build.
    """

    files_processed: int = 0
    formats_generated: list[str] = field(default_factory=list)
    output_directory: str = ""
    elapsed_seconds: float = 0.0
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


class VeriScribeEngine:
    """Main documentation generation engine.

    Executes the full pipeline: discover, parse, extract comments,
    build model, resolve references, generate diagrams, render output.

    Attributes:
        config: The validated project configuration.
        console: Rich console used for user-facing output.
        jobs: Number of parallel worker processes for parsing.
    """

    def __init__(self, config: VeriScribeConfig, jobs: int = 1) -> None:
        """Create an engine instance.

        Args:
            config: Validated ``VeriScribeConfig``.
            jobs: Number of parallel parsing workers (1 = sequential).
        """
        self.config = config
        self.console = Console()
        self.jobs = max(1, jobs)

    def run(self) -> BuildResult:
        """Execute the full documentation pipeline.

        Returns:
            A ``BuildResult`` summarising the build.
        """
        start = time.monotonic()
        result = BuildResult(output_directory=self.config.output.directory)

        # 1. Setup logging
        setup_logging(
            level=self.config.logging.level,
            log_file=self.config.logging.file,
        )

        # 2. Discover SV files
        files = self._discover_files()
        result.files_processed = len(files)
        if not files:
            _log.warning("No source files found. Nothing to build.")
            result.elapsed_seconds = time.monotonic() - start
            return result

        # 3. Parse all files (parallel if jobs > 1)
        parse_results = self._parse_files(files)

        # 4. Extract and associate comments
        doc_comments = self._extract_comments(parse_results)

        # 5. Build documentation model
        registry = self._build_model(parse_results, doc_comments)

        # 6. Resolve cross-references and build hierarchies
        self._resolve_references(registry)

        # 7. Generate diagrams
        self._generate_diagrams(registry)

        # 8. Render all configured output formats
        rendered = self._render_outputs(registry)
        result.formats_generated = rendered

        result.elapsed_seconds = time.monotonic() - start
        return result

    # -- Pipeline steps (stubs for downstream agents) -----------------------

    def _discover_files(self) -> list[Path]:
        """Run file discovery based on the input configuration.

        Returns:
            List of absolute paths to source files.
        """
        discovery = FileDiscovery(self.config.input)
        return discovery.discover()

    def _parse_files(self, files: list[Path]) -> list[ParseResult]:
        """Parse all source files as a single compilation unit.

        All files are compiled together so that cross-file references
        (packages, module instantiations, etc.) resolve correctly.

        Args:
            files: Source files to parse.

        Returns:
            A list containing one ``ParseResult`` covering all files.
        """
        sv_parser = SVParser(self.config.input)
        with Progress(console=self.console) as progress:
            task = progress.add_task("Parsing files...", total=1)
            try:
                result = sv_parser.parse_files(files)
            except Exception as exc:  # noqa: BLE001
                _log.error("Parser raised an unexpected error: %s", exc)
                result = ParseResult(file_paths=list(files), symbols=[], diagnostics=[], success=False)
            progress.advance(task)
        for diag in result.diagnostics:
            if diag.severity == "error":
                _log.error("[%s:%s] %s", diag.file_path, diag.line, diag.message)
            else:
                _log.warning("[%s:%s] %s", diag.file_path, diag.line, diag.message)
        return [result]

    def _extract_comments(self, parse_results: list[ParseResult]) -> dict[str, DocComment]:
        """Extract and associate documentation comments from parse results.

        Args:
            parse_results: Parse results from ``_parse_files``.

        Returns:
            Mapping from qualified symbol name to its parsed ``DocComment``.
        """
        _log.info("Extracting comments from %d parse result(s)...", len(parse_results))
        all_symbols = [sym for pr in parse_results for sym in pr.symbols]
        associator = CommentAssociator(DoxygenParser(self.config.comments))
        return associator.associate(all_symbols)

    def _build_model(
        self,
        parse_results: list[ParseResult],
        doc_comments: dict[str, DocComment],
    ) -> DocRegistry:
        """Build the documentation model from parsed data and comments.

        Args:
            parse_results: Parsed AST data.
            doc_comments: Map of qualified name to ``DocComment``.

        Returns:
            A populated ``DocRegistry``.
        """
        _log.info("Building documentation model...")
        builder = ModelBuilder(top_modules=self.config.input.top_modules)
        return builder.build(parse_results, doc_comments)

    def _resolve_references(self, registry: DocRegistry) -> None:
        """Resolve cross-references and build hierarchies in the model.

        Args:
            registry: The ``DocRegistry`` to resolve.
        """
        _log.info("Resolving cross-references...")
        registry.resolve_references()

    def _generate_diagrams(self, registry: DocRegistry) -> None:
        """Generate diagrams (pinout, UML, WaveDrom, Mermaid).

        Args:
            registry: The ``DocRegistry`` providing entity data.
        """
        _log.info("Generating diagrams...")
        output_dir = Path(self.config.output.directory)
        diagram_engine = DiagramEngine(self.config.diagrams)
        try:
            diagram_engine.generate_all(registry, output_dir)
        except Exception as exc:  # noqa: BLE001
            _log.warning("Diagram generation encountered errors: %s", exc)

    def _render_outputs(self, registry: DocRegistry) -> list[str]:
        """Render documentation in all configured output formats.

        Args:
            registry: The ``DocRegistry`` with resolved entities.

        Returns:
            List of format names that were successfully rendered.
        """
        output_dir = Path(self.config.output.directory)
        if self.config.output.clean_before_build and output_dir.exists():
            shutil.rmtree(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        rendered: list[str] = []
        for fmt in self.config.output.formats:
            _log.info("Rendering %s output...", fmt)
            try:
                renderer = get_renderer(fmt, self.config)
                renderer.render(registry, output_dir)
                rendered.append(fmt)
            except Exception as exc:  # noqa: BLE001
                _log.error("Rendering %s failed: %s", fmt, exc)
        return rendered
