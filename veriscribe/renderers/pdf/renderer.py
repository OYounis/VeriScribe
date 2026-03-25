"""PDF renderer using WeasyPrint for VeriScribe.

Produces a print-optimized PDF by rendering a single combined HTML document
and converting it via WeasyPrint with custom ``@page`` rules, a cover page,
and a table of contents.
"""

from __future__ import annotations

import logging
import time
from pathlib import Path
from typing import Any

import markdown as md_lib

from veriscribe.config import VeriScribeConfig
from veriscribe.model.base import DocumentedEntity, EntityKind
from veriscribe.model.registry import DocRegistry
from veriscribe.renderers.base import BaseRenderer, RendererResult
from veriscribe.renderers.html.syntax_highlight import SVHighlighter
from veriscribe.utils.version import get_version

_log = logging.getLogger("veriscribe.renderers.pdf")


class PdfRenderer(BaseRenderer):
    """PDF renderer using WeasyPrint.

    Strategy: render a special single-page HTML document optimised for
    print, then convert to PDF using WeasyPrint.

    Args:
        config: The validated VeriScribe configuration.
    """

    def __init__(self, config: VeriScribeConfig) -> None:
        super().__init__(config)
        self.highlighter = SVHighlighter(config.html.syntax_theme)

    def render(self, registry: DocRegistry, output_dir: Path) -> RendererResult:
        """Render the documentation to a PDF file.

        Args:
            registry: The populated documentation registry.
            output_dir: The target output directory.

        Returns:
            A ``RendererResult`` summarising the generated output.
        """
        start = time.monotonic()
        result = RendererResult(format="pdf", output_directory=output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        html_content = self._render_print_html(registry)

        if self.config.pdf.cover_page:
            html_content = self._add_cover_page(html_content)

        output_path = output_dir / f"{self.config.project.name}.pdf"

        try:
            from weasyprint import HTML as WeasyHTML  # noqa: N811

            pdf_styles_path = Path(__file__).parent / "pdf_styles.css"
            stylesheets: list[Any] = []
            if pdf_styles_path.exists():
                from weasyprint import CSS

                stylesheets.append(CSS(filename=str(pdf_styles_path)))

            WeasyHTML(string=html_content).write_pdf(
                str(output_path),
                stylesheets=stylesheets,
            )
            result.files_generated.append(output_path)
            _log.info("PDF written to %s", output_path)
        except ImportError:
            msg = "WeasyPrint is not installed. PDF generation skipped."
            _log.warning(msg)
            result.warnings.append(msg)
        except Exception:
            _log.exception("PDF generation failed")
            result.warnings.append("PDF generation failed; see logs for details.")

        result.duration_seconds = time.monotonic() - start
        return result

    def _render_print_html(self, registry: DocRegistry) -> str:
        """Render all entities into one large HTML document for PDF conversion.

        Args:
            registry: The populated documentation registry.

        Returns:
            A complete HTML string optimised for print.
        """
        sections: list[str] = []

        # Table of contents
        toc_entries: list[dict[str, str]] = []
        all_kinds = [
            EntityKind.PACKAGE,
            EntityKind.MODULE,
            EntityKind.INTERFACE,
            EntityKind.CLASS,
            EntityKind.FUNCTION,
        ]
        for kind in all_kinds:
            for entity in registry.get_all(kind):
                toc_entries.append(
                    {
                        "name": entity.name,
                        "kind": entity.kind.value,
                        "anchor": entity.anchor_id,
                    }
                )

        if self.config.pdf.toc and toc_entries:
            toc_html = '<div class="toc"><h2>Table of Contents</h2><ul>'
            for entry in toc_entries:
                toc_html += (
                    f'<li><a href="#{entry["anchor"]}">'
                    f"{entry['kind'].title()}: {entry['name']}</a></li>"
                )
            toc_html += "</ul></div>"
            sections.append(toc_html)

        # Entity pages
        for kind in all_kinds:
            for entity in registry.get_all(kind):
                sections.append(self._render_entity_section(entity))

        body = "\n".join(sections)

        return f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="utf-8">
    <title>{self.config.project.name} Documentation</title>
    <style>
        body {{
            font-family: '{self.config.pdf.font_family}', sans-serif;
            font-size: 10pt;
            line-height: 1.5;
            color: #000;
            background: #fff;
        }}
        h1 {{ font-size: 18pt; margin-top: 1.5em; }}
        h2 {{ font-size: 14pt; margin-top: 1.2em; border-bottom: 1px solid #ccc;
              padding-bottom: 0.3em; }}
        h3 {{ font-size: 12pt; }}
        code {{ font-family: 'Courier New', monospace; font-size: 9pt;
                background: #f5f5f5; padding: 0.1em 0.3em; }}
        pre {{ background: #f5f5f5; border: 1px solid #ddd; padding: 0.75em;
               font-size: 8pt; overflow-wrap: break-word; }}
        table {{ width: 100%; border-collapse: collapse; margin: 1em 0; }}
        th, td {{ border: 1px solid #ccc; padding: 0.4em 0.6em; text-align: left;
                  font-size: 9pt; }}
        th {{ background: #f0f0f0; font-weight: bold; }}
        .entity-page {{ page-break-before: always; }}
        .entity-page:first-of-type {{ page-break-before: auto; }}
        .toc a {{ color: #000; text-decoration: none; }}
        .toc li {{ margin: 0.3em 0; }}
        .deprecated-warning {{ border: 2px solid #f59e0b; padding: 0.5em;
                                margin: 0.5em 0; background: #fef3c7; }}
        .kind-label {{ font-weight: bold; color: #555; text-transform: uppercase;
                       font-size: 9pt; }}
    </style>
</head>
<body>
{body}
</body>
</html>"""

    def _add_cover_page(self, html: str) -> str:
        """Insert a cover page at the beginning of the HTML document.

        Args:
            html: The existing HTML document string.

        Returns:
            HTML string with a cover page inserted after ``<body>``.
        """
        cover = f"""
<div class="cover-page" style="text-align: center; padding-top: 30%; page-break-after: always;">
    <h1 style="font-size: 28pt;">{self.config.project.name}</h1>
    <p style="font-size: 14pt; color: #666;">{self.config.project.description}</p>
    <p style="font-size: 12pt;">Version {self.config.project.version}</p>
    {
            f'<p style="font-size: 10pt; color: #888;">Author: {self.config.project.author}</p>'
            if self.config.project.author
            else ""
        }
    <p style="font-size: 9pt; color: #aaa; margin-top: 3em;">
        Generated by VeriScribe {get_version()}
    </p>
</div>
"""
        return html.replace("<body>", f"<body>\n{cover}", 1)

    def _render_entity_section(self, entity: DocumentedEntity) -> str:
        """Render a single entity as an HTML section for the PDF.

        Args:
            entity: The documented entity.

        Returns:
            An HTML string for this entity's section.
        """
        parts: list[str] = []
        parts.append(f'<div class="entity-page" id="{entity.anchor_id}">')
        parts.append(f'<h1><span class="kind-label">{entity.kind.value}</span> {entity.name}</h1>')

        if entity.deprecated:
            parts.append(
                f'<div class="deprecated-warning">Deprecated: {entity.deprecated_message}</div>'
            )

        if entity.brief:
            parts.append(f"<p><em>{_md(entity.brief)}</em></p>")

        if entity.description:
            parts.append(f"<div>{_md(entity.description)}</div>")

        # Render entity-specific sections
        parts.append(self._render_entity_details(entity))

        if entity.source_text:
            highlighted = self.highlighter.highlight(entity.source_text)
            parts.append(f"<h2>Source</h2>{highlighted}")

        parts.append("</div>")
        return "\n".join(parts)

    def _render_entity_details(self, entity: DocumentedEntity) -> str:
        """Render entity-type-specific detail sections.

        Args:
            entity: The documented entity.

        Returns:
            An HTML string with tables and sections specific to the entity type.
        """
        from veriscribe.model.classobj import ClassDoc
        from veriscribe.model.interface import InterfaceDoc
        from veriscribe.model.module import ModuleDoc
        from veriscribe.model.package import PackageDoc

        parts: list[str] = []

        if isinstance(entity, ModuleDoc):
            if entity.parameters:
                parts.append("<h2>Parameters</h2>")
                parts.append(self._render_param_table(entity.parameters))
            if entity.ports:
                parts.append("<h2>Ports</h2>")
                parts.append(self._render_port_table(entity.ports))
            if entity.pinout_svg:
                parts.append(f"<h2>Pin Diagram</h2>{entity.pinout_svg}")

        if isinstance(entity, ClassDoc):
            if entity.base_class:
                parts.append(f"<p>Extends: <strong>{entity.base_class}</strong></p>")
            if entity.properties:
                parts.append("<h2>Properties</h2>")
                parts.append(
                    "<table><thead><tr><th>Type</th><th>Name</th><th>Description</th>"
                    "</tr></thead><tbody>"
                )
                for prop in entity.properties:
                    parts.append(
                        f"<tr><td><code>{prop.type_str}</code></td>"
                        f"<td><code>{prop.name}</code></td>"
                        f"<td>{prop.brief}</td></tr>"
                    )
                parts.append("</tbody></table>")
            if entity.methods:
                parts.append("<h2>Methods</h2>")
                for method in entity.methods:
                    sig = f"{method.return_type or 'void'} {method.name}(...)"
                    parts.append(f"<h3><code>{sig}</code></h3>")
                    if method.brief:
                        parts.append(f"<p>{method.brief}</p>")
            if entity.uml_svg:
                parts.append(f"<h2>Class Diagram</h2>{entity.uml_svg}")

        if isinstance(entity, InterfaceDoc) and entity.modports:
            parts.append("<h2>Modports</h2>")
            for mp in entity.modports:
                parts.append(f"<h3>{mp.name}</h3>")
                if mp.brief:
                    parts.append(f"<p>{mp.brief}</p>")

        if isinstance(entity, PackageDoc):
            if entity.classes:
                parts.append("<h2>Classes</h2><ul>")
                for cls in entity.classes:
                    parts.append(f"<li>{cls.name}</li>")
                parts.append("</ul>")
            if entity.functions:
                parts.append("<h2>Functions</h2><ul>")
                for func in entity.functions:
                    parts.append(f"<li>{func.name}</li>")
                parts.append("</ul>")

        return "\n".join(parts)

    def _render_param_table(self, params: list[Any]) -> str:
        """Render a parameter table as HTML.

        Args:
            params: List of ParameterDoc objects.

        Returns:
            An HTML table string.
        """
        rows = [
            "<table><thead><tr><th>Name</th><th>Type</th><th>Default</th>"
            "<th>Description</th></tr></thead><tbody>"
        ]
        for p in params:
            default = f"<code>{p.default_value}</code>" if p.default_value else ""
            rows.append(
                f"<tr><td><code>{p.name}</code></td>"
                f"<td><code>{p.type_str}</code></td>"
                f"<td>{default}</td>"
                f"<td>{p.brief}</td></tr>"
            )
        rows.append("</tbody></table>")
        return "\n".join(rows)

    def _render_port_table(self, ports: list[Any]) -> str:
        """Render a port table as HTML.

        Args:
            ports: List of PortDoc objects.

        Returns:
            An HTML table string.
        """
        rows = [
            "<table><thead><tr><th>Direction</th><th>Name</th><th>Type</th>"
            "<th>Width</th><th>Description</th></tr></thead><tbody>"
        ]
        for p in ports:
            width = str(p.width) if p.width else ""
            rows.append(
                f"<tr><td>{p.direction}</td>"
                f"<td><code>{p.name}</code></td>"
                f"<td><code>{p.type_str}</code></td>"
                f"<td>{width}</td>"
                f"<td>{p.brief}</td></tr>"
            )
        rows.append("</tbody></table>")
        return "\n".join(rows)


def _md(text: str) -> str:
    """Convert Markdown text to HTML.

    Args:
        text: Markdown text.

    Returns:
        HTML string.
    """
    if not text:
        return ""
    result: str = md_lib.markdown(text, extensions=["fenced_code", "tables"])
    return result
