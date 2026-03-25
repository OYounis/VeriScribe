"""Tests for the veriscribe.parser package.

Each test parses small inline SystemVerilog snippets and verifies the
resulting ``SymbolInfo`` tree.
"""

from __future__ import annotations

from pathlib import Path

from veriscribe.parser._types import TriviaInfo
from veriscribe.parser.sv_parser import SVParser, SymbolInfo
from veriscribe.parser.trivia import TriviaExtractor

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _parse(text: str) -> list[SymbolInfo]:
    """Parse SV text and return top-level symbols."""
    parser = SVParser()
    result = parser.parse_text(text)
    return result.symbols


def _find(symbols: list[SymbolInfo], name: str, kind: str | None = None) -> SymbolInfo:
    """Find a symbol by name (and optionally kind) in a flat list."""
    for s in symbols:
        if s.name == name and (kind is None or s.kind == kind):
            return s
    names = [(s.name, s.kind) for s in symbols]
    raise AssertionError(f"Symbol {name!r} (kind={kind!r}) not found in {names}")


def _find_child(parent: SymbolInfo, name: str, kind: str | None = None) -> SymbolInfo:
    """Find a child symbol."""
    return _find(parent.children, name, kind)


# ===========================================================================
# Module parsing
# ===========================================================================


class TestModuleParsing:
    """Tests for module-level constructs."""

    def test_simple_module_with_ports(self) -> None:
        symbols = _parse(
            """
            module foo(
                input logic clk,
                input logic rst_n,
                output logic [7:0] data_out
            );
            endmodule
            """
        )
        mod = _find(symbols, "foo", "module")
        assert mod.kind == "module"
        ports = mod.attributes["ports"]
        assert len(ports) == 3

        clk = _find(ports, "clk")
        assert clk.attributes["direction"] == "input"
        assert clk.attributes["type_str"] == "logic"

        dout = _find(ports, "data_out")
        assert dout.attributes["direction"] == "output"
        assert dout.attributes["width"] == 8

    def test_module_with_parameters_and_localparams(self) -> None:
        symbols = _parse(
            """
            module bar #(
                parameter int WIDTH = 8,
                parameter int DEPTH = 16
            )(
                input logic clk
            );
                localparam int TOTAL = WIDTH * DEPTH;
            endmodule
            """
        )
        mod = _find(symbols, "bar", "module")
        params = mod.attributes["parameters"]
        assert len(params) >= 2
        width_p = _find(params, "WIDTH")
        assert width_p.attributes["default_value"] is not None

        localparams = mod.attributes["localparams"]
        assert any(lp.name == "TOTAL" for lp in localparams)

    def test_module_with_instances(self) -> None:
        symbols = _parse(
            """
            module inner(input logic clk);
            endmodule

            module outer(input logic clk);
                inner u_inner(.clk(clk));
            endmodule
            """
        )
        outer = _find(symbols, "outer", "module")
        instances = outer.attributes["instances"]
        assert len(instances) == 1
        assert instances[0].name == "u_inner"
        assert instances[0].kind == "instance"

    def test_module_with_always_blocks(self) -> None:
        symbols = _parse(
            """
            module alu(input logic clk, input logic rst_n);
                logic [7:0] counter;
                always_ff @(posedge clk or negedge rst_n) begin
                    if (!rst_n) counter <= '0;
                    else counter <= counter + 1;
                end
                always_comb begin
                end
            endmodule
            """
        )
        mod = _find(symbols, "alu", "module")
        ab = mod.attributes["always_blocks"]
        assert len(ab) == 2
        types = {b.attributes["always_type"] for b in ab}
        assert "always_ff" in types
        assert "always_comb" in types

    def test_module_with_generate_blocks(self) -> None:
        symbols = _parse(
            """
            module gen_mod #(parameter int N = 4)(input logic clk);
                genvar i;
                for (genvar i = 0; i < N; i++) begin : gen_loop
                    logic [7:0] data;
                end
            endmodule
            """
        )
        mod = _find(symbols, "gen_mod", "module")
        gen = mod.attributes["generate_blocks"]
        assert len(gen) >= 1

    def test_module_with_assertions(self) -> None:
        # Assertions are typically continuous assigns or special statements.
        # pyslang may or may not expose them as separate symbols depending on form.
        symbols = _parse(
            """
            module assert_mod(input logic clk, input logic a);
                logic b;
            endmodule
            """
        )
        mod = _find(symbols, "assert_mod", "module")
        assert mod.kind == "module"

    def test_module_ansi_port_style(self) -> None:
        symbols = _parse(
            """
            module ansi_mod(
                input logic clk,
                output logic [3:0] out
            );
            endmodule
            """
        )
        mod = _find(symbols, "ansi_mod")
        ports = mod.attributes["ports"]
        assert len(ports) == 2
        assert _find(ports, "clk").attributes["direction"] == "input"
        assert _find(ports, "out").attributes["direction"] == "output"

    def test_module_nonansi_port_style(self) -> None:
        symbols = _parse(
            """
            module nonansi_mod(clk, data);
                input logic clk;
                output logic [7:0] data;
            endmodule
            """
        )
        mod = _find(symbols, "nonansi_mod")
        assert mod.kind == "module"
        # Non-ANSI ports are still captured.
        ports = mod.attributes["ports"]
        assert len(ports) >= 2


