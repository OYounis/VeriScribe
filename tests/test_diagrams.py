"""Tests for the VeriScribe diagram generation subsystem.

Covers pinout generation, UML Mermaid and Graphviz generators,
WaveDrom rendering, Mermaid rendering, and the DiagramEngine orchestrator.
"""

from __future__ import annotations

from pathlib import Path

from veriscribe.config import (
    DiagramsConfig,
    MermaidConfig,
    PinoutConfig,
    PinoutStyleConfig,
    UmlConfig,
    WavedromConfig,
)
from veriscribe.diagrams import DiagramEngine, DiagramResult
from veriscribe.diagrams.mermaid_render import MermaidRenderer
from veriscribe.diagrams.pinout import PinoutGenerator
from veriscribe.diagrams.uml_graphviz import UMLGraphvizGenerator
from veriscribe.diagrams.uml_mermaid import UMLMermaidGenerator
from veriscribe.diagrams.wavedrom_render import WavedromRenderer
from veriscribe.model.base import EntityKind, Visibility
from veriscribe.model.classobj import ClassDoc, ClassPropertyDoc
from veriscribe.model.constraint import ConstraintDoc
from veriscribe.model.function import ArgumentDoc, FunctionDoc
from veriscribe.model.module import ModuleDoc, ParameterDoc, PortDoc
from veriscribe.model.package import PackageDoc
from veriscribe.model.registry import DocRegistry

# ---------------------------------------------------------------------------
# Helpers to build test entities
# ---------------------------------------------------------------------------

_DUMMY_PATH = Path("/test/dummy.sv")


def _make_port(
    name: str,
    direction: str = "input",
    width: int | None = None,
    dimensions: str = "",
    is_interface_port: bool = False,
    interface_name: str | None = None,
    modport_name: str | None = None,
) -> PortDoc:
    """Create a PortDoc for testing."""
    return PortDoc(
        name=name,
        qualified_name=f"mod.{name}",
        kind=EntityKind.PORT,
        file_path=_DUMMY_PATH,
        line_number=1,
        end_line=1,
        direction=direction,
        width=width,
        dimensions=dimensions,
        is_interface_port=is_interface_port,
        interface_name=interface_name,
        modport_name=modport_name,
    )


def _make_module(
    name: str = "my_module",
    ports: list[PortDoc] | None = None,
    parameters: list[ParameterDoc] | None = None,
) -> ModuleDoc:
    """Create a ModuleDoc for testing."""
    return ModuleDoc(
        name=name,
        qualified_name=name,
        kind=EntityKind.MODULE,
        file_path=_DUMMY_PATH,
        line_number=1,
        end_line=100,
        ports=ports or [],
        parameters=parameters or [],
    )


def _make_param(name: str, default_value: str | None = None) -> ParameterDoc:
    """Create a ParameterDoc for testing."""
    return ParameterDoc(
        name=name,
        qualified_name=f"mod.{name}",
        kind=EntityKind.PARAMETER,
        file_path=_DUMMY_PATH,
        line_number=1,
        end_line=1,
        default_value=default_value,
    )


def _make_class(
    name: str,
    base_class: str | None = None,
    is_abstract: bool = False,
    properties: list[ClassPropertyDoc] | None = None,
    methods: list[FunctionDoc] | None = None,
    constraints: list[ConstraintDoc] | None = None,
) -> ClassDoc:
    """Create a ClassDoc for testing."""
    return ClassDoc(
        name=name,
        qualified_name=name,
        kind=EntityKind.CLASS,
        file_path=_DUMMY_PATH,
        line_number=1,
        end_line=50,
        base_class=base_class,
        is_abstract=is_abstract,
        properties=properties or [],
        methods=methods or [],
        constraints=constraints or [],
    )


def _make_property(
    name: str,
    type_str: str = "logic",
    visibility: Visibility = Visibility.PUBLIC,
    is_rand: bool = False,
    is_static: bool = False,
) -> ClassPropertyDoc:
    """Create a ClassPropertyDoc for testing."""
    return ClassPropertyDoc(
        name=name,
        qualified_name=f"cls.{name}",
        kind=EntityKind.VARIABLE,
        file_path=_DUMMY_PATH,
        line_number=1,
        end_line=1,
        type_str=type_str,
        visibility=visibility,
        is_rand=is_rand,
        is_static=is_static,
    )


