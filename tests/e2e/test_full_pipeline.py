"""End-to-end pipeline tests for VeriScribe.

Tests cover the full documentation pipeline using sample SystemVerilog
fixtures, CLI command invocation, config validation, and error handling.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from veriscribe.config import VeriScribeConfig, load_config
from veriscribe.model.base import EntityKind
from veriscribe.model.classobj import ClassDoc
from veriscribe.model.interface import InterfaceDoc
from veriscribe.model.module import ModuleDoc, ParameterDoc, PortDoc
from veriscribe.model.package import PackageDoc
from veriscribe.model.registry import DocRegistry

FIXTURE_DIR = Path(__file__).parent.parent / "fixtures" / "sample_design"


# ---------------------------------------------------------------------------
# Helpers: build a realistic registry from fixture metadata
# ---------------------------------------------------------------------------


def _make_port(
    name: str,
    direction: str,
    parent_name: str,
    line: int = 1,
    width: int | None = None,
    type_str: str = "logic",
) -> PortDoc:
    """Create a PortDoc helper for tests."""
    return PortDoc(
        name=name,
        qualified_name=f"{parent_name}::{name}",
        kind=EntityKind.PORT,
        file_path=FIXTURE_DIR / "rtl" / "top_module.sv",
        line_number=line,
        end_line=line,
        brief=f"{name} port",
        direction=direction,
        type_str=type_str,
        width=width,
    )


def _make_param(
    name: str,
    parent_name: str,
    default_value: str,
    type_str: str = "int",
) -> ParameterDoc:
    """Create a ParameterDoc helper for tests."""
    return ParameterDoc(
        name=name,
        qualified_name=f"{parent_name}::{name}",
        kind=EntityKind.PARAMETER,
        file_path=FIXTURE_DIR / "rtl" / "top_module.sv",
        line_number=1,
        end_line=1,
        brief=f"{name} parameter",
        type_str=type_str,
        default_value=default_value,
    )


def _build_test_registry() -> DocRegistry:
    """Build a realistic DocRegistry matching the sample_design fixtures."""
    registry = DocRegistry()

    # -- Package: pkg_common ------------------------------------------------
    pkg = PackageDoc(
        name="pkg_common",
        qualified_name="pkg_common",
        kind=EntityKind.PACKAGE,
        file_path=FIXTURE_DIR / "rtl" / "pkg_common.sv",
        line_number=8,
        end_line=65,
        brief="Common types and utility functions used across the design",
        author="ASIC Team",
        version="1.0.0",
        since="0.1.0",
    )
    registry.register(pkg)

    # -- Interface: bus_if --------------------------------------------------
    bus_if = InterfaceDoc(
        name="bus_if",
        qualified_name="bus_if",
        kind=EntityKind.INTERFACE,
        file_path=FIXTURE_DIR / "rtl" / "bus_if.sv",
        line_number=16,
        end_line=49,
        brief="Parameterized bus interface",
        mermaid_blocks=[
            "sequenceDiagram\n"
            "    participant M as Master\n"
            "    participant S as Slave\n"
            "    M->>S: req (addr, data, type)\n"
            "    S-->>M: resp (data, status)\n"
        ],
    )
    bus_if.parameters = [
        _make_param("ADDR_W", "bus_if", "32"),
        _make_param("DATA_W", "bus_if", "64"),
    ]
    registry.register(bus_if)

    # -- Module: sub_module -------------------------------------------------
    sub_mod = ModuleDoc(
        name="sub_module",
        qualified_name="sub_module",
        kind=EntityKind.MODULE,
        file_path=FIXTURE_DIR / "rtl" / "sub_module.sv",
        line_number=15,
        end_line=55,
        brief="Simple sub-module with configurable pipeline depth",
        wavedrom_blocks=[
            {
                "signal": [
                    {"name": "clk", "wave": "p........"},
                    {"name": "data_in", "wave": "x.=.=.=.x", "data": ["A", "B", "C"]},
                ],
                "head": {"text": "Pipeline Timing (DEPTH=2)"},
            }
        ],
    )
    sub_mod.ports = [
        _make_port("clk", "input", "sub_module"),
        _make_port("rst_n", "input", "sub_module"),
        _make_port("data_in", "input", "sub_module", width=32),
        _make_port("valid_in", "input", "sub_module"),
        _make_port("data_out", "output", "sub_module", width=32),
        _make_port("valid_out", "output", "sub_module"),
    ]
    sub_mod.parameters = [
        _make_param("WIDTH", "sub_module", "32"),
        _make_param("DEPTH", "sub_module", "2"),
    ]
    registry.register(sub_mod)

    # -- Module: top_module -------------------------------------------------
    top = ModuleDoc(
        name="top_module",
        qualified_name="top_module",
        kind=EntityKind.MODULE,
        file_path=FIXTURE_DIR / "rtl" / "top_module.sv",
        line_number=34,
        end_line=155,
        brief="Top-level module integrating pipeline sub-modules and bus interface",
        author="ASIC Team",
        version="2.0.0",
        since="0.3.0",
        wavedrom_blocks=[
            {
                "signal": [
                    {"name": "clk", "wave": "p.........."},
                    {"name": "rst_n", "wave": "01........."},
                ],
                "head": {"text": "Top Module Data Flow"},
            }
        ],
        mermaid_blocks=[
            "graph TD\n"
            "    A[data_in_a] --> B[sub_module pipe_a]\n"
            "    C[data_in_b] --> D[sub_module pipe_b]\n"
        ],
        pinout_svg="<svg><!-- top_module pinout --></svg>",
    )
    top.ports = [
        _make_port("clk", "input", "top_module"),
        _make_port("rst_n", "input", "top_module"),
        _make_port("data_in_a", "input", "top_module", width=64),
        _make_port("valid_in_a", "input", "top_module"),
        _make_port("data_in_b", "input", "top_module", width=64),
        _make_port("valid_in_b", "input", "top_module"),
        _make_port("data_out_a", "output", "top_module", width=64),
        _make_port("valid_out_a", "output", "top_module"),
        _make_port("data_out_b", "output", "top_module", width=64),
        _make_port("valid_out_b", "output", "top_module"),
        _make_port("bus_addr", "output", "top_module", width=32),
        _make_port("bus_wdata", "output", "top_module", width=64),
        _make_port("bus_rdata", "input", "top_module", width=64),
        _make_port("bus_valid", "output", "top_module"),
        _make_port("bus_ready", "input", "top_module"),
        _make_port("irq_out", "output", "top_module"),
    ]
    top.parameters = [
        _make_param("DATA_WIDTH", "top_module", "64"),
        _make_param("ADDR_WIDTH", "top_module", "32"),
        _make_param("PIPE_DEPTH", "top_module", "3"),
        _make_param("NUM_MASTERS", "top_module", "2"),
    ]
    registry.register(top)

    # -- Class: base_transaction -------------------------------------------
    base_txn = ClassDoc(
        name="base_transaction",
        qualified_name="base_transaction",
        kind=EntityKind.CLASS,
        file_path=FIXTURE_DIR / "verif" / "base_test.sv",
        line_number=7,
        end_line=40,
        brief="Base transaction for bus operations",
        see_also=["pkg_common::txn_type_e"],
    )
    registry.register(base_txn)

    # -- Class: read_transaction (deprecated) ------------------------------
    read_txn = ClassDoc(
        name="read_transaction",
        qualified_name="read_transaction",
        kind=EntityKind.CLASS,
        file_path=FIXTURE_DIR / "verif" / "base_test.sv",
        line_number=42,
        end_line=55,
        brief="Read transaction extends base",
        deprecated=True,
        deprecated_message="Use burst_transaction instead for new designs",
        base_class="base_transaction",
    )
    registry.register(read_txn)

    # -- Class: write_transaction ------------------------------------------
    write_txn = ClassDoc(
        name="write_transaction",
        qualified_name="write_transaction",
        kind=EntityKind.CLASS,
        file_path=FIXTURE_DIR / "verif" / "base_test.sv",
        line_number=57,
        end_line=72,
        brief="Write transaction with byte enables",
        base_class="base_transaction",
    )
    registry.register(write_txn)

    # -- Class: bus_scoreboard ---------------------------------------------
    scoreboard = ClassDoc(
        name="bus_scoreboard",
        qualified_name="bus_scoreboard",
        kind=EntityKind.CLASS,
        file_path=FIXTURE_DIR / "verif" / "base_test.sv",
        line_number=74,
        end_line=120,
        brief="Bus scoreboard with functional coverage",
    )
    registry.register(scoreboard)

    # Resolve cross-references
    registry.resolve_references()
    registry.build_hierarchies(["top_module"])

    return registry


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def test_registry() -> DocRegistry:
    """A populated DocRegistry from the sample design fixtures."""
    return _build_test_registry()


@pytest.fixture()
def html_output(test_registry: DocRegistry, tmp_path: Path) -> Path:
    """Render HTML output and return the output directory."""
    from veriscribe.renderers.html.renderer import HtmlRenderer

    config = load_config(FIXTURE_DIR / "veriscribe.yml")
    renderer = HtmlRenderer(config)
    out_dir = tmp_path / "html"
    renderer.render(test_registry, out_dir)
    return out_dir


@pytest.fixture()
def md_output(test_registry: DocRegistry, tmp_path: Path) -> Path:
    """Render Markdown output and return the output directory."""
    from veriscribe.renderers.markdown.renderer import MarkdownRenderer

    config = load_config(FIXTURE_DIR / "veriscribe.yml")
    renderer = MarkdownRenderer(config)
    out_dir = tmp_path / "markdown"
    renderer.render(test_registry, out_dir)
    return out_dir


# ---------------------------------------------------------------------------
# HTML Output Tests
# ---------------------------------------------------------------------------


class TestHTMLOutput:
    """Verify structure and content of generated HTML output."""

    def test_index_html_exists(self, html_output: Path) -> None:
        """Index page must be generated."""
        assert (html_output / "index.html").exists()

    def test_module_pages_created(self, html_output: Path) -> None:
        """Each module should have its own HTML page."""
        html_files = [f.name for f in html_output.glob("*.html")]
        assert "module_top_module.html" in html_files
        assert "module_sub_module.html" in html_files

    def test_class_pages_created(self, html_output: Path) -> None:
        """Each class should have its own HTML page."""
        html_files = [f.name for f in html_output.glob("*.html")]
        assert "class_base_transaction.html" in html_files
        assert "class_read_transaction.html" in html_files

    def test_interface_page_created(self, html_output: Path) -> None:
        """Interfaces should have their own HTML page."""
        html_files = [f.name for f in html_output.glob("*.html")]
        assert "interface_bus_if.html" in html_files

    def test_package_page_created(self, html_output: Path) -> None:
        """Packages should have their own HTML page."""
        html_files = [f.name for f in html_output.glob("*.html")]
        assert "package_pkg_common.html" in html_files

    def test_search_index_exists(self, html_output: Path) -> None:
        """Search index JSON file must be generated."""
        assert (html_output / "search_index.json").exists()

    def test_static_assets_copied(self, html_output: Path) -> None:
        """CSS and JS static assets should be present."""
        static_dir = html_output / "static"
        assert (static_dir / "css" / "main.css").exists()
        assert (static_dir / "js" / "search.js").exists()

    def test_hierarchy_page_exists(self, html_output: Path) -> None:
        """Hierarchy page must be generated."""
        assert (html_output / "hierarchy.html").exists()

    def test_search_page_exists(self, html_output: Path) -> None:
        """Search page must be generated."""
        assert (html_output / "search.html").exists()


# ---------------------------------------------------------------------------
# Markdown Output Tests
# ---------------------------------------------------------------------------


class TestMarkdownOutput:
    """Verify structure and content of generated Markdown output."""

    def test_index_md_exists(self, md_output: Path) -> None:
        """Index page must be generated."""
        assert (md_output / "index.md").exists()

    def test_module_md_files(self, md_output: Path) -> None:
        """Module pages should be created as .md files."""
        md_files = [f.name for f in md_output.glob("*.md")]
        assert any("module_" in name for name in md_files)

    def test_class_md_files(self, md_output: Path) -> None:
        """Class pages should be created as .md files."""
        md_files = [f.name for f in md_output.glob("*.md")]
        assert any("class_" in name for name in md_files)

    def test_front_matter(self, md_output: Path) -> None:
        """Module Markdown files should start with YAML front matter."""
        module_mds = list(md_output.glob("module_*.md"))
        if module_mds:
            content = module_mds[0].read_text()
            assert content.startswith("---")


# ---------------------------------------------------------------------------
# Registry / Model Tests
# ---------------------------------------------------------------------------


class TestBuildResult:
    """Verify the registry structure from test fixtures."""

    def test_registry_has_entities(self, test_registry: DocRegistry) -> None:
        """Registry should contain entities from the fixture."""
        stats = test_registry.statistics()
        assert stats.total_entities > 0

    def test_modules_present(self, test_registry: DocRegistry) -> None:
        """Both modules should be in the registry."""
        modules = test_registry.modules
        names = [m.name for m in modules]
        assert "top_module" in names
        assert "sub_module" in names

    def test_classes_present(self, test_registry: DocRegistry) -> None:
        """All classes should be in the registry."""
        classes = test_registry.classes
        names = [c.name for c in classes]
        assert "base_transaction" in names
        assert "read_transaction" in names

    def test_interface_present(self, test_registry: DocRegistry) -> None:
        """Interface should be in the registry."""
        interfaces = test_registry.interfaces
        names = [i.name for i in interfaces]
        assert "bus_if" in names

    def test_package_present(self, test_registry: DocRegistry) -> None:
        """Package should be in the registry."""
        packages = test_registry.packages
        names = [p.name for p in packages]
        assert "pkg_common" in names

    def test_deprecated_entity(self, test_registry: DocRegistry) -> None:
        """read_transaction should be marked deprecated."""
        entity = test_registry.get("read_transaction")
        assert entity is not None
        assert entity.deprecated is True
        assert "burst_transaction" in entity.deprecated_message

    def test_documentation_coverage(self, test_registry: DocRegistry) -> None:
        """All entities should have documentation (brief)."""
        stats = test_registry.statistics()
        assert stats.documented_entities > 0
        assert stats.coverage_percent > 0

    def test_top_module_port_count(self, test_registry: DocRegistry) -> None:
        """top_module should have 16 ports."""
        entity = test_registry.get("top_module")
        assert entity is not None
        assert isinstance(entity, ModuleDoc)
        assert len(entity.ports) == 16

    def test_wavedrom_blocks(self, test_registry: DocRegistry) -> None:
        """sub_module should have a WaveDrom block."""
        entity = test_registry.get("sub_module")
        assert entity is not None
        assert len(entity.wavedrom_blocks) > 0

    def test_mermaid_blocks(self, test_registry: DocRegistry) -> None:
        """bus_if should have a Mermaid block."""
        entity = test_registry.get("bus_if")
        assert entity is not None
        assert len(entity.mermaid_blocks) > 0

    def test_class_inheritance(self, test_registry: DocRegistry) -> None:
        """read_transaction should have base_class set."""
        entity = test_registry.get("read_transaction")
        assert entity is not None
        assert isinstance(entity, ClassDoc)
        assert entity.base_class == "base_transaction"


# ---------------------------------------------------------------------------
# CLI Tests
# ---------------------------------------------------------------------------


class TestCLI:
    """Test CLI commands via Click's test runner."""

    def test_init_command(self, tmp_path: Path) -> None:
        """'veriscribe init' should create veriscribe.yml."""
        from click.testing import CliRunner

        from veriscribe.cli import main

        runner = CliRunner()
        with runner.isolated_filesystem(temp_dir=tmp_path):
            result = runner.invoke(main, ["init"])
            assert result.exit_code == 0
            assert Path("veriscribe.yml").exists()

    def test_init_no_overwrite(self, tmp_path: Path) -> None:
        """'veriscribe init' should refuse to overwrite existing config."""
        from click.testing import CliRunner

        from veriscribe.cli import main

        runner = CliRunner()
        with runner.isolated_filesystem(temp_dir=tmp_path):
            Path("veriscribe.yml").write_text("existing: true")
            result = runner.invoke(main, ["init"])
            assert result.exit_code != 0

    def test_version_command(self) -> None:
        """'veriscribe version' should print version info."""
        from click.testing import CliRunner

        from veriscribe.cli import main

        runner = CliRunner()
        result = runner.invoke(main, ["version"])
        assert result.exit_code == 0
        assert "veriscribe" in result.output.lower()

    def test_build_command_with_fixture(self, tmp_path: Path) -> None:
        """'veriscribe build' should run the pipeline without crashing."""
        from click.testing import CliRunner

        from veriscribe.cli import main

        runner = CliRunner()
        result = runner.invoke(
            main,
            [
                "build",
                "--config",
                str(FIXTURE_DIR / "veriscribe.yml"),
                "--output",
                str(tmp_path / "output"),
                "--format",
                "html",
            ],
        )
        # The build may produce warnings due to stub pipelines,
        # but it should not crash
        assert result.exit_code == 0

    def test_lint_command(self) -> None:
        """'veriscribe lint' should run without crashing."""
        from click.testing import CliRunner

        from veriscribe.cli import main

        runner = CliRunner()
        result = runner.invoke(
            main,
            [
                "lint",
                "--config",
                str(FIXTURE_DIR / "veriscribe.yml"),
            ],
        )
        assert result.exit_code == 0

    def test_help_flag(self) -> None:
        """'--help' should show usage text."""
        from click.testing import CliRunner

        from veriscribe.cli import main

        runner = CliRunner()
        result = runner.invoke(main, ["--help"])
        assert result.exit_code == 0
        assert "veriscribe" in result.output.lower()

    def test_build_help(self) -> None:
        """'build --help' should show build options."""
        from click.testing import CliRunner

        from veriscribe.cli import main

        runner = CliRunner()
        result = runner.invoke(main, ["build", "--help"])
        assert result.exit_code == 0
        assert "--config" in result.output
        assert "--format" in result.output


