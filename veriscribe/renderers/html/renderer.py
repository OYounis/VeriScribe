"""Full-featured HTML documentation renderer for VeriScribe.

Produces a complete static website with responsive sidebar navigation,
entity pages, full-text search, syntax-highlighted source, embedded SVG
diagrams, and dark/light theme toggle.
"""

from __future__ import annotations

import logging
import re
import shutil
import time
from pathlib import Path
from typing import Any

import jinja2
import markdown as md_lib

from veriscribe.config import VeriScribeConfig
from veriscribe.model.base import EntityKind
from veriscribe.model.registry import DocRegistry
from veriscribe.renderers.base import BaseRenderer, RendererResult
from veriscribe.renderers.html.search_index import SearchIndexBuilder
from veriscribe.renderers.html.syntax_highlight import SVHighlighter
from veriscribe.utils.version import get_version

_log = logging.getLogger("veriscribe.renderers.html")

# Mapping from EntityKind to template file name
_ENTITY_TEMPLATES: dict[EntityKind, str] = {
    EntityKind.MODULE: "module.html.j2",
    EntityKind.CLASS: "class.html.j2",
    EntityKind.PACKAGE: "package.html.j2",
    EntityKind.INTERFACE: "interface.html.j2",
}

# Mapping from nav_order config strings to EntityKind
_NAV_SECTION_MAP: dict[str, tuple[str, EntityKind]] = {
    "packages": ("Packages", EntityKind.PACKAGE),
    "modules": ("Modules", EntityKind.MODULE),
    "interfaces": ("Interfaces", EntityKind.INTERFACE),
    "classes": ("Classes", EntityKind.CLASS),
    "functions": ("Functions", EntityKind.FUNCTION),
}