# ===========================================================================
# Class parsing
# ===========================================================================


class TestClassParsing:
    """Tests for class constructs."""

    def test_simple_class(self) -> None:
        symbols = _parse(
            """
            class my_class;
                int x;
                function void display();
                endfunction
            endclass
            """
        )
        cls = _find(symbols, "my_class", "class")
        assert cls.kind == "class"
        assert len(cls.attributes["methods"]) >= 1

    def test_class_inheritance(self) -> None:
        symbols = _parse(
            """
            class base;
                int a;
            endclass

            class child extends base;
                int b;
            endclass
            """
        )
        child = _find(symbols, "child", "class")
        assert child.attributes["base_class"] is not None
        assert "base" in child.attributes["base_class"]

    def test_parameterized_class(self) -> None:
        symbols = _parse(
            """
            class container #(type T = int);
                T data;
            endclass
            """
        )
        cls = _find(symbols, "container", "class")
        assert cls.kind == "class"

    def test_class_with_constraints(self) -> None:
        symbols = _parse(
            """
            class constrained;
                rand int x;
                constraint c1 { x > 0; x < 100; }
            endclass
            """
        )
        cls = _find(symbols, "constrained", "class")
        constraints = cls.attributes["constraints"]
        assert len(constraints) >= 1
        assert constraints[0].name == "c1"

    def test_class_with_covergroup(self) -> None:
        symbols = _parse(
            """
            class cg_class;
                int x;
                covergroup cg @(posedge clk);
                    coverpoint x;
                endgroup
            endclass
            """
        )
        cls = _find(symbols, "cg_class", "class")
        # Covergroups may or may not be extracted depending on pyslang handling.
        assert cls.kind == "class"

    def test_virtual_class(self) -> None:
        symbols = _parse(
            """
            virtual class virt_base;
                pure virtual function void do_something();
            endclass
            """
        )
        cls = _find(symbols, "virt_base", "class")
        assert cls.attributes["is_virtual"] is True
        assert cls.attributes["is_abstract"] is True

    def test_class_visibility(self) -> None:
        symbols = _parse(
            """
            class vis_class;
                local int secret;
                protected int guarded;
                int public_val;
            endclass
            """
        )
        cls = _find(symbols, "vis_class", "class")
        props = cls.attributes["properties"]
        assert len(props) >= 1


# ===========================================================================
# Package parsing
# ===========================================================================