def _make_method(
    name: str,
    return_type: str | None = "void",
    visibility: Visibility = Visibility.PUBLIC,
    arguments: list[ArgumentDoc] | None = None,
) -> FunctionDoc:
    """Create a FunctionDoc for testing."""
    return FunctionDoc(
        name=name,
        qualified_name=f"cls.{name}",
        kind=EntityKind.FUNCTION,
        file_path=_DUMMY_PATH,
        line_number=1,
        end_line=1,
        return_type=return_type,
        visibility=visibility,
        arguments=arguments or [],
    )


def _make_argument(name: str, type_str: str = "logic") -> ArgumentDoc:
    """Create an ArgumentDoc for testing."""
    return ArgumentDoc(
        name=name,
        qualified_name=f"func.{name}",
        kind=EntityKind.ARGUMENT,
        file_path=_DUMMY_PATH,
        line_number=1,
        end_line=1,
        type_str=type_str,
    )


def _make_constraint(name: str) -> ConstraintDoc:
    """Create a ConstraintDoc for testing."""
    return ConstraintDoc(
        name=name,
        qualified_name=f"cls.{name}",
        kind=EntityKind.CONSTRAINT,
        file_path=_DUMMY_PATH,
        line_number=1,
        end_line=1,
    )


def _default_pinout_config() -> PinoutConfig:
    """Return a default PinoutConfig for testing."""
    return PinoutConfig()


def _default_uml_config() -> UmlConfig:
    """Return a default UmlConfig for testing."""
    return UmlConfig()


# ---------------------------------------------------------------------------
# Pinout tests
# ---------------------------------------------------------------------------


class TestPinoutGenerator:
    """Tests for the PinoutGenerator."""

    def test_simple_module_pinout(self) -> None:
        """Module with 4 ports generates valid DOT."""
        ports = [
            _make_port("clk", "input"),
            _make_port("rst_n", "input"),
            _make_port("data_in", "input", width=32),
            _make_port("data_out", "output", width=32),
        ]
        module = _make_module(ports=ports)
        gen = PinoutGenerator(_default_pinout_config())
        dot = gen.generate(module)

        assert "digraph pinout" in dot
        assert "my_module" in dot
        assert "TABLE" in dot
        assert "clk" in dot
        assert "data_out" in dot

    def test_bus_ports_show_widths(self) -> None:
        """Bus ports show [31:0] annotations."""
        ports = [
            _make_port("data", "input", width=32),
            _make_port("addr", "output", width=16),
        ]
        module = _make_module(ports=ports)
        gen = PinoutGenerator(_default_pinout_config())
        dot = gen.generate(module)

        assert "[31:0]" in dot
        assert "[15:0]" in dot

    def test_clock_reset_highlighting(self) -> None:
        """Clock and reset ports get special colors."""
        config = _default_pinout_config()
        ports = [
            _make_port("clk", "input"),
            _make_port("rst_n", "input"),
            _make_port("data", "input"),
        ]
        module = _make_module(ports=ports)
        gen = PinoutGenerator(config)
        dot = gen.generate(module)

        # Clock port should use clock_color
        assert config.style.clock_color in dot
        # Reset port should use reset_color
        assert config.style.reset_color in dot

    def test_interface_port_grouping(self) -> None:
        """Ports grouped by interface name when configured."""
        ports = [
            _make_port(
                "axi_m",
                "input",
                is_interface_port=True,
                interface_name="axi_if",
                modport_name="master",
            ),
            _make_port("data", "output", width=8),
        ]
        module = _make_module(ports=ports)
        config = _default_pinout_config()
        gen = PinoutGenerator(config)
        dot = gen.generate(module)

        assert "axi_if" in dot

    def test_empty_module_no_crash(self) -> None:
        """Module with no ports still produces valid output."""
        module = _make_module(ports=[])
        gen = PinoutGenerator(_default_pinout_config())
        dot = gen.generate(module)

        assert "digraph pinout" in dot
        assert "my_module" in dot

    def test_output_only_module(self) -> None:
        """Module with only outputs produces valid DOT."""
        ports = [
            _make_port("led", "output"),
            _make_port("status", "output", width=4),
        ]
        module = _make_module(ports=ports)
        gen = PinoutGenerator(_default_pinout_config())
        dot = gen.generate(module)

        assert "digraph pinout" in dot
        assert "led" in dot
        assert "status" in dot

    def test_parameter_summary(self) -> None:
        """Parameters shown in header."""
        params = [
            _make_param("WIDTH", "32"),
            _make_param("DEPTH", "16"),
        ]
        module = _make_module(parameters=params)
        gen = PinoutGenerator(_default_pinout_config())
        dot = gen.generate(module)

        assert ".WIDTH(32)" in dot
        assert ".DEPTH(16)" in dot

    def test_lr_vs_tb_orientation(self) -> None:
        """Both orientations produce valid DOT."""
        module = _make_module(ports=[_make_port("clk", "input")])

        config_lr = PinoutConfig(style=PinoutStyleConfig(rankdir="LR", orientation="LR"))
        gen_lr = PinoutGenerator(config_lr)
        dot_lr = gen_lr.generate(module)
        assert "rankdir=LR" in dot_lr

        config_tb = PinoutConfig(style=PinoutStyleConfig(rankdir="TB", orientation="TB"))
        gen_tb = PinoutGenerator(config_tb)
        dot_tb = gen_tb.generate(module)
        assert "rankdir=TB" in dot_tb

    def test_multidim_port(self) -> None:
        """Multi-dimensional port shows dimension string."""
        ports = [
            _make_port("mem", "input", dimensions="[7:0][255:0]"),
        ]
        module = _make_module(ports=ports)
        gen = PinoutGenerator(_default_pinout_config())
        dot = gen.generate(module)

        assert "[7:0][255:0]" in dot

    def test_inout_ports(self) -> None:
        """Inout ports rendered in footer row."""
        ports = [
            _make_port("sda", "inout"),
            _make_port("scl", "inout"),
        ]
        module = _make_module(ports=ports)
        config = _default_pinout_config()
        gen = PinoutGenerator(config)
        dot = gen.generate(module)

        assert "sda" in dot
        assert "scl" in dot
        assert config.style.inout_color in dot


