"""Tests for VeriScribe output renderers (HTML, PDF, Markdown).

Covers HTML rendering (index, module, class pages, nav tree, search index,
static asset copying, themes, SVG embedding, deprecation warnings),
PDF rendering (generation, cover page, empty registry), Markdown rendering
(valid output, front matter, relative links, diagram embedding),
syntax highlighting, and the search index builder.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from veriscribe.config import VeriScribeConfig
from veriscribe.model.base import EntityKind
from veriscribe.model.classobj import ClassDoc, ClassPropertyDoc
from veriscribe.model.function import ArgumentDoc, FunctionDoc
from veriscribe.model.interface import InterfaceDoc, ModportDoc
from veriscribe.model.module import ModuleDoc, ParameterDoc, PortDoc
from veriscribe.model.package import PackageDoc
from veriscribe.model.registry import DocRegistry
from veriscribe.renderers.base import get_renderer
from veriscribe.renderers.html.renderer import HtmlRenderer
from veriscribe.renderers.html.search_index import SearchIndexBuilder
from veriscribe.renderers.html.syntax_highlight import SVHighlighter
from veriscribe.renderers.markdown.renderer import MarkdownRenderer
from veriscribe.renderers.pdf.renderer import PdfRenderer

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture()
def config() -> VeriScribeConfig:
    """Create a default VeriScribeConfig for testing."""
    return VeriScribeConfig()


@pytest.fixture()
def registry() -> DocRegistry:
    """Create a DocRegistry with some sample entities for testing."""
    reg = DocRegistry()

    mod = ModuleDoc(
        name="my_module",
        qualified_name="my_module",
        kind=EntityKind.MODULE,
        file_path=Path("src/my_module.sv"),
        line_number=1,
        end_line=100,
        brief="A test module",
        description="Full description of my_module.",
        source_text="module my_module(\n  input clk,\n  output data\n);\nendmodule",
        ports=[
            PortDoc(
                name="clk",
                qualified_name="my_module.clk",
                kind=EntityKind.PORT,
                file_path=Path("src/my_module.sv"),
                line_number=2,
                end_line=2,
                direction="input",
                type_str="logic",
                width=1,
                brief="Clock input",
            ),
            PortDoc(
                name="data_out",
                qualified_name="my_module.data_out",
                kind=EntityKind.PORT,
                file_path=Path("src/my_module.sv"),
                line_number=3,
                end_line=3,
                direction="output",
                type_str="logic [7:0]",
                width=8,
                brief="Data output",
            ),
        ],
        parameters=[
            ParameterDoc(
                name="WIDTH",
                qualified_name="my_module.WIDTH",
                kind=EntityKind.PARAMETER,
                file_path=Path("src/my_module.sv"),
                line_number=1,
                end_line=1,
                type_str="int",
                default_value="8",
                brief="Data width",
            ),
        ],
        pinout_svg='<svg><text>Pinout</text></svg>',
    )
    reg.register(mod)

    cls = ClassDoc(
        name="my_class",
        qualified_name="pkg::my_class",
        kind=EntityKind.CLASS,
        file_path=Path("src/my_class.sv"),
        line_number=1,
        end_line=50,
        brief="A test class",
        description="Full description of my_class.",
        is_virtual=True,
        base_class=None,
        properties=[
            ClassPropertyDoc(
                name="count",
                qualified_name="pkg::my_class.count",
                kind=EntityKind.VARIABLE,
                file_path=Path("src/my_class.sv"),
                line_number=5,
                end_line=5,
                type_str="int",
                brief="Counter value",
            ),
        ],
        methods=[
            FunctionDoc(
                name="get_count",
                qualified_name="pkg::my_class.get_count",
                kind=EntityKind.FUNCTION,
                file_path=Path("src/my_class.sv"),
                line_number=10,
                end_line=15,
                return_type="int",
                brief="Return the count",
                arguments=[
                    ArgumentDoc(
                        name="offset",
                        qualified_name="pkg::my_class.get_count.offset",
                        kind=EntityKind.ARGUMENT,
                        file_path=Path("src/my_class.sv"),
                        line_number=10,
                        end_line=10,
                        direction="input",
                        type_str="int",
                        brief="Offset value",
                    ),
                ],
            ),
        ],
        uml_svg='<svg><text>UML</text></svg>',
    )
    reg.register(cls)

    pkg = PackageDoc(
        name="pkg",
        qualified_name="pkg",
        kind=EntityKind.PACKAGE,
        file_path=Path("src/pkg.sv"),
        line_number=1,
        end_line=30,
        brief="A test package",
    )
    reg.register(pkg)

    iface = InterfaceDoc(
        name="my_if",
        qualified_name="my_if",
        kind=EntityKind.INTERFACE,
        file_path=Path("src/my_if.sv"),
        line_number=1,
        end_line=20,
        brief="A test interface",
        modports=[
            ModportDoc(
                name="master",
                qualified_name="my_if.master",
                kind=EntityKind.MODPORT,
                file_path=Path("src/my_if.sv"),
                line_number=5,
                end_line=8,
                brief="Master modport",
                port_list=[
                    PortDoc(
                        name="addr",
                        qualified_name="my_if.master.addr",
                        kind=EntityKind.PORT,
                        file_path=Path("src/my_if.sv"),
                        line_number=6,
                        end_line=6,
                        direction="output",
                        type_str="logic [31:0]",
                    ),
                ],
            ),
        ],
    )
    reg.register(iface)

    return reg


@pytest.fixture()
def deprecated_registry() -> DocRegistry:
    """Create a DocRegistry with a deprecated entity."""
    reg = DocRegistry()
    mod = ModuleDoc(
        name="old_module",
        qualified_name="old_module",
        kind=EntityKind.MODULE,
        file_path=Path("src/old.sv"),
        line_number=1,
        end_line=10,
        brief="Old module",
        deprecated=True,
        deprecated_message="Use new_module instead.",
    )
    reg.register(mod)
    return reg


@pytest.fixture()
def empty_registry() -> DocRegistry:
    """Create an empty DocRegistry."""
    return DocRegistry()


# ---------------------------------------------------------------------------
# Test: HTML Renderer
# ---------------------------------------------------------------------------

class TestHtmlRenderer:
    """Tests for the HTML renderer."""

    def test_renders_index_page(
        self, config: VeriScribeConfig, registry: DocRegistry, tmp_path: Path
    ) -> None:
        """Index page should be generated and contain project name."""
        renderer = HtmlRenderer(config)
        result = renderer.render(registry, tmp_path)
        index = tmp_path / "index.html"
        assert index.exists()
        content = index.read_text(encoding="utf-8")
        assert config.project.name in content
        assert index in result.files_generated

    def test_renders_module_page(
        self, config: VeriScribeConfig, registry: DocRegistry, tmp_path: Path
    ) -> None:
        """Module page should exist and contain the module name."""
        renderer = HtmlRenderer(config)
        renderer.render(registry, tmp_path)
        mod_page = tmp_path / "module_my_module.html"
        assert mod_page.exists()
        content = mod_page.read_text(encoding="utf-8")
        assert "my_module" in content

    def test_renders_class_page(
        self, config: VeriScribeConfig, registry: DocRegistry, tmp_path: Path
    ) -> None:
        """Class page should exist and contain the class name."""
        renderer = HtmlRenderer(config)
        renderer.render(registry, tmp_path)
        cls_page = tmp_path / "class_my_class.html"
        assert cls_page.exists()
        content = cls_page.read_text(encoding="utf-8")
        assert "my_class" in content

    def test_nav_tree_structure(
        self, config: VeriScribeConfig, registry: DocRegistry
    ) -> None:
        """Nav tree should have groups for each entity kind present."""
        renderer = HtmlRenderer(config)
        nav = renderer._build_nav_tree(registry)
        titles = [g["title"] for g in nav]
        assert "Modules" in titles
        assert "Classes" in titles
        assert "Packages" in titles
        assert "Interfaces" in titles

    def test_search_index_generated(
        self, config: VeriScribeConfig, registry: DocRegistry, tmp_path: Path
    ) -> None:
        """Search index JSON should be generated when search is enabled."""
        renderer = HtmlRenderer(config)
        renderer.render(registry, tmp_path)
        search_idx = tmp_path / "search_index.json"
        assert search_idx.exists()

    def test_static_assets_copied(
        self, config: VeriScribeConfig, registry: DocRegistry, tmp_path: Path
    ) -> None:
        """Static CSS and JS files should be copied to output."""
        renderer = HtmlRenderer(config)
        renderer.render(registry, tmp_path)
        assert (tmp_path / "static" / "css" / "main.css").exists()
        assert (tmp_path / "static" / "js" / "nav.js").exists()

    def test_dark_theme_css_complete(
        self, config: VeriScribeConfig, registry: DocRegistry, tmp_path: Path
    ) -> None:
        """Dark theme CSS should be present in static output."""
        renderer = HtmlRenderer(config)
        renderer.render(registry, tmp_path)
        dark_css = tmp_path / "static" / "css" / "dark.css"
        assert dark_css.exists()
        content = dark_css.read_text(encoding="utf-8")
        assert 'data-theme="dark"' in content

    def test_pinout_svg_embedded(
        self, config: VeriScribeConfig, registry: DocRegistry, tmp_path: Path
    ) -> None:
        """Module page should embed pinout SVG if present."""
        renderer = HtmlRenderer(config)
        renderer.render(registry, tmp_path)
        content = (tmp_path / "module_my_module.html").read_text(encoding="utf-8")
        assert "<svg>" in content or "Pinout" in content

    def test_uml_svg_embedded(
        self, config: VeriScribeConfig, registry: DocRegistry, tmp_path: Path
    ) -> None:
        """Class page should embed UML SVG if present."""
        renderer = HtmlRenderer(config)
        renderer.render(registry, tmp_path)
        content = (tmp_path / "class_my_class.html").read_text(encoding="utf-8")
        assert "UML" in content

    def test_source_link_generated(
        self, config: VeriScribeConfig, registry: DocRegistry, tmp_path: Path
    ) -> None:
        """Module page should contain source code section when source_text is set."""
        renderer = HtmlRenderer(config)
        renderer.render(registry, tmp_path)
        content = (tmp_path / "module_my_module.html").read_text(encoding="utf-8")
        assert "Show source code" in content

    def test_deprecated_warning_shown(
        self,
        config: VeriScribeConfig,
        deprecated_registry: DocRegistry,
        tmp_path: Path,
    ) -> None:
        """Deprecated module page should display a deprecation warning."""
        renderer = HtmlRenderer(config)
        renderer.render(deprecated_registry, tmp_path)
        content = (tmp_path / "module_old_module.html").read_text(encoding="utf-8")
        assert "Deprecated" in content
        assert "new_module" in content

    def test_empty_registry(
        self, config: VeriScribeConfig, empty_registry: DocRegistry, tmp_path: Path
    ) -> None:
        """HTML renderer should not crash on an empty registry."""
        renderer = HtmlRenderer(config)
        result = renderer.render(empty_registry, tmp_path)
        assert (tmp_path / "index.html").exists()
        assert result.format == "html"

    def test_result_metadata(
        self, config: VeriScribeConfig, registry: DocRegistry, tmp_path: Path
    ) -> None:
        """RendererResult should contain meaningful metadata."""
        renderer = HtmlRenderer(config)
        result = renderer.render(registry, tmp_path)
        assert result.format == "html"
        assert result.duration_seconds > 0
        assert result.output_directory == tmp_path
        assert len(result.files_generated) > 0


# ---------------------------------------------------------------------------
# Test: PDF Renderer
# ---------------------------------------------------------------------------

class TestPdfRenderer:
    """Tests for the PDF renderer."""

    def test_pdf_render_html_generated(
        self, config: VeriScribeConfig, registry: DocRegistry
    ) -> None:
        """PDF renderer should produce valid print HTML."""
        renderer = PdfRenderer(config)
        html = renderer._render_print_html(registry)
        assert "<!DOCTYPE html>" in html
        assert "my_module" in html
        assert "my_class" in html

    def test_cover_page_included(
        self, config: VeriScribeConfig, registry: DocRegistry
    ) -> None:
        """Cover page should be inserted when configured."""
        renderer = PdfRenderer(config)
        html = renderer._render_print_html(registry)
        html_with_cover = renderer._add_cover_page(html)
        assert "cover-page" in html_with_cover
        assert config.project.name in html_with_cover

    def test_no_crash_on_empty_registry(
        self, config: VeriScribeConfig, empty_registry: DocRegistry, tmp_path: Path
    ) -> None:
        """PDF renderer should not crash on an empty registry."""
        renderer = PdfRenderer(config)
        html = renderer._render_print_html(empty_registry)
        assert "<!DOCTYPE html>" in html

    def test_toc_generated(
        self, config: VeriScribeConfig, registry: DocRegistry
    ) -> None:
        """Table of contents should be present in the print HTML."""
        renderer = PdfRenderer(config)
        html = renderer._render_print_html(registry)
        assert "Table of Contents" in html

    def test_deprecated_in_pdf(
        self, config: VeriScribeConfig, deprecated_registry: DocRegistry
    ) -> None:
        """Deprecated warning should appear in PDF output."""
        renderer = PdfRenderer(config)
        html = renderer._render_print_html(deprecated_registry)
        assert "Deprecated" in html
        assert "new_module" in html


# ---------------------------------------------------------------------------
# Test: Markdown Renderer
# ---------------------------------------------------------------------------

class TestMarkdownRenderer:
    """Tests for the Markdown renderer."""

    def test_module_markdown_valid(
        self, config: VeriScribeConfig, registry: DocRegistry, tmp_path: Path
    ) -> None:
        """Module Markdown file should be generated with correct content."""
        renderer = MarkdownRenderer(config)
        renderer.render(registry, tmp_path)
        md_path = tmp_path / "module_my_module.md"
        assert md_path.exists()
        content = md_path.read_text(encoding="utf-8")
        assert "# Module: my_module" in content
        assert "A test module" in content

    def test_front_matter_included(
        self, config: VeriScribeConfig, registry: DocRegistry, tmp_path: Path
    ) -> None:
        """YAML front matter should be present when configured."""
        renderer = MarkdownRenderer(config)
        renderer.render(registry, tmp_path)
        content = (tmp_path / "module_my_module.md").read_text(encoding="utf-8")
        assert "---" in content
        assert "title:" in content

    def test_relative_links_work(
        self, config: VeriScribeConfig, registry: DocRegistry, tmp_path: Path
    ) -> None:
        """Index should contain relative links to entity files."""
        renderer = MarkdownRenderer(config)
        renderer.render(registry, tmp_path)
        content = (tmp_path / "index.md").read_text(encoding="utf-8")
        assert "(module_my_module.md)" in content
        assert "(class_my_class.md)" in content

    def test_diagram_embedding(
        self, config: VeriScribeConfig, registry: DocRegistry, tmp_path: Path
    ) -> None:
        """Module with pinout SVG should embed it in Markdown."""
        renderer = MarkdownRenderer(config)
        renderer.render(registry, tmp_path)
        content = (tmp_path / "module_my_module.md").read_text(encoding="utf-8")
        assert "<details>" in content or "<svg>" in content

    def test_class_markdown(
        self, config: VeriScribeConfig, registry: DocRegistry, tmp_path: Path
    ) -> None:
        """Class Markdown should be generated with properties and methods."""
        renderer = MarkdownRenderer(config)
        renderer.render(registry, tmp_path)
        content = (tmp_path / "class_my_class.md").read_text(encoding="utf-8")
        assert "# Class: my_class" in content
        assert "Properties" in content
        assert "Methods" in content

    def test_empty_registry(
        self, config: VeriScribeConfig, empty_registry: DocRegistry, tmp_path: Path
    ) -> None:
        """Markdown renderer should not crash on an empty registry."""
        renderer = MarkdownRenderer(config)
        result = renderer.render(empty_registry, tmp_path)
        assert (tmp_path / "index.md").exists()
        assert result.format == "markdown"

    def test_interface_markdown(
        self, config: VeriScribeConfig, registry: DocRegistry, tmp_path: Path
    ) -> None:
        """Interface Markdown should include modport info."""
        renderer = MarkdownRenderer(config)
        renderer.render(registry, tmp_path)
        content = (tmp_path / "interface_my_if.md").read_text(encoding="utf-8")
        assert "Interface: my_if" in content
        assert "master" in content


# ---------------------------------------------------------------------------
# Test: Syntax Highlighter
# ---------------------------------------------------------------------------

class TestSyntaxHighlighter:
    """Tests for the SystemVerilog syntax highlighter."""

    def test_module_keyword_highlighted(self) -> None:
        """The 'module' keyword should appear in highlighted output."""
        hl = SVHighlighter("monokai")
        result = hl.highlight("module my_mod;")
        assert "module" in result
        assert "<" in result  # Has HTML tags

    def test_type_keywords(self) -> None:
        """Type keywords like 'logic' should be highlighted."""
        hl = SVHighlighter("monokai")
        result = hl.highlight("logic [7:0] data;")
        assert "logic" in result

    def test_inline_fragment(self) -> None:
        """Inline highlighting should not wrap in a div."""
        hl = SVHighlighter("monokai")
        result = hl.highlight_inline("input clk")
        assert "input" in result
        assert result.strip()  # Not empty

    def test_empty_source(self) -> None:
        """Empty source should return empty string."""
        hl = SVHighlighter("monokai")
        assert hl.highlight("") == ""
        assert hl.highlight_inline("") == ""

    def test_get_css(self) -> None:
        """CSS output should contain the highlight class."""
        hl = SVHighlighter("monokai")
        css = hl.get_css()
        assert ".highlight" in css


# ---------------------------------------------------------------------------
# Test: Search Index
# ---------------------------------------------------------------------------

class TestSearchIndex:
    """Tests for the Lunr.js search index builder."""

    def test_all_entities_indexed(self, registry: DocRegistry) -> None:
        """All registry entities should appear in the search index."""
        builder = SearchIndexBuilder()
        index = builder.build(registry)
        names = {doc["name"] for doc in index["documents"]}
        assert "my_module" in names
        assert "my_class" in names
        assert "pkg" in names
        assert "my_if" in names

    def test_field_boosts(self, registry: DocRegistry) -> None:
        """Field boosts should be configured as name:10, brief:5, description:1."""
        builder = SearchIndexBuilder()
        index = builder.build(registry)
        fields = {f["name"]: f["boost"] for f in index["fields"]}
        assert fields["name"] == 10
        assert fields["brief"] == 5
        assert fields["description"] == 1

    def test_write_json(self, registry: DocRegistry, tmp_path: Path) -> None:
        """Search index should be written to a JSON file."""
        builder = SearchIndexBuilder()
        index = builder.build(registry)
        path = builder.write(index, tmp_path)
        assert path.exists()
        assert path.name == "search_index.json"

    def test_empty_registry_index(self, empty_registry: DocRegistry) -> None:
        """Empty registry should produce an index with no documents."""
        builder = SearchIndexBuilder()
        index = builder.build(empty_registry)
        assert len(index["documents"]) == 0


# ---------------------------------------------------------------------------
# Test: get_renderer factory
# ---------------------------------------------------------------------------

class TestGetRenderer:
    """Tests for the renderer factory."""

    def test_get_html_renderer(self, config: VeriScribeConfig) -> None:
        """Factory should return HtmlRenderer for 'html'."""
        renderer = get_renderer("html", config)
        assert isinstance(renderer, HtmlRenderer)

    def test_get_pdf_renderer(self, config: VeriScribeConfig) -> None:
        """Factory should return PdfRenderer for 'pdf'."""
        renderer = get_renderer("pdf", config)
        assert isinstance(renderer, PdfRenderer)

    def test_get_markdown_renderer(self, config: VeriScribeConfig) -> None:
        """Factory should return MarkdownRenderer for 'markdown'."""
        renderer = get_renderer("markdown", config)
        assert isinstance(renderer, MarkdownRenderer)

    def test_unknown_format_raises(self, config: VeriScribeConfig) -> None:
        """Unknown format should raise KeyError."""
        with pytest.raises(KeyError):
            get_renderer("docx", config)