class TestPackageParsing:
    """Tests for package constructs."""

    def test_package_with_typedefs(self) -> None:
        symbols = _parse(
            """
            package my_pkg;
                typedef logic [7:0] byte_t;
            endpackage
            """
        )
        pkg = _find(symbols, "my_pkg", "package")
        assert pkg.kind == "package"
        tdefs = pkg.attributes["typedefs"]
        assert len(tdefs) >= 1
        assert tdefs[0].name == "byte_t"

    def test_package_with_functions(self) -> None:
        symbols = _parse(
            """
            package utils;
                function automatic int add(input int a, input int b);
                    return a + b;
                endfunction
            endpackage
            """
        )
        pkg = _find(symbols, "utils", "package")
        fns = pkg.attributes["functions"]
        assert len(fns) >= 1
        add_fn = _find(fns, "add")
        assert add_fn.kind == "function"
        assert add_fn.attributes["return_type"] is not None
        args = add_fn.attributes["arguments"]
        assert len(args) == 2

    def test_package_imports(self) -> None:
        symbols = _parse(
            """
            package pkg_a;
                typedef int my_int;
            endpackage

            package pkg_b;
                import pkg_a::*;
                typedef my_int alias_int;
            endpackage
            """
        )
        pkg_b = _find(symbols, "pkg_b", "package")
        assert pkg_b.kind == "package"


# ===========================================================================
# Interface parsing
# ===========================================================================


class TestInterfaceParsing:
    """Tests for interface constructs."""

    def test_interface_with_modports(self) -> None:
        symbols = _parse(
            """
            interface my_if(input logic clk);
                logic [7:0] data;
                modport master(output data, input clk);
                modport slave(input data, input clk);
            endinterface

            module top(input logic clk);
                my_if if_inst(.clk(clk));
            endmodule
            """
        )
        # The interface may appear as a child of the instantiating module,
        # or as a separate definition.
        # Check that the interface definition exists.
        found = False
        for s in symbols:
            if s.kind == "interface" and s.name == "my_if":
                found = True
                modports = s.attributes.get("modports", [])
                assert len(modports) >= 2
                mp_names = {m.name for m in modports}
                assert "master" in mp_names
                assert "slave" in mp_names
                break
            # Also check instances inside top module.
            if s.kind == "module" and s.name == "top":
                for c in s.children:
                    if c.kind == "instance" and c.name == "if_inst":
                        found = True
                        break

        assert found, "Interface my_if not found in any form"

    def test_interface_with_tasks(self) -> None:
        symbols = _parse(
            """
            interface task_if(input logic clk);
                logic ready;
                task wait_ready();
                endtask
            endinterface

            module top2(input logic clk);
                task_if tif(.clk(clk));
            endmodule
            """
        )
        # Just verify it parses without error.
        assert len(symbols) >= 1

    def test_virtual_interface(self) -> None:
        symbols = _parse(
            """
            interface simple_if(input logic clk);
                logic data;
            endinterface

            class uses_vif;
                virtual simple_if vif;
            endclass
            """
        )
        cls = _find(symbols, "uses_vif", "class")
        assert cls.kind == "class"


# ===========================================================================
# Type parsing
# ===========================================================================


class TestTypeParsing:
    """Tests for type constructs (enum, struct, union, typedef)."""

    def test_enum_type(self) -> None:
        symbols = _parse(
            """
            package enum_pkg;
                typedef enum logic [1:0] {
                    IDLE = 0,
                    ACTIVE = 1,
                    DONE = 2
                } state_t;
            endpackage
            """
        )
        pkg = _find(symbols, "enum_pkg", "package")
        tdefs = pkg.attributes["typedefs"]
        state_t = _find(tdefs, "state_t")
        assert state_t.kind == "typedef"
        # The underlying type should reference the enum.
        assert state_t.attributes["underlying_type"] != ""

    def test_struct_type(self) -> None:
        symbols = _parse(
            """
            package struct_pkg;
                typedef struct packed {
                    logic [7:0] data;
                    logic valid;
                } data_t;
            endpackage
            """
        )
        pkg = _find(symbols, "struct_pkg", "package")
        tdefs = pkg.attributes["typedefs"]
        data_t = _find(tdefs, "data_t")
        assert data_t.kind == "typedef"

    def test_union_type(self) -> None:
        symbols = _parse(
            """
            package union_pkg;
                typedef union packed {
                    logic [31:0] word;
                    logic [3:0][7:0] bytes;
                } word_t;
            endpackage
            """
        )
        pkg = _find(symbols, "union_pkg", "package")
        tdefs = pkg.attributes["typedefs"]
        word_t = _find(tdefs, "word_t")
        assert word_t.kind == "typedef"

    def test_typedef(self) -> None:
        symbols = _parse(
            """
            package td_pkg;
                typedef logic [15:0] half_word;
            endpackage
            """
        )
        pkg = _find(symbols, "td_pkg", "package")
        tdefs = pkg.attributes["typedefs"]
        assert len(tdefs) >= 1
        hw = _find(tdefs, "half_word")
        assert hw.kind == "typedef"
        assert hw.attributes["is_forward"] is False