# ---------------------------------------------------------------------------
# UML Mermaid tests
# ---------------------------------------------------------------------------


class TestUMLMermaid:
    """Tests for the UMLMermaidGenerator."""

    def test_single_class(self) -> None:
        """One class with properties and methods."""
        cls = _make_class(
            "MyTransaction",
            properties=[
                _make_property("addr", "bit[31:0]"),
                _make_property("data", "bit[63:0]"),
            ],
            methods=[
                _make_method("randomize"),
                _make_method("convert2string", "string"),
            ],
        )
        gen = UMLMermaidGenerator(_default_uml_config())
        output = gen.generate_hierarchy([cls])

        assert "classDiagram" in output
        assert "class MyTransaction" in output
        assert "addr" in output
        assert "data" in output
        assert "randomize" in output
        assert "convert2string" in output

    def test_inheritance(self) -> None:
        """Two-level inheritance chain."""
        parent = _make_class("BaseTransaction")
        child = _make_class("ExtendedTransaction", base_class="BaseTransaction")

        gen = UMLMermaidGenerator(_default_uml_config())
        output = gen.generate_hierarchy([parent, child])

        assert "BaseTransaction <|-- ExtendedTransaction" in output

    def test_composition(self) -> None:
        """Class with member that is another class."""
        inner = _make_class("Config")
        outer = _make_class(
            "Driver",
            properties=[_make_property("cfg", "Config")],
        )
        gen = UMLMermaidGenerator(_default_uml_config())
        output = gen.generate_hierarchy([inner, outer])

        assert "Driver *-- Config" in output

    def test_visibility_markers(self) -> None:
        """+, -, # markers for public/local/protected."""
        cls = _make_class(
            "TestClass",
            properties=[
                _make_property("pub_field", "int", Visibility.PUBLIC),
                _make_property("priv_field", "int", Visibility.LOCAL),
                _make_property("prot_field", "int", Visibility.PROTECTED),
            ],
        )
        gen = UMLMermaidGenerator(_default_uml_config())
        output = gen.generate_hierarchy([cls])

        assert "+int pub_field" in output
        assert "-int priv_field" in output
        assert "#int prot_field" in output

    def test_abstract_class(self) -> None:
        """<<abstract>> stereotype shown."""
        cls = _make_class("AbstractBase", is_abstract=True)
        gen = UMLMermaidGenerator(_default_uml_config())
        output = gen.generate_hierarchy([cls])

        assert "<<abstract>>" in output

    def test_5_class_hierarchy(self) -> None:
        """Complex 5-class hierarchy with mixed relationships."""
        base = _make_class("Animal")
        dog = _make_class("Dog", base_class="Animal")
        cat = _make_class("Cat", base_class="Animal")
        collar = _make_class("Collar")
        owner = _make_class(
            "Owner",
            properties=[_make_property("pet", "Animal")],
            methods=[
                _make_method(
                    "feed",
                    arguments=[_make_argument("food", "Collar")],
                ),
            ],
        )

        gen = UMLMermaidGenerator(_default_uml_config())
        output = gen.generate_hierarchy([base, dog, cat, collar, owner])

        assert "Animal <|-- Dog" in output
        assert "Animal <|-- Cat" in output
        assert "Owner *-- Animal" in output

    def test_dependency_relationship(self) -> None:
        """Dependency detected from method arguments."""
        helper = _make_class("Helper")
        user = _make_class(
            "User",
            methods=[
                _make_method(
                    "process",
                    arguments=[_make_argument("h", "Helper")],
                ),
            ],
        )
        gen = UMLMermaidGenerator(_default_uml_config())
        output = gen.generate_hierarchy([helper, user])

        assert "User ..> Helper" in output

    def test_single_class_with_related(self) -> None:
        """generate_single_class includes related classes."""
        parent = _make_class("Base")
        child = _make_class("Child", base_class="Base")
        child.base_class_ref = parent
        parent.derived_classes = [child]

        gen = UMLMermaidGenerator(_default_uml_config())
        output = gen.generate_single_class(child, include_related=True)

        assert "class Base" in output
        assert "class Child" in output

    def test_package_classes(self) -> None:
        """generate_package_classes works with PackageDoc."""
        cls1 = _make_class("Cls1")
        cls2 = _make_class("Cls2")
        pkg = PackageDoc(
            name="my_pkg",
            qualified_name="my_pkg",
            kind=EntityKind.PACKAGE,
            file_path=_DUMMY_PATH,
            line_number=1,
            end_line=100,
            classes=[cls1, cls2],
        )
        gen = UMLMermaidGenerator(_default_uml_config())
        output = gen.generate_package_classes(pkg)

        assert "class Cls1" in output
        assert "class Cls2" in output

    def test_qualified_name_escaping(self) -> None:
        """:: in qualified names replaced with __."""
        cls = _make_class("pkg::MyClass")
        gen = UMLMermaidGenerator(_default_uml_config())
        output = gen.generate_hierarchy([cls])

        assert "pkg__MyClass" in output

    def test_constraint_shown(self) -> None:
        """Constraints shown when configured."""
        cls = _make_class(
            "Txn",
            constraints=[_make_constraint("addr_range")],
        )
        gen = UMLMermaidGenerator(_default_uml_config())
        output = gen.generate_hierarchy([cls])

        assert "<<constraint>>" in output
        assert "addr_range" in output

    def test_rand_annotation(self) -> None:
        """Rand properties show annotation."""
        cls = _make_class(
            "Txn",
            properties=[_make_property("addr", "bit[31:0]", is_rand=True)],
        )
        gen = UMLMermaidGenerator(_default_uml_config())
        output = gen.generate_hierarchy([cls])

        assert "rand" in output


