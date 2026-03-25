"""Base renderer class and factory for VeriScribe output generation.

Defines the ``BaseRenderer`` abstract base class that all format-specific
renderers inherit from, plus the ``get_renderer`` factory function and the
``RendererResult`` data class used to report rendering outcomes.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path

from veriscribe.config import VeriScribeConfig
from veriscribe.model.base import DocumentedEntity
from veriscribe.model.registry import DocRegistry


@dataclass
class RendererResult:
    """Result of a rendering operation.

    Attributes:
        format: The output format name (e.g. ``"html"``, ``"pdf"``).
        files_generated: Paths of all files written during rendering.
        warnings: Non-fatal warnings produced during rendering.
        duration_seconds: Wall-clock time spent rendering.
        output_directory: Root directory where output was written.
    """

    format: str
    files_generated: list[Path] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    duration_seconds: float = 0.0
    output_directory: Path | None = None


class BaseRenderer(ABC):
    """Abstract base for all output renderers.

    Subclasses must implement :meth:`render` which takes a populated
    ``DocRegistry`` and an output directory, then writes all output files.

    Args:
        config: The validated VeriScribe configuration.
    """

    def __init__(self, config: VeriScribeConfig) -> None:
        self.config = config

    @abstractmethod
    def render(self, registry: DocRegistry, output_dir: Path) -> RendererResult:
        """Render the full documentation set to the output directory.

        Args:
            registry: The populated documentation registry.
            output_dir: The target output directory.

        Returns:
            A ``RendererResult`` summarising what was generated.
        """
        ...

    def get_entity_filename(self, entity: DocumentedEntity) -> str:
        """Generate the output filename for an entity page.

        Args:
            entity: The documented entity.

        Returns:
            A filename string like ``"module_my_module"``.
        """
        return f"{entity.kind.value}_{entity.name}"


def get_renderer(format_name: str, config: VeriScribeConfig) -> BaseRenderer:
    """Factory: return the appropriate renderer for a format name.

    Args:
        format_name: One of ``"html"``, ``"pdf"``, or ``"markdown"``.
        config: The validated VeriScribe configuration.

    Returns:
        An instance of the corresponding renderer.

    Raises:
        KeyError: If *format_name* is not a recognised format.
    """
    from veriscribe.renderers.html.renderer import HtmlRenderer
    from veriscribe.renderers.markdown.renderer import MarkdownRenderer
    from veriscribe.renderers.pdf.renderer import PdfRenderer

    renderers: dict[str, type[BaseRenderer]] = {
        "html": HtmlRenderer,
        "pdf": PdfRenderer,
        "markdown": MarkdownRenderer,
    }
    if format_name not in renderers:
        msg = f"Unknown renderer format {format_name!r}. Available: {sorted(renderers.keys())}"
        raise KeyError(msg)
    return renderers[format_name](config)