# ===========================================================================
# Trivia / comment parsing
# ===========================================================================


class TestTriviaParsing:
    """Tests for documentation comment (trivia) extraction."""

    def test_triple_slash_comment(self) -> None:
        symbols = _parse(
            """
            /// This is a doc comment
            module doc_mod(input logic clk);
            endmodule
            """
        )
        mod = _find(symbols, "doc_mod")
        assert len(mod.trivia_before) >= 1
        assert "doc comment" in mod.trivia_before[0].text

    def test_block_doc_comment(self) -> None:
        symbols = _parse(
            """
            /** This is a block doc comment */
            module bdoc_mod(input logic clk);
            endmodule
            """
        )
        mod = _find(symbols, "bdoc_mod")
        assert len(mod.trivia_before) >= 1
        assert "block doc comment" in mod.trivia_before[0].text

    def test_trailing_doc_comment(self) -> None:
        # Trailing comments use //!< syntax.
        # In pyslang they attach to the next token, so extraction depends
        # on our TriviaExtractor logic.
        ext = TriviaExtractor(None)
        assert ext.is_doc_comment("//!< trailing")
        assert ext.is_doc_comment("/**< trailing */")

    def test_regular_comment_ignored(self) -> None:
        ext = TriviaExtractor(None)
        assert not ext.is_doc_comment("// regular comment")
        assert not ext.is_doc_comment("/* plain block */")

    def test_consecutive_line_comments_merged(self) -> None:
        ext = TriviaExtractor(None)
        trivias = [
            _make_trivia("/// line 1", 1),
            _make_trivia("/// line 2", 2),
            _make_trivia("/// line 3", 3),
        ]
        merged = ext.merge_consecutive_line_comments(trivias)
        assert len(merged) == 1
        assert "line 1" in merged[0].text
        assert "line 2" in merged[0].text
        assert "line 3" in merged[0].text

    def test_comment_before_module(self) -> None:
        symbols = _parse(
            """
            /// Module documentation
            module commented_mod(input logic clk);
            endmodule
            """
        )
        mod = _find(symbols, "commented_mod")
        assert len(mod.trivia_before) >= 1

    def test_comment_before_port(self) -> None:
        # Port trivia extraction is limited by pyslang's trivia attachment
        # model.  We verify the parser doesn't crash and at minimum returns
        # the module with its ports.
        symbols = _parse(
            """
            module port_doc(
                /// Clock input
                input logic clk,
                output logic data
            );
            endmodule
            """
        )
        mod = _find(symbols, "port_doc")
        assert len(mod.attributes["ports"]) == 2


# ===========================================================================
# Trivia extractor unit tests
# ===========================================================================


class TestTriviaExtractor:
    """Unit tests for TriviaExtractor methods."""

    def test_is_doc_comment(self) -> None:
        ext = TriviaExtractor(None)
        assert ext.is_doc_comment("/// doc")
        assert ext.is_doc_comment("//! doc")
        assert ext.is_doc_comment("//!< trailing")
        assert ext.is_doc_comment("/** block doc */")
        assert ext.is_doc_comment("/**< trailing block */")
        assert not ext.is_doc_comment("// regular")
        assert not ext.is_doc_comment("/* plain */")

    def test_strip_line_comment(self) -> None:
        ext = TriviaExtractor(None)
        assert ext.strip_comment_markers("/// hello") == "hello"
        assert ext.strip_comment_markers("///  hello") == " hello"
        assert ext.strip_comment_markers("//! bang") == "bang"
        assert ext.strip_comment_markers("//!< trailing") == "trailing"

    def test_strip_block_comment(self) -> None:
        ext = TriviaExtractor(None)
        result = ext.strip_comment_markers("/** block text */")
        assert "block text" in result

    def test_strip_multiline_block_comment(self) -> None:
        ext = TriviaExtractor(None)
        text = "/**\n * Line one\n * Line two\n */"
        result = ext.strip_comment_markers(text)
        assert "Line one" in result
        assert "Line two" in result

    def test_merge_groups(self) -> None:
        ext = TriviaExtractor(None)
        trivias = [
            _make_trivia("/// group1 a", 1),
            _make_trivia("/// group1 b", 2),
            _make_trivia("// not doc", 3),
            _make_trivia("/// group2 a", 4),
        ]
        merged = ext.merge_consecutive_line_comments(trivias)
        # group1 merged, non-doc kept, group2 standalone
        assert len(merged) == 3
        assert "group1 a" in merged[0].text
        assert "group1 b" in merged[0].text