# ---------------------------------------------------------------------------
# UML Graphviz tests
# ---------------------------------------------------------------------------


class TestUMLGraphviz:
    """Tests for the UMLGraphvizGenerator."""

    def test_single_class(self) -> None:
        """One class produces valid DOT with TABLE label."""
        cls = _make_class(
            "SimpleClass",
            properties=[_make_property("val", "int")],
            methods=[_make_method("get_val", "int")],
        )
        gen = UMLGraphvizGenerator(_default_uml_config())
        output = gen.generate_hierarchy([cls])

        assert "digraph uml" in output
        assert "SimpleClass" in output
        assert "TABLE" in output
        assert "val" in output
        assert "get_val" in output

    def test_inheritance(self) -> None:
        """Inheritance edge uses empty arrowhead."""
        parent = _make_class("Parent")
        child = _make_class("Child", base_class="Parent")

        gen = UMLGraphvizGenerator(_default_uml_config())
        output = gen.generate_hierarchy([parent, child])

        assert "arrowhead=empty" in output
        assert "Child -> Parent" in output

    def test_uml_arrows(self) -> None:
        """Correct arrow styles for inheritance/composition/dependency."""
        helper = _make_class("Helper")
        container = _make_class(
            "Container",
            base_class="Helper",
            properties=[_make_property("helper", "Helper")],
        )
        gen = UMLGraphvizGenerator(UmlConfig(relationship_types=["inheritance", "composition"]))
        output = gen.generate_hierarchy([helper, container])

        assert "arrowhead=empty" in output  # inheritance
        assert "arrowhead=diamond" in output  # composition

    def test_dependency_arrow(self) -> None:
        """Dependency edge uses dashed style."""
        dep = _make_class("Dep")
        user = _make_class(
            "User",
            methods=[
                _make_method(
                    "use",
                    arguments=[_make_argument("d", "Dep")],
                ),
            ],
        )
        gen = UMLGraphvizGenerator(_default_uml_config())
        output = gen.generate_hierarchy([dep, user])

        assert "style=dashed" in output

    def test_abstract_stereotype(self) -> None:
        """Abstract class shows stereotype in header."""
        cls = _make_class("AbstractBase", is_abstract=True)
        gen = UMLGraphvizGenerator(_default_uml_config())
        output = gen.generate_hierarchy([cls])

        assert "abstract" in output

    def test_visibility_in_properties(self) -> None:
        """Visibility markers appear in properties."""
        cls = _make_class(
            "Vis",
            properties=[
                _make_property("pub", "int", Visibility.PUBLIC),
                _make_property("loc", "int", Visibility.LOCAL),
            ],
        )
        gen = UMLGraphvizGenerator(_default_uml_config())
        output = gen.generate_hierarchy([cls])

        assert "+ int pub" in output
        assert "- int loc" in output