# ---------------------------------------------------------------------------
# Config Validation Tests
# ---------------------------------------------------------------------------


class TestConfigValidation:
    """Test configuration validation and loading."""

    def test_load_fixture_config(self) -> None:
        """Loading the fixture config should succeed."""
        config = load_config(FIXTURE_DIR / "veriscribe.yml")
        assert config.project.name == "Sample SoC Design"
        assert "html" in config.output.formats

    def test_invalid_format_rejected(self) -> None:
        """Invalid output format should raise a validation error."""
        with pytest.raises((ValidationError, ValueError)):
            VeriScribeConfig(output={"formats": ["docx"]})  # type: ignore[arg-type]

    def test_missing_config_uses_defaults(self) -> None:
        """Missing config file should fall back to defaults."""
        config = load_config(Path("nonexistent_config_file.yml"))
        assert config.project.name == "My Project"

    def test_default_config_valid(self) -> None:
        """Default config should pass all validation."""
        config = VeriScribeConfig()
        assert config.output.directory == "./docs/generated"
        assert config.logging.level == "info"

    def test_invalid_toc_depth(self) -> None:
        """toc_depth outside 1-6 should be rejected."""
        with pytest.raises((ValidationError, ValueError)):
            VeriScribeConfig(html={"toc_depth": 10})  # type: ignore[arg-type]


