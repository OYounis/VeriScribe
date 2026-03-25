"""Tests for the VeriScribe documentation model layer.

Covers entity creation, DocRegistry operations, HierarchyBuilder, and
ModelBuilder integration.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from veriscribe.model.assertion import AssertionDoc
from veriscribe.model.base import DocumentedEntity, EntityKind, Visibility
from veriscribe.model.bind import BindDoc
from veriscribe.comments.doxygen_parser import DeprecatedInfo
from veriscribe.model.builder import DocComment, ModelBuilder, ParamDoc, build_model
from veriscribe.model.checker import CheckerDoc
from veriscribe.model.classobj import ClassDoc, ClassPropertyDoc
from veriscribe.model.config import ConfigDoc
from veriscribe.model.constraint import ConstraintDoc
from veriscribe.model.covergroup import BinDoc, CovergroupDoc, CoverpointDoc, CrossDoc
from veriscribe.model.function import ArgumentDoc, FunctionDoc, TaskDoc
from veriscribe.model.hierarchy import HierarchyBuilder, HierarchyNode, HierarchyTree
from veriscribe.model.interface import InterfaceDoc, ModportDoc
from veriscribe.model.module import (
    AlwaysBlockDoc,
    ClockingBlockDoc,
    GenerateBlockDoc,
    InstanceDoc,
    ModuleDoc,
    ParameterDoc,
    PortDoc,
    SignalDoc,
    detect_clock_reset,
)
from veriscribe.model.package import PackageDoc
from veriscribe.model.program import ProgramDoc
from veriscribe.model.registry import DocRegistry, DocStats
from veriscribe.model.typedef import (
    EnumDoc,
    EnumMemberDoc,
    StructDoc,
    StructMemberDoc,
    TypedefDoc,
    UnionDoc,
)
from veriscribe.parser._types import ParseResult, SymbolInfo

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_DUMMY_PATH = Path("test.sv")


def _make_entity(
    name: str = "test",
    kind: EntityKind = EntityKind.MODULE,
    brief: str = "",
    group: str | None = None,
) -> DocumentedEntity:
    """Create a minimal DocumentedEntity for testing."""
    return DocumentedEntity(
        name=name,
        qualified_name=name,
        kind=kind,
        file_path=_DUMMY_PATH,
        line_number=1,
        end_line=10,
        brief=brief,
        group=group,
    )


def _make_module(
    name: str = "top",
    instances: list[InstanceDoc] | None = None,
    brief: str = "",
) -> ModuleDoc:
    """Create a minimal ModuleDoc for testing."""
    return ModuleDoc(
        name=name,
        qualified_name=name,
        kind=EntityKind.MODULE,
        file_path=_DUMMY_PATH,
        line_number=1,
        end_line=50,
        brief=brief,
        instances=instances or [],
    )


def _make_instance(name: str, module_name: str) -> InstanceDoc:
    """Create a minimal InstanceDoc for testing."""
    return InstanceDoc(
        name=name,
        qualified_name=f"top.{name}",
        kind=EntityKind.INSTANCE,
        file_path=_DUMMY_PATH,
        line_number=5,
        end_line=5,
        module_name=module_name,
    )


def _make_class(
    name: str,
    base_class: str | None = None,
    brief: str = "",
) -> ClassDoc:
    """Create a minimal ClassDoc for testing."""
    return ClassDoc(
        name=name,
        qualified_name=name,
        kind=EntityKind.CLASS,
        file_path=_DUMMY_PATH,
        line_number=1,
        end_line=20,
        base_class=base_class,
        brief=brief,
    )


def _make_port(name: str, direction: str = "input") -> PortDoc:
    """Create a minimal PortDoc for testing."""
    return PortDoc(
        name=name,
        qualified_name=f"mod.{name}",
        kind=EntityKind.PORT,
        file_path=_DUMMY_PATH,
        line_number=1,
        end_line=1,
        direction=direction,
    )


def _make_symbol(
    name: str,
    kind: str = "module",
    qualified_name: str | None = None,
    children: list[SymbolInfo] | None = None,
    **attrs: object,
) -> SymbolInfo:
    """Create a minimal SymbolInfo for testing."""
    return SymbolInfo(
        name=name,
        kind=kind,
        qualified_name=qualified_name or name,
        file_path=_DUMMY_PATH,
        line=1,
        end_line=10,
        source_text="",
        attributes=dict(attrs),
        children=children or [],
    )


# ---------------------------------------------------------------------------
# TestBase
# ---------------------------------------------------------------------------


class TestBase:
    """Tests for base entity types and properties."""

    def test_entity_kind_values(self) -> None:
        """EntityKind should have all 30+ construct types."""
        assert len(EntityKind) >= 30

    def test_visibility_values(self) -> None:
        """Visibility should have public, protected, local."""
        assert Visibility.PUBLIC.value == "public"
        assert Visibility.PROTECTED.value == "protected"
        assert Visibility.LOCAL.value == "local"

    def test_is_documented_true(self) -> None:
        """Entity with brief is documented."""
        entity = _make_entity(brief="A test entity.")
        assert entity.is_documented is True

    def test_is_documented_false(self) -> None:
        """Entity with no brief or description is undocumented."""
        entity = _make_entity()
        assert entity.is_documented is False

    def test_anchor_id(self) -> None:
        """anchor_id replaces :: and . with hyphens, lowercased."""
        entity = _make_entity(name="Foo")
        entity.qualified_name = "pkg::Foo.bar"
        assert entity.anchor_id == "pkg-foo-bar"

    def test_display_kind(self) -> None:
        """display_kind should be a human-readable string."""
        entity = _make_entity(kind=EntityKind.ALWAYS_BLOCK)
        assert entity.display_kind == "Always Block"


# ---------------------------------------------------------------------------
# TestModuleEntities
# ---------------------------------------------------------------------------


class TestModuleEntities:
    """Tests for module-related entities."""

    def test_module_doc_creation(self) -> None:
        """ModuleDoc should be created with default empty lists."""
        mod = _make_module()
        assert mod.kind == EntityKind.MODULE
        assert mod.ports == []
        assert mod.parameters == []
        assert mod.instances == []

    def test_port_doc_direction(self) -> None:
        """PortDoc should store direction."""
        port = _make_port("data_in", "input")
        assert port.direction == "input"
        assert port.kind == EntityKind.PORT

    def test_parameter_doc(self) -> None:
        """ParameterDoc stores type and default value."""
        param = ParameterDoc(
            name="WIDTH",
            qualified_name="mod.WIDTH",
            kind=EntityKind.PARAMETER,
            file_path=_DUMMY_PATH,
            line_number=1,
            end_line=1,
            type_str="int",
            default_value="8",
        )
        assert param.type_str == "int"
        assert param.default_value == "8"

    def test_instance_doc(self) -> None:
        """InstanceDoc stores module_name."""
        inst = _make_instance("u_sub", "sub_module")
        assert inst.module_name == "sub_module"
        assert inst.kind == EntityKind.INSTANCE

    def test_signal_doc(self) -> None:
        """SignalDoc stores type and width."""
        sig = SignalDoc(
            name="data",
            qualified_name="mod.data",
            kind=EntityKind.VARIABLE,
            file_path=_DUMMY_PATH,
            line_number=3,
            end_line=3,
            type_str="logic [7:0]",
            width=8,
        )
        assert sig.width == 8

    def test_always_block_doc(self) -> None:
        """AlwaysBlockDoc stores always_type."""
        ab = AlwaysBlockDoc(
            name="always_ff_0",
            qualified_name="mod.always_ff_0",
            kind=EntityKind.ALWAYS_BLOCK,
            file_path=_DUMMY_PATH,
            line_number=5,
            end_line=10,
            always_type="always_ff",
        )
        assert ab.always_type == "always_ff"


# ---------------------------------------------------------------------------
# TestClockResetDetection
# ---------------------------------------------------------------------------


class TestClockResetDetection:
    """Tests for heuristic clock/reset port detection."""

    def test_clock_detected_clk(self) -> None:
        """Port named 'clk' should be detected as clock."""
        port = _make_port("clk")
        assert port.is_clock is True
        assert port.is_reset is False

    def test_clock_detected_sys_clock(self) -> None:
        """Port named 'sys_clock' should be detected as clock."""
        port = _make_port("sys_clock")
        assert port.is_clock is True

    def test_reset_detected_rst_n(self) -> None:
        """Port named 'rst_n' should be detected as reset."""
        port = _make_port("rst_n")
        assert port.is_reset is True
        assert port.is_clock is False

    def test_reset_detected_reset(self) -> None:
        """Port named 'reset' should be detected as reset."""
        port = _make_port("reset")
        assert port.is_reset is True

    def test_no_clock_or_reset(self) -> None:
        """Port named 'data' should not be clock or reset."""
        port = _make_port("data")
        assert port.is_clock is False
        assert port.is_reset is False

    def test_detect_clock_reset_function(self) -> None:
        """detect_clock_reset should update port flags."""
        port = _make_port("axi_clk")
        # Already detected in __post_init__, but test explicit call
        port.is_clock = False
        detect_clock_reset(port)
        assert port.is_clock is True


# ---------------------------------------------------------------------------
# TestClassEntities
# ---------------------------------------------------------------------------


class TestClassEntities:
    """Tests for class-related entities."""

    def test_class_doc_with_base(self) -> None:
        """ClassDoc should store base_class name."""
        cls = _make_class("derived", base_class="base_transaction")
        assert cls.base_class == "base_transaction"
        assert cls.kind == EntityKind.CLASS

    def test_class_property_doc(self) -> None:
        """ClassPropertyDoc should store type and rand flag."""
        prop = ClassPropertyDoc(
            name="addr",
            qualified_name="cls.addr",
            kind=EntityKind.VARIABLE,
            file_path=_DUMMY_PATH,
            line_number=3,
            end_line=3,
            type_str="bit [31:0]",
            is_rand=True,
        )
        assert prop.is_rand is True
        assert prop.visibility == Visibility.PUBLIC


# ---------------------------------------------------------------------------
# TestOtherEntities
# ---------------------------------------------------------------------------


class TestOtherEntities:
    """Tests for remaining entity types."""

    def test_interface_doc(self) -> None:
        """InterfaceDoc extends ModuleDoc with modports."""
        iface = InterfaceDoc(
            name="axi_if",
            qualified_name="axi_if",
            kind=EntityKind.INTERFACE,
            file_path=_DUMMY_PATH,
            line_number=1,
            end_line=20,
        )
        assert iface.kind == EntityKind.INTERFACE
        assert iface.modports == []

    def test_package_doc(self) -> None:
        """PackageDoc stores types, classes, functions."""
        pkg = PackageDoc(
            name="my_pkg",
            qualified_name="my_pkg",
            kind=EntityKind.PACKAGE,
            file_path=_DUMMY_PATH,
            line_number=1,
            end_line=50,
        )
        assert pkg.kind == EntityKind.PACKAGE

    def test_program_doc(self) -> None:
        """ProgramDoc inherits from ModuleDoc."""
        prog = ProgramDoc(
            name="tb",
            qualified_name="tb",
            kind=EntityKind.PROGRAM,
            file_path=_DUMMY_PATH,
            line_number=1,
            end_line=100,
        )
        assert prog.kind == EntityKind.PROGRAM
        assert isinstance(prog, ModuleDoc)

    def test_function_doc(self) -> None:
        """FunctionDoc stores return type and visibility."""
        func = FunctionDoc(
            name="calc",
            qualified_name="mod.calc",
            kind=EntityKind.FUNCTION,
            file_path=_DUMMY_PATH,
            line_number=1,
            end_line=5,
            return_type="int",
            is_virtual=True,
            visibility=Visibility.PROTECTED,
        )
        assert func.return_type == "int"
        assert func.is_virtual is True
        assert func.visibility == Visibility.PROTECTED

    def test_task_doc(self) -> None:
        """TaskDoc stores arguments."""
        task = TaskDoc(
            name="drive",
            qualified_name="cls.drive",
            kind=EntityKind.TASK,
            file_path=_DUMMY_PATH,
            line_number=1,
            end_line=10,
        )
        assert task.kind == EntityKind.TASK

    def test_typedef_doc(self) -> None:
        """TypedefDoc stores underlying type."""
        td = TypedefDoc(
            name="my_int",
            qualified_name="pkg.my_int",
            kind=EntityKind.TYPEDEF,
            file_path=_DUMMY_PATH,
            line_number=1,
            end_line=1,
            underlying_type="int unsigned",
        )
        assert td.underlying_type == "int unsigned"

    def test_enum_doc(self) -> None:
        """EnumDoc stores members."""
        member = EnumMemberDoc(
            name="IDLE",
            qualified_name="pkg.state_e.IDLE",
            kind=EntityKind.ENUM_MEMBER,
            file_path=_DUMMY_PATH,
            line_number=2,
            end_line=2,
            value="0",
        )
        enum = EnumDoc(
            name="state_e",
            qualified_name="pkg.state_e",
            kind=EntityKind.ENUM,
            file_path=_DUMMY_PATH,
            line_number=1,
            end_line=5,
            base_type="logic [1:0]",
            members=[member],
        )
        assert len(enum.members) == 1
        assert enum.members[0].value == "0"

    def test_struct_doc(self) -> None:
        """StructDoc stores members and packed flag."""
        s = StructDoc(
            name="header_t",
            qualified_name="pkg.header_t",
            kind=EntityKind.STRUCT,
            file_path=_DUMMY_PATH,
            line_number=1,
            end_line=5,
            is_packed=True,
        )
        assert s.is_packed is True

    def test_covergroup_doc(self) -> None:
        """CovergroupDoc stores coverpoints and crosses."""
        cg = CovergroupDoc(
            name="cg_addr",
            qualified_name="cls.cg_addr",
            kind=EntityKind.COVERGROUP,
            file_path=_DUMMY_PATH,
            line_number=1,
            end_line=10,
            sample_event="@(posedge clk)",
        )
        assert cg.sample_event == "@(posedge clk)"

    def test_constraint_doc(self) -> None:
        """ConstraintDoc stores expression text."""
        c = ConstraintDoc(
            name="c_valid",
            qualified_name="cls.c_valid",
            kind=EntityKind.CONSTRAINT,
            file_path=_DUMMY_PATH,
            line_number=1,
            end_line=3,
            expression_text="addr < 1024",
        )
        assert c.expression_text == "addr < 1024"

    def test_assertion_doc(self) -> None:
        """AssertionDoc stores assertion type."""
        a = AssertionDoc(
            name="a_valid",
            qualified_name="mod.a_valid",
            kind=EntityKind.ASSERTION,
            file_path=_DUMMY_PATH,
            line_number=1,
            end_line=1,
            assertion_type="assert",
        )
        assert a.assertion_type == "assert"

    def test_checker_doc(self) -> None:
        """CheckerDoc should have correct kind."""
        ch = CheckerDoc(
            name="my_checker",
            qualified_name="my_checker",
            kind=EntityKind.CHECKER,
            file_path=_DUMMY_PATH,
            line_number=1,
            end_line=10,
        )
        assert ch.kind == EntityKind.CHECKER

    def test_bind_doc(self) -> None:
        """BindDoc stores target and bound module."""
        b = BindDoc(
            name="bind_0",
            qualified_name="bind_0",
            kind=EntityKind.BIND,
            file_path=_DUMMY_PATH,
            line_number=1,
            end_line=1,
            target_name="dut",
            bound_module="checker_inst",
        )
        assert b.target_name == "dut"

    def test_config_doc(self) -> None:
        """ConfigDoc stores design name."""
        cfg = ConfigDoc(
            name="cfg1",
            qualified_name="cfg1",
            kind=EntityKind.CONFIG,
            file_path=_DUMMY_PATH,
            line_number=1,
            end_line=5,
            design_name="top",
        )
        assert cfg.design_name == "top"


# ---------------------------------------------------------------------------
# TestRegistry
# ---------------------------------------------------------------------------


class TestRegistry:
    """Tests for DocRegistry operations."""

    def test_register_and_retrieve(self) -> None:
        """Registered entities should be retrievable by qualified name."""
        reg = DocRegistry()
        entity = _make_entity("mod1", EntityKind.MODULE, brief="A module.")
        reg.register(entity)
        assert reg.get("mod1") is entity

    def test_get_returns_none(self) -> None:
        """get() should return None for missing names."""
        reg = DocRegistry()
        assert reg.get("nonexistent") is None

    def test_get_all_by_kind(self) -> None:
        """get_all should return entities filtered by kind, sorted."""
        reg = DocRegistry()
        reg.register(_make_entity("b_mod", EntityKind.MODULE))
        reg.register(_make_entity("a_mod", EntityKind.MODULE))
        reg.register(_make_entity("pkg1", EntityKind.PACKAGE))

        modules = reg.get_all(EntityKind.MODULE)
        assert len(modules) == 2
        assert modules[0].name == "a_mod"
        assert modules[1].name == "b_mod"

    def test_get_by_file(self) -> None:
        """get_by_file should return entities from a given file."""
        reg = DocRegistry()
        entity = _make_entity("mod1")
        reg.register(entity)
        found = reg.get_by_file(_DUMMY_PATH)
        assert entity in found

    def test_get_by_group(self) -> None:
        """get_by_group should return entities in a named group."""
        reg = DocRegistry()
        entity = _make_entity("mod1", group="core")
        reg.register(entity)
        found = reg.get_by_group("core")
        assert entity in found

    def test_search(self) -> None:
        """search should match on name and brief (case insensitive)."""
        reg = DocRegistry()
        reg.register(_make_entity("counter", brief="A counter module"))
        reg.register(_make_entity("decoder", brief="Address decoder"))

        results = reg.search("counter")
        assert len(results) == 1
        assert results[0].name == "counter"

        results = reg.search("address")
        assert len(results) == 1
        assert results[0].name == "decoder"

    def test_statistics(self) -> None:
        """statistics should report correct totals and coverage."""
        reg = DocRegistry()
        reg.register(_make_entity("mod1", EntityKind.MODULE, brief="Documented."))
        reg.register(_make_entity("mod2", EntityKind.MODULE))
        reg.register(_make_entity("pkg1", EntityKind.PACKAGE, brief="Also documented."))

        stats = reg.statistics()
        assert stats.total_entities == 3
        assert stats.documented_entities == 2
        assert stats.coverage_percent == pytest.approx(66.7)
        assert "mod2" in stats.undocumented
        assert "module" in stats.by_kind
        assert stats.by_kind["module"] == (2, 1)

    def test_duplicate_qualified_name_warning(self, caplog: pytest.LogCaptureFixture) -> None:
        """Registering a duplicate qualified name should log a warning."""
        reg = DocRegistry()
        reg.register(_make_entity("mod1"))
        reg.register(_make_entity("mod1"))
        assert "Duplicate qualified name" in caplog.text

    def test_modules_property(self) -> None:
        """modules property should return MODULE kind entities."""
        reg = DocRegistry()
        mod = _make_module("top")
        reg.register(mod)
        assert len(reg.modules) == 1

    def test_resolve_references_see_also(self) -> None:
        """resolve_references should link @see tags to entities."""
        reg = DocRegistry()
        e1 = _make_entity("mod1", brief="First")
        e1.see_also = ["mod2"]
        e2 = _make_entity("mod2", brief="Second")
        reg.register(e1)
        reg.register(e2)
        reg.resolve_references()
        assert e2 in e1._resolved_see_also

    def test_resolve_class_inheritance(self) -> None:
        """resolve_references should link class inheritance."""
        reg = DocRegistry()
        base = _make_class("base_cls", brief="Base")
        derived = _make_class("derived_cls", base_class="base_cls", brief="Derived")
        reg.register(base)
        reg.register(derived)
        reg.resolve_references()
        assert derived.base_class_ref is base
        assert derived in base.derived_classes


# ---------------------------------------------------------------------------
# TestHierarchy
# ---------------------------------------------------------------------------


class TestHierarchy:
    """Tests for HierarchyBuilder."""

    def test_module_hierarchy_from_top(self) -> None:
        """Build hierarchy from specified top modules."""
        sub = _make_module("sub_mod")
        top = _make_module("top", instances=[_make_instance("u_sub", "sub_mod")])

        builder = HierarchyBuilder()
        tree = builder.build_module_hierarchy([top, sub], ["top"])

        assert len(tree.roots) == 1
        assert tree.roots[0].entity.name == "top"
        assert len(tree.roots[0].children) == 1
        assert tree.roots[0].children[0].entity.name == "sub_mod"

    def test_auto_detect_top_modules(self) -> None:
        """Top modules should be auto-detected when not specified."""
        sub = _make_module("sub_mod")
        top = _make_module("top", instances=[_make_instance("u_sub", "sub_mod")])

        builder = HierarchyBuilder()
        tree = builder.build_module_hierarchy([top, sub])

        assert len(tree.roots) == 1
        assert tree.roots[0].entity.name == "top"

    def test_class_inheritance_tree(self) -> None:
        """Build class inheritance hierarchy."""
        base = _make_class("base_cls")
        derived = _make_class("derived_cls", base_class="base_cls")

        builder = HierarchyBuilder()
        tree = builder.build_class_hierarchy([base, derived])

        assert len(tree.roots) == 1
        assert tree.roots[0].entity.name == "base_cls"
        assert len(tree.roots[0].children) == 1
        assert tree.roots[0].children[0].entity.name == "derived_cls"

    def test_derived_classes_populated(self) -> None:
        """build_class_hierarchy should populate derived_classes."""
        base = _make_class("base_cls")
        derived = _make_class("derived_cls", base_class="base_cls")

        builder = HierarchyBuilder()
        builder.build_class_hierarchy([base, derived])

        assert derived in base.derived_classes
        assert derived.base_class_ref is base

    def test_find_instantiation_parents(self) -> None:
        """find_instantiation_parents should locate parents."""
        sub = _make_module("sub_mod")
        top = _make_module("top", instances=[_make_instance("u_sub", "sub_mod")])

        builder = HierarchyBuilder()
        parents = builder.find_instantiation_parents("sub_mod", [top, sub])
        assert len(parents) == 1
        assert parents[0].name == "top"

    def test_hierarchy_depth(self) -> None:
        """Nodes should have correct depth values."""
        leaf = _make_module("leaf")
        mid = _make_module("mid", instances=[_make_instance("u_leaf", "leaf")])
        top = _make_module("top", instances=[_make_instance("u_mid", "mid")])

        builder = HierarchyBuilder()
        tree = builder.build_module_hierarchy([top, mid, leaf], ["top"])

        assert tree.roots[0].depth == 0
        assert tree.roots[0].children[0].depth == 1
        assert tree.roots[0].children[0].children[0].depth == 2


# ---------------------------------------------------------------------------
# TestModelBuilder
# ---------------------------------------------------------------------------


class TestModelBuilder:
    """Tests for ModelBuilder merging SymbolInfo + DocComment."""

    def test_build_module_with_ports(self) -> None:
        """Builder should create ModuleDoc with child ports."""
        port_sym = _make_symbol(
            "clk", kind="port", qualified_name="counter.clk",
            direction="input", type_str="logic",
        )
        mod_sym = _make_symbol(
            "counter", kind="module", children=[port_sym]
        )

        result = ParseResult(
            file_paths=[_DUMMY_PATH], symbols=[mod_sym],
            diagnostics=[], success=True,
        )

        registry = build_model([result])
        mod = registry.get("counter")
        assert mod is not None
        assert isinstance(mod, ModuleDoc)
        assert len(mod.ports) == 1
        assert mod.ports[0].name == "clk"
        assert mod.ports[0].is_clock is True

    def test_build_class_with_inheritance(self) -> None:
        """Builder should resolve class inheritance."""
        base_sym = _make_symbol("base_cls", kind="class")
        derived_sym = _make_symbol(
            "derived_cls", kind="class", base_class="base_cls"
        )

        result = ParseResult(
            file_paths=[_DUMMY_PATH],
            symbols=[base_sym, derived_sym],
            diagnostics=[],
            success=True,
        )

        registry = build_model([result])
        derived = registry.get("derived_cls")
        assert isinstance(derived, ClassDoc)
        assert derived.base_class == "base_cls"
        assert derived.base_class_ref is not None
        assert derived.base_class_ref.name == "base_cls"

    def test_doc_comment_attachment(self) -> None:
        """Builder should attach DocComment fields to entities."""
        sym = _make_symbol("my_mod", kind="module")
        doc = DocComment(
            brief="A test module.",
            description="Full description here.",
            since="1.0",
            author="Test Author",
        )

        result = ParseResult(
            file_paths=[_DUMMY_PATH], symbols=[sym],
            diagnostics=[], success=True,
        )

        registry = build_model([result], {"my_mod": doc})
        entity = registry.get("my_mod")
        assert entity is not None
        assert entity.brief == "A test module."
        assert entity.description == "Full description here."
        assert entity.since == "1.0"
        assert entity.author == "Test Author"

    def test_param_matching_warns_on_mismatch(self, caplog: pytest.LogCaptureFixture) -> None:
        """Builder should warn when @param doesn't match actual args."""
        arg_sym = _make_symbol(
            "data", kind="argument", qualified_name="func.data",
            direction="input", type_str="int",
        )
        func_sym = _make_symbol(
            "func", kind="function", children=[arg_sym]
        )
        doc = DocComment(
            brief="Test func.",
            params=[ParamDoc(name="nonexistent", description="Wrong param")],
        )

        result = ParseResult(
            file_paths=[_DUMMY_PATH], symbols=[func_sym],
            diagnostics=[], success=True,
        )

        build_model([result], {"func": doc})
        assert "nonexistent" in caplog.text

    def test_cross_reference_resolution(self) -> None:
        """Builder should resolve @see cross-references."""
        sym1 = _make_symbol("mod_a", kind="module")
        sym2 = _make_symbol("mod_b", kind="module")
        doc1 = DocComment(brief="Module A", see_also=["mod_b"])
        doc2 = DocComment(brief="Module B")

        result = ParseResult(
            file_paths=[_DUMMY_PATH], symbols=[sym1, sym2],
            diagnostics=[], success=True,
        )

        registry = build_model([result], {"mod_a": doc1, "mod_b": doc2})
        mod_a = registry.get("mod_a")
        assert mod_a is not None
        assert len(mod_a._resolved_see_also) == 1
        assert mod_a._resolved_see_also[0].name == "mod_b"

    def test_deprecated_flag(self) -> None:
        """Builder should set deprecated flag from DocComment."""
        sym = _make_symbol("old_mod", kind="module")
        doc = DocComment(brief="Old.", deprecated=DeprecatedInfo(message="Use new_mod instead."))

        result = ParseResult(
            file_paths=[_DUMMY_PATH], symbols=[sym],
            diagnostics=[], success=True,
        )

        registry = build_model([result], {"old_mod": doc})
        entity = registry.get("old_mod")
        assert entity is not None
        assert entity.deprecated is True
        assert entity.deprecated_message == "Use new_mod instead."

    def test_build_interface(self) -> None:
        """Builder should create InterfaceDoc for interface symbols."""
        sym = _make_symbol("axi_if", kind="interface")

        result = ParseResult(
            file_paths=[_DUMMY_PATH], symbols=[sym],
            diagnostics=[], success=True,
        )

        registry = build_model([result])
        entity = registry.get("axi_if")
        assert isinstance(entity, InterfaceDoc)

    def test_build_package(self) -> None:
        """Builder should create PackageDoc for package symbols."""
        sym = _make_symbol("my_pkg", kind="package")

        result = ParseResult(
            file_paths=[_DUMMY_PATH], symbols=[sym],
            diagnostics=[], success=True,
        )

        registry = build_model([result])
        entity = registry.get("my_pkg")
        assert isinstance(entity, PackageDoc)

    def test_build_hierarchies_called(self) -> None:
        """Builder should build hierarchies after processing."""
        sub_sym = _make_symbol("sub", kind="module")
        inst_sym = _make_symbol(
            "u_sub", kind="instance", qualified_name="top.u_sub",
            module_name="sub",
        )
        top_sym = _make_symbol("top", kind="module", children=[inst_sym])

        result = ParseResult(
            file_paths=[_DUMMY_PATH], symbols=[top_sym, sub_sym],
            diagnostics=[], success=True,
        )

        registry = build_model([result])
        assert registry.module_hierarchy is not None

    def test_empty_parse_results(self) -> None:
        """Builder should handle empty parse results gracefully."""
        registry = build_model([])
        assert registry.statistics().total_entities == 0

    def test_all_entities_property(self) -> None:
        """Registry all_entities should contain everything registered."""
        sym = _make_symbol("mod1", kind="module")
        result = ParseResult(
            file_paths=[_DUMMY_PATH], symbols=[sym],
            diagnostics=[], success=True,
        )
        registry = build_model([result])
        assert "mod1" in registry.all_entities