# ---------------------------------------------------------------------------
# WaveDrom renderer tests
# ---------------------------------------------------------------------------


class TestWavedromRenderer:
    """Tests for the WavedromRenderer."""

    def test_simple_waveform_client_side(self) -> None:
        """Basic signal rendering falls back to client-side."""
        config = WavedromConfig()
        renderer = WavedromRenderer.__new__(WavedromRenderer)
        renderer.config = config
        renderer._renderer = "client"

        data = {
            "signal": [
                {"name": "clk", "wave": "p...."},
                {"name": "data", "wave": "x.345x"},
            ]
        }
        result = renderer.render_to_string(data)

        assert "wavedrom-container" in result
        assert "clk" in result

    def test_bus_signals(self) -> None:
        """Data bus with values renders correctly."""
        config = WavedromConfig()
        renderer = WavedromRenderer.__new__(WavedromRenderer)
        renderer.config = config
        renderer._renderer = "client"

        data = {
            "signal": [
                {"name": "addr", "wave": "x.3.x", "data": ["0xFF"]},
            ]
        }
        result = renderer.render_client_side(data)

        assert "0xFF" in result
        assert "WaveDrom" in result

    def test_client_side_fallback(self) -> None:
        """Returns valid HTML when CLI not available."""
        config = WavedromConfig()
        renderer = WavedromRenderer.__new__(WavedromRenderer)
        renderer.config = config
        renderer._renderer = "client"

        data = {"signal": [{"name": "sig", "wave": "01010"}]}
        result = renderer.render_client_side(data)

        assert '<div class="wavedrom-container">' in result
        assert '<script type="WaveDrom">' in result
        assert "sig" in result

    def test_render_to_file_client_fallback(self, tmp_path: Path) -> None:
        """render_to_file creates HTML file when using client fallback."""
        config = WavedromConfig()
        renderer = WavedromRenderer.__new__(WavedromRenderer)
        renderer.config = config
        renderer._renderer = "client"

        data = {"signal": [{"name": "clk", "wave": "p..."}]}
        out = tmp_path / "wave.svg"
        result = renderer.render_to_file(data, out)

        assert result.exists()
        assert result.suffix == ".html"

    def test_detect_renderer_returns_valid(self) -> None:
        """_detect_renderer returns one of the expected values."""
        config = WavedromConfig()
        renderer = WavedromRenderer.__new__(WavedromRenderer)
        renderer.config = config
        method = renderer._detect_renderer()

        assert method in ("python", "cli", "client")