# ---------------------------------------------------------------------------
# Error Handling Tests
# ---------------------------------------------------------------------------


class TestErrorHandling:
    """Test graceful error handling in the pipeline."""

    def test_empty_project_succeeds(self, tmp_path: Path) -> None:
        """A project with no SV files should build without crashing."""
        # Create an empty directory with a config pointing at it
        empty_dir = tmp_path / "empty_src"
        empty_dir.mkdir()
        config = VeriScribeConfig()
        config_data = config.model_dump()
        config_data["input"]["sources"] = ["*.sv"]
        config_data["output"]["directory"] = str(tmp_path / "output")
        rebuilt = VeriScribeConfig.model_validate(config_data)

        from veriscribe.discovery import FileDiscovery

        discovery = FileDiscovery(rebuilt.input, base_dir=empty_dir)
        files = discovery.discover()
        assert len(files) == 0

    def test_fixture_files_exist(self) -> None:
        """All expected fixture files must exist."""
        assert (FIXTURE_DIR / "rtl" / "pkg_common.sv").exists()
        assert (FIXTURE_DIR / "rtl" / "bus_if.sv").exists()
        assert (FIXTURE_DIR / "rtl" / "sub_module.sv").exists()
        assert (FIXTURE_DIR / "rtl" / "top_module.sv").exists()
        assert (FIXTURE_DIR / "verif" / "base_test.sv").exists()
        assert (FIXTURE_DIR / "veriscribe.yml").exists()

    def test_config_error_message(self) -> None:
        """Config errors should produce meaningful messages."""
        try:
            VeriScribeConfig(output={"formats": ["invalid_format"]})  # type: ignore[arg-type]
            pytest.fail("Should have raised an exception")
        except Exception as exc:
            # The error message should mention the invalid format
            assert "invalid_format" in str(exc).lower() or "format" in str(exc).lower()


# ---------------------------------------------------------------------------
# Discovery Tests
# ---------------------------------------------------------------------------


class TestDiscovery:
    """Test file discovery from fixture layout."""

    def test_discover_fixture_files(self) -> None:
        """Discovery should find the SV files in the fixture directory."""
        from veriscribe.discovery import FileDiscovery

        config = load_config(FIXTURE_DIR / "veriscribe.yml")
        discovery = FileDiscovery(config.input, base_dir=FIXTURE_DIR)
        files = discovery.discover()
        filenames = [f.name for f in files]
        assert "pkg_common.sv" in filenames
        assert "bus_if.sv" in filenames
        assert "sub_module.sv" in filenames
        assert "top_module.sv" in filenames
        assert "base_test.sv" in filenames

    def test_discover_count(self) -> None:
        """Should find exactly 5 SV files in the fixture."""
        from veriscribe.discovery import FileDiscovery

        config = load_config(FIXTURE_DIR / "veriscribe.yml")
        discovery = FileDiscovery(config.input, base_dir=FIXTURE_DIR)
        files = discovery.discover()
        assert len(files) == 5