class HtmlRenderer(BaseRenderer):
    """HTML documentation renderer producing a static website.

    Produces a complete static website with:
    - Responsive sidebar navigation
    - Entity pages for every documented construct
    - Full-text search via pre-built JSON index
    - Syntax-highlighted source code
    - Embedded SVG diagrams (pinout, UML, WaveDrom, Mermaid)
    - Dark/light theme toggle
    - Breadcrumb navigation
    - Print-friendly styles

    Args:
        config: The validated VeriScribe configuration.
    """

    def __init__(self, config: VeriScribeConfig) -> None:
        super().__init__(config)
        self.jinja_env = self._setup_jinja()
        self.highlighter = SVHighlighter(config.html.syntax_theme)

    def _setup_jinja(self) -> jinja2.Environment:
        """Configure Jinja2 environment with template directory and custom filters.

        Returns:
            A configured Jinja2 ``Environment``.
        """
        template_dir = Path(__file__).parent / "templates"
        env = jinja2.Environment(
            loader=jinja2.FileSystemLoader(str(template_dir)),
            autoescape=jinja2.select_autoescape(["html", "xml", "html.j2"]),
            undefined=jinja2.StrictUndefined,
        )
        env.filters["markdown"] = _filter_markdown
        env.filters["highlight_sv"] = self._filter_highlight_sv
        env.filters["format_type"] = _filter_format_type
        env.filters["anchor_id"] = _filter_anchor_id
        env.globals["static"] = _static_path
        return env

    def render(self, registry: DocRegistry, output_dir: Path) -> RendererResult:
        """Render the full HTML documentation set.

        Args:
            registry: The populated documentation registry.
            output_dir: The target output directory.

        Returns:
            A ``RendererResult`` summarising the generated output.
        """
        start = time.monotonic()
        result = RendererResult(format="html", output_directory=output_dir)

        output_dir.mkdir(parents=True, exist_ok=True)

        # Copy static assets
        self._copy_static_assets(output_dir, result)

        # Build shared context
        shared = self._shared_context(registry)

        # Render index
        self._render_page(
            "index.html.j2",
            {
                **shared,
                "modules": registry.modules,
                "classes": registry.classes,
                "packages": registry.packages,
                "interfaces": registry.interfaces,
                "stats": registry.statistics(),
            },
            output_dir / "index.html",
            result,
        )

        # Render hierarchy
        self._render_page(
            "hierarchy.html.j2",
            {
                **shared,
                "module_hierarchy": registry.module_hierarchy,
                "class_hierarchy": registry.class_hierarchy,
                "breadcrumbs": [{"name": "Hierarchy", "url": None}],
            },
            output_dir / "hierarchy.html",
            result,
        )

        # Render entity pages
        for kind, template_name in _ENTITY_TEMPLATES.items():
            for entity in registry.get_all(kind):
                filename = f"{self.get_entity_filename(entity)}.html"
                breadcrumbs = [
                    {"name": entity.kind.value.title() + "s", "url": "hierarchy.html"},
                    {"name": entity.name, "url": None},
                ]
                try:
                    self._render_page(
                        template_name,
                        {**shared, "entity": entity, "breadcrumbs": breadcrumbs},
                        output_dir / filename,
                        result,
                    )
                except Exception:
                    _log.exception("Failed to render %s", entity.qualified_name)
                    result.warnings.append(f"Failed to render entity page: {entity.qualified_name}")

        # Functions are rendered inline on their parent's page; skip standalone pages.

        # Search index
        if self.config.html.search:
            search_builder = SearchIndexBuilder()
            index_data = search_builder.build(registry)
            idx_path = search_builder.write(index_data, output_dir)
            result.files_generated.append(idx_path)

            self._render_page(
                "search.html.j2",
                {**shared, "breadcrumbs": [{"name": "Search", "url": None}]},
                output_dir / "search.html",
                result,
            )

        result.duration_seconds = time.monotonic() - start
        _log.info(
            "HTML render complete: %d files in %.1fs",
            len(result.files_generated),
            result.duration_seconds,
        )
        return result

    def _render_page(
        self,
        template_name: str,
        context: dict[str, Any],
        output_path: Path,
        result: RendererResult,
    ) -> None:
        """Render a single template to file.

        Args:
            template_name: Jinja2 template filename.
            context: Template context dictionary.
            output_path: Where to write the rendered HTML.
            result: The result object to append generated file paths to.
        """
        template = self.jinja_env.get_template(template_name)
        html = template.render(**context)
        output_path.write_text(html, encoding="utf-8")
        result.files_generated.append(output_path)

    def _build_nav_tree(self, registry: DocRegistry) -> list[dict[str, Any]]:
        """Build sidebar navigation tree structure.

        Args:
            registry: The populated documentation registry.

        Returns:
            A list of navigation group dictionaries.
        """
        nav_tree: list[dict[str, Any]] = []

        for section_key in self.config.html.nav_order:
            if section_key not in _NAV_SECTION_MAP:
                continue
            title, kind = _NAV_SECTION_MAP[section_key]
            entities = registry.get_all(kind)
            if not entities:
                continue

            items: list[dict[str, Any]] = []
            for entity in entities:
                item: dict[str, Any] = {
                    "name": entity.name,
                    "url": f"{self.get_entity_filename(entity)}.html",
                    "kind": entity.kind.value,
                    "is_deprecated": entity.deprecated,
                    "children": [],
                }
                items.append(item)

            nav_tree.append({"title": title, "entries": items})

        return nav_tree

    def _shared_context(self, registry: DocRegistry) -> dict[str, Any]:
        """Build context variables available to all templates.

        Args:
            registry: The populated documentation registry.

        Returns:
            A dictionary of shared template context variables.
        """
        # Detect if any entity has WaveDrom or Mermaid diagrams
        has_wavedrom = False
        has_mermaid = False
        for entity in registry.all_entities.values():
            if entity.wavedrom_blocks:
                has_wavedrom = True
            if entity.mermaid_blocks:
                has_mermaid = True
            if has_wavedrom and has_mermaid:
                break

        return {
            "project": self.config.project,
            "config": self.config,
            "nav_tree": self._build_nav_tree(registry),
            "build_time": time.strftime("%Y-%m-%d %H:%M:%S"),
            "veriscribe_version": get_version(),
            "has_wavedrom": has_wavedrom,
            "has_mermaid": has_mermaid,
            "favicon_path": self.config.html.favicon or "",
            "logo_path": self.config.project.logo or "",
            "custom_css_path": self.config.html.custom_css or "",
            "custom_js_path": self.config.html.custom_js or "",
            "breadcrumbs": [],
        }

    def _copy_static_assets(self, output_dir: Path, result: RendererResult) -> None:
        """Copy CSS, JS, and font files to the output directory.

        Args:
            output_dir: Target output directory.
            result: The result object to track generated files.
        """
        static_src = Path(__file__).resolve().parents[2] / "static"
        static_dest = output_dir / "static"

        if static_src.is_dir():
            if static_dest.exists():
                shutil.rmtree(static_dest)
            shutil.copytree(static_src, static_dest)
            for p in static_dest.rglob("*"):
                if p.is_file() and p.name != "__init__.py":
                    result.files_generated.append(p)

        # Write dynamic syntax CSS
        syntax_css_path = static_dest / "css" / "syntax.css"
        syntax_css_path.parent.mkdir(parents=True, exist_ok=True)
        dynamic_css = self.highlighter.get_css()
        # Append dynamic CSS to existing syntax.css if it exists
        existing = ""
        if syntax_css_path.exists():
            existing = syntax_css_path.read_text(encoding="utf-8")
        if dynamic_css not in existing:
            with syntax_css_path.open("a", encoding="utf-8") as f:
                f.write(f"\n/* Dynamic Pygments CSS */\n{dynamic_css}\n")

        # Copy custom CSS/JS if configured
        if self.config.html.custom_css:
            custom_src = Path(self.config.html.custom_css)
            if custom_src.exists():
                dest = output_dir / custom_src.name
                shutil.copy2(custom_src, dest)
                result.files_generated.append(dest)

        if self.config.html.custom_js:
            custom_src = Path(self.config.html.custom_js)
            if custom_src.exists():
                dest = output_dir / custom_src.name
                shutil.copy2(custom_src, dest)
                result.files_generated.append(dest)

    def _filter_highlight_sv(self, source: str) -> str:
        """Jinja2 filter: syntax-highlight SystemVerilog source.

        Args:
            source: SystemVerilog source text.

        Returns:
            HTML string with syntax highlighting markup.
        """
        return self.highlighter.highlight(source)