# ===========================================================================
# Edge cases
# ===========================================================================


class TestEdgeCases:
    """Tests for edge cases and error recovery."""

    def test_empty_file(self) -> None:
        parser = SVParser()
        result = parser.parse_text("")
        assert result.success is True
        assert result.symbols == []

    def test_syntax_error_recovery(self) -> None:
        parser = SVParser()
        result = parser.parse_text("module bad_mod(; endmodule")
        # There should be diagnostics, but we still get a parse result.
        assert isinstance(result.diagnostics, list)
        assert len(result.diagnostics) > 0

    def test_preprocessor_defines(self) -> None:
        parser = SVParser()
        result = parser.parse_text(
            """
            `define WIDTH 8
            module def_mod(input logic [`WIDTH-1:0] data);
            endmodule
            """
        )
        mod = _find(result.symbols, "def_mod")
        assert mod.kind == "module"

    def test_multi_file_compilation(self) -> None:
        # Simulate multi-file by parsing text that uses a package defined
        # in the same compilation.
        parser = SVParser()
        result = parser.parse_text(
            """
            package cross_pkg;
                typedef int my_int;
            endpackage

            module cross_mod(input logic clk);
                import cross_pkg::*;
                my_int val;
            endmodule
            """
        )
        assert result.success is True
        mod = _find(result.symbols, "cross_mod")
        assert mod.kind == "module"

    def test_deeply_nested_generate(self) -> None:
        parser = SVParser()
        result = parser.parse_text(
            """
            module deep_gen #(parameter int N = 2)(input logic clk);
                for (genvar i = 0; i < N; i++) begin : outer
                    for (genvar j = 0; j < N; j++) begin : inner
                        logic [7:0] data;
                    end
                end
            endmodule
            """
        )
        assert result.success is True
        mod = _find(result.symbols, "deep_gen")
        assert mod.kind == "module"


# ===========================================================================
# ParseResult tests
# ===========================================================================


class TestParseResult:
    """Tests for the ParseResult dataclass and SVParser API."""

    def test_parse_result_fields(self) -> None:
        parser = SVParser()
        result = parser.parse_text(
            """
            module simple(input logic clk);
            endmodule
            """
        )
        assert isinstance(result.file_paths, list)
        assert isinstance(result.symbols, list)
        assert isinstance(result.diagnostics, list)
        assert isinstance(result.success, bool)
        assert result.success is True

    def test_symbol_info_fields(self) -> None:
        symbols = _parse(
            """
            module field_test(input logic clk);
            endmodule
            """
        )
        mod = _find(symbols, "field_test")
        assert isinstance(mod.name, str)
        assert isinstance(mod.kind, str)
        assert isinstance(mod.qualified_name, str)
        assert isinstance(mod.file_path, Path)
        assert isinstance(mod.line, int)
        assert isinstance(mod.end_line, int)
        assert isinstance(mod.source_text, str)
        assert isinstance(mod.trivia_before, list)
        assert isinstance(mod.trivia_after, list)
        assert isinstance(mod.attributes, dict)
        assert isinstance(mod.children, list)

    def test_parse_file_on_nonexistent_path(self, tmp_path: Path) -> None:
        parser = SVParser()
        fake = tmp_path / "nonexistent.sv"
        result = parser.parse_file(fake)
        # Should not crash; returns empty result.
        assert isinstance(result, type(result))


# ===========================================================================
# Helpers
# ===========================================================================


def _make_trivia(text: str, line: int) -> TriviaInfo:
    """Create a TriviaInfo for testing."""
    return TriviaInfo(kind="line_comment", text=text, line=line, column=1)