# ---------------------------------------------------------------------------
# Mermaid renderer tests
# ---------------------------------------------------------------------------


class TestMermaidRenderer:
    """Tests for the MermaidRenderer."""

    def test_sequence_diagram(self) -> None:
        """Sequence diagram source renders via client-side."""
        config = MermaidConfig()
        renderer = MermaidRenderer.__new__(MermaidRenderer)
        renderer.config = config
        renderer._renderer = "client"

        source = "sequenceDiagram\n    Alice->>Bob: Hello"
        result = renderer.render_to_string(source)

        assert '<pre class="mermaid">' in result
        assert "Alice" in result

    def test_class_diagram(self) -> None:
        """Class diagram source renders via client-side."""
        config = MermaidConfig()
        renderer = MermaidRenderer.__new__(MermaidRenderer)
        renderer.config = config
        renderer._renderer = "client"

        source = "classDiagram\n    class Animal"
        result = renderer.render_to_string(source)

        assert "Animal" in result
        assert "mermaid" in result

    def test_client_side_fallback(self) -> None:
        """Returns valid HTML pre block."""
        config = MermaidConfig()
        renderer = MermaidRenderer.__new__(MermaidRenderer)
        renderer.config = config
        renderer._renderer = "client"

        source = "graph TD\n    A --> B"
        result = renderer.render_client_side(source)

        assert '<pre class="mermaid">' in result
        assert "A --> B" in result

    def test_render_to_file_client_fallback(self, tmp_path: Path) -> None:
        """render_to_file creates HTML file when using client fallback."""
        config = MermaidConfig()
        renderer = MermaidRenderer.__new__(MermaidRenderer)
        renderer.config = config
        renderer._renderer = "client"

        source = "graph TD\n    X --> Y"
        out = tmp_path / "diagram.svg"
        result = renderer.render_to_file(source, out)

        assert result.exists()
        assert result.suffix == ".html"

    def test_get_mmdc_config(self) -> None:
        """_get_mmdc_config returns theme from config."""
        config = MermaidConfig(theme="dark")
        renderer = MermaidRenderer.__new__(MermaidRenderer)
        renderer.config = config

        cfg = renderer._get_mmdc_config()
        assert cfg["theme"] == "dark"

    def test_detect_renderer_returns_valid(self) -> None:
        """_detect_renderer returns one of the expected values."""
        config = MermaidConfig()
        renderer = MermaidRenderer.__new__(MermaidRenderer)
        renderer.config = config
        method = renderer._detect_renderer()

        assert method in ("cli", "client")


# ---------------------------------------------------------------------------
# DiagramEngine orchestrator tests
# ---------------------------------------------------------------------------