def _filter_markdown(text: str) -> str:
    """Jinja2 filter: convert Markdown to HTML.

    Args:
        text: Markdown text.

    Returns:
        HTML string.
    """
    if not text:
        return ""
    result: str = md_lib.markdown(
        text,
        extensions=["fenced_code", "tables", "codehilite"],
    )
    return result


def _filter_format_type(type_str: str) -> str:
    """Jinja2 filter: format a SystemVerilog type for display.

    Wraps SV keywords in ``<span>`` elements for highlighting.

    Args:
        type_str: A SystemVerilog type string.

    Returns:
        HTML string with keyword spans.
    """
    if not type_str:
        return ""
    keywords = {
        "logic",
        "wire",
        "reg",
        "bit",
        "integer",
        "real",
        "int",
        "byte",
        "shortint",
        "longint",
        "string",
        "void",
        "signed",
        "unsigned",
    }
    parts: list[str] = []
    for word in type_str.split():
        if word in keywords:
            parts.append(f'<span class="sv-keyword">{word}</span>')
        else:
            parts.append(word)
    return " ".join(parts)


def _filter_anchor_id(name: str) -> str:
    """Jinja2 filter: convert a qualified name to an HTML-safe anchor ID.

    Args:
        name: A qualified name string.

    Returns:
        A URL-safe anchor ID string.
    """
    return re.sub(r"[^a-zA-Z0-9_-]", "-", name).lower().strip("-")


def _static_path(path: str) -> str:
    """Jinja2 global function: compute path to a static asset.

    Args:
        path: Relative path under the static directory.

    Returns:
        Relative URL to the static asset.
    """
    return f"static/{path}"
