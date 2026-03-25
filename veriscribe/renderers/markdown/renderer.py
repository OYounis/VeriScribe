"""Markdown renderer for GitHub/GitLab/standard Markdown output.

Produces one ``.md`` file per entity plus an ``index.md`` with a table
of contents. Supports YAML front matter, relative links, and diagram
embedding in GitHub/GitLab flavour.
"""

from __future__ import annotations

import logging
import time
from pathlib import Path
from typing import Any

import jinja2

from veriscribe.config import VeriScribeConfig
from veriscribe.model.base import DocumentedEntity, EntityKind
from veriscribe.model.registry import DocRegistry
from veriscribe.renderers.base import BaseRenderer, RendererResult

_log = logging.getLogger("veriscribe.renderers.markdown")

# Mapping from EntityKind to template file name
_ENTITY_TEMPLATES: dict[EntityKind, str] = {
    EntityKind.MODULE: "module.md.j2",
    EntityKind.CLASS: "class.md.j2",
    EntityKind.PACKAGE: "package.md.j2",
    EntityKind.INTERFACE: "interface.md.j2",
}


class MarkdownRenderer(BaseRenderer):
    """Markdown renderer for GitHub/GitLab/standard Markdown.

    Produces one ``.md`` file per entity plus an ``index.md``.

    Args:
        config: The validated VeriScribe configuration.
    """

    def __init__(self, config: VeriScribeConfig) -> None:
        super().__init__(config)
        self.jinja_env = self._setup_jinja()

    def _setup_jinja(self) -> jinja2.Environment:
        """Configure Jinja2 environment for Markdown templates.

        Returns:
            A configured Jinja2 ``Environment``.
        """
        template_dir = Path(__file__).parent / "templates"
        env = jinja2.Environment(
            loader=jinja2.FileSystemLoader(str(template_dir)),
            autoescape=False,
            undefined=jinja2.StrictUndefined,
            keep_trailing_newline=True,
        )
        env.filters["anchor_id"] = _filter_anchor_id
        return env

    def render(self, registry: DocRegistry, output_dir: Path) -> RendererResult:
        """Render the documentation to Markdown files.

        Args:
            registry: The populated documentation registry.
            output_dir: The target output directory.

        Returns:
            A ``RendererResult`` summarising the generated output.
        """
        start = time.monotonic()
        result = RendererResult(format="markdown", output_directory=output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        # Render index
        self._render_index(registry, output_dir, result)

        # Render entity pages
        for kind, template_name in _ENTITY_TEMPLATES.items():
            for entity in registry.get_all(kind):
                try:
                    self._render_entity_page(entity, template_name, output_dir, result)
                except Exception:
                    _log.exception("Failed to render Markdown for %s", entity.qualified_name)
                    result.warnings.append(f"Failed to render Markdown: {entity.qualified_name}")

        result.duration_seconds = time.monotonic() - start
        _log.info(
            "Markdown render complete: %d files in %.1fs",
            len(result.files_generated),
            result.duration_seconds,
        )
        return result

    def _render_index(
        self,
        registry: DocRegistry,
        output_dir: Path,
        result: RendererResult,
    ) -> None:
        """Render the index.md file.

        Args:
            registry: The populated documentation registry.
            output_dir: Target output directory.
            result: The result object to track generated files.
        """
        template = self.jinja_env.get_template("index.md.j2")
        context: dict[str, Any] = {
            "project": self.config.project,
            "config": self.config,
            "modules": registry.modules,
            "classes": registry.classes,
            "packages": registry.packages,
            "interfaces": registry.interfaces,
            "stats": registry.statistics(),
            "front_matter": self.config.markdown.front_matter,
        }
        content = template.render(**context)
        output_path = output_dir / "index.md"
        output_path.write_text(content, encoding="utf-8")
        result.files_generated.append(output_path)

    def _render_entity_page(
        self,
        entity: DocumentedEntity,
        template_name: str,
        output_dir: Path,
        result: RendererResult,
    ) -> None:
        """Render a single entity to a Markdown file.

        Args:
            entity: The documented entity.
            template_name: Jinja2 template filename.
            output_dir: Target output directory.
            result: The result object to track generated files.
        """
        template = self.jinja_env.get_template(template_name)
        context: dict[str, Any] = {
            "entity": entity,
            "config": self.config,
            "front_matter": self.config.markdown.front_matter,
            "embed_diagrams": self.config.markdown.embed_diagrams,
            "flavor": self.config.markdown.flavor,
        }
        content = template.render(**context)

        filename = f"{self.get_entity_filename(entity)}.md"
        output_path = output_dir / filename
        output_path.write_text(content, encoding="utf-8")
        result.files_generated.append(output_path)

    @staticmethod
    def diagram_embed(svg_content: str, flavor: str) -> str:
        """Embed a diagram SVG based on the Markdown flavour.

        Args:
            svg_content: The SVG markup.
            flavor: One of ``"github"``, ``"gitlab"``, or ``"standard"``.

        Returns:
            Markdown-compatible text for embedding the diagram.
        """
        if not svg_content:
            return ""
        if flavor in ("github", "gitlab"):
            return f"<details>\n<summary>Diagram</summary>\n\n{svg_content}\n\n</details>"
        return svg_content


def _filter_anchor_id(name: str) -> str:
    """Jinja2 filter: convert a name to a Markdown-safe anchor.

    Args:
        name: The name string.

    Returns:
        A URL-safe anchor string.
    """
    import re

    return re.sub(r"[^a-zA-Z0-9_-]", "-", name).lower().strip("-")