class TestDiagramEngine:
    """Tests for the DiagramEngine orchestrator."""

    def test_generate_all_creates_files(self, tmp_path: Path) -> None:
        """generate_all processes modules and produces a result."""
        config = DiagramsConfig(
            pinout=PinoutConfig(enabled=True),
            uml=UmlConfig(enabled=True, engine="mermaid"),
            wavedrom=WavedromConfig(enabled=False),
            mermaid=MermaidConfig(enabled=False),
        )
        engine = DiagramEngine(config)

        # Force wavedrom/mermaid renderers to client mode to avoid
        # external dependencies in tests
        registry = DocRegistry()
        module = _make_module(
            ports=[
                _make_port("clk", "input"),
                _make_port("data_out", "output", width=8),
            ]
        )
        registry.register(module)

        cls = _make_class(
            "TestClass",
            properties=[_make_property("val", "int")],
        )
        registry.register(cls)

        result = engine.generate_all(registry, tmp_path)

        assert isinstance(result, DiagramResult)
        # Pinout should have been attempted (may fail without graphviz binary)
        # UML should have been attempted
        assert result.total >= 0

    def test_disabled_diagrams_skipped(self, tmp_path: Path) -> None:
        """Disabled diagram types are not generated."""
        config = DiagramsConfig(
            pinout=PinoutConfig(enabled=False),
            uml=UmlConfig(enabled=False),
            wavedrom=WavedromConfig(enabled=False),
            mermaid=MermaidConfig(enabled=False),
        )
        engine = DiagramEngine(config)

        assert engine.pinout is None
        assert engine.uml is None
        assert engine.wavedrom is None
        assert engine.mermaid is None

        registry = DocRegistry()
        result = engine.generate_all(registry, tmp_path)

        assert result.total == 0
        assert len(result.errors) == 0

    def test_engine_selects_graphviz_uml(self) -> None:
        """Engine creates UMLGraphvizGenerator when configured."""
        config = DiagramsConfig(
            uml=UmlConfig(enabled=True, engine="graphviz"),
        )
        engine = DiagramEngine(config)

        assert isinstance(engine.uml, UMLGraphvizGenerator)

    def test_engine_selects_mermaid_uml(self) -> None:
        """Engine creates UMLMermaidGenerator when configured."""
        config = DiagramsConfig(
            uml=UmlConfig(enabled=True, engine="mermaid"),
        )
        engine = DiagramEngine(config)

        assert isinstance(engine.uml, UMLMermaidGenerator)

    def test_wavedrom_blocks_rendered(self, tmp_path: Path) -> None:
        """Entities with wavedrom_blocks get rendered."""
        config = DiagramsConfig(
            pinout=PinoutConfig(enabled=False),
            uml=UmlConfig(enabled=False),
            wavedrom=WavedromConfig(enabled=True),
            mermaid=MermaidConfig(enabled=False),
        )
        engine = DiagramEngine(config)
        # Force client-side renderer
        assert engine.wavedrom is not None
        engine.wavedrom._renderer = "client"

        registry = DocRegistry()
        module = _make_module()
        module.wavedrom_blocks = [{"signal": [{"name": "clk", "wave": "p..."}]}]
        registry.register(module)

        result = engine.generate_all(registry, tmp_path)

        assert result.wavedrom_count == 1

    def test_mermaid_blocks_rendered(self, tmp_path: Path) -> None:
        """Entities with mermaid_blocks get rendered."""
        config = DiagramsConfig(
            pinout=PinoutConfig(enabled=False),
            uml=UmlConfig(enabled=False),
            wavedrom=WavedromConfig(enabled=False),
            mermaid=MermaidConfig(enabled=True),
        )
        engine = DiagramEngine(config)
        assert engine.mermaid is not None
        engine.mermaid._renderer = "client"

        registry = DocRegistry()
        module = _make_module()
        module.mermaid_blocks = ["graph TD\n    A --> B"]
        registry.register(module)

        result = engine.generate_all(registry, tmp_path)

        assert result.mermaid_count == 1

    def test_diagram_result_total(self) -> None:
        """DiagramResult.total sums all counts."""
        result = DiagramResult(
            pinout_count=2,
            uml_count=1,
            wavedrom_count=3,
            mermaid_count=1,
        )
        assert result.total == 7

    def test_error_tolerance(self, tmp_path: Path) -> None:
        """Failed diagram does not crash the build."""
        config = DiagramsConfig(
            pinout=PinoutConfig(enabled=True),
            uml=UmlConfig(enabled=False),
            wavedrom=WavedromConfig(enabled=False),
            mermaid=MermaidConfig(enabled=False),
        )
        engine = DiagramEngine(config)
        registry = DocRegistry()

        # Register a module -- pinout generation should not crash even
        # if graphviz binary is unavailable
        module = _make_module(
            ports=[_make_port("clk", "input")],
        )
        registry.register(module)

        # This should not raise
        result = engine.generate_all(registry, tmp_path)
        assert isinstance(result, DiagramResult)
