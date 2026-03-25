"""Comprehensive tests for the VeriScribe comment parser and association engine.

Tests cover the DoxygenParser, WavedromExtractor, MermaidExtractor, and
CommentAssociator across all supported tags, edge cases, and embedded diagrams.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from veriscribe.comments.comment_associator import CommentAssociator
from veriscribe.comments.doxygen_parser import (
    CodeBlock,
    DeprecatedInfo,
    DocComment,
    DoxygenParser,
    MermaidBlock,
    ParamDoc,
    PortTagDoc,
    ReturnDoc,
    SignalTagDoc,
    WavedromBlock,
)
from veriscribe.comments.mermaid_extractor import MermaidExtractor
from veriscribe.comments.wavedrom_extractor import WavedromExtractor
from veriscribe.config import CommentsConfig, CustomTagConfig
from veriscribe.parser._types import SymbolInfo, TriviaInfo


@pytest.fixture()
def default_config() -> CommentsConfig:
    """Return default CommentsConfig for testing."""
    return CommentsConfig()


@pytest.fixture()
def parser(default_config: CommentsConfig) -> DoxygenParser:
    """Return a DoxygenParser with default config."""
    return DoxygenParser(default_config)


@pytest.fixture()
def backslash_config() -> CommentsConfig:
    """Return CommentsConfig using backslash tag prefix."""
    return CommentsConfig(tag_prefix="\\")


@pytest.fixture()
def backslash_parser(backslash_config: CommentsConfig) -> DoxygenParser:
    """Return a DoxygenParser with backslash prefix."""
    return DoxygenParser(backslash_config)


@pytest.fixture()
def custom_tag_config() -> CommentsConfig:
    """Return CommentsConfig with custom tags."""
    return CommentsConfig(
        custom_tags=[
            CustomTagConfig(name="synthesis", display="Synthesis Notes"),
            CustomTagConfig(name="timing", display="Timing Info"),
        ]
    )


@pytest.fixture()
def custom_parser(custom_tag_config: CommentsConfig) -> DoxygenParser:
    """Return a DoxygenParser with custom tags configured."""
    return DoxygenParser(custom_tag_config)


# ---------------------------------------------------------------------------
# TestDoxygenParser
# ---------------------------------------------------------------------------


class TestDoxygenParser:
    """Tests for the Doxygen comment parser."""

    def test_brief_explicit(self, parser: DoxygenParser) -> None:
        """@brief tag explicitly sets brief."""
        doc = parser.parse("/// @brief A simple counter module.")
        assert doc.brief == "A simple counter module."

    def test_brief_auto_first_sentence(self, parser: DoxygenParser) -> None:
        """Auto-brief extracts first sentence up to period."""
        doc = parser.parse("/// A simple counter. It counts things.")
        assert doc.brief == "A simple counter."
        assert doc.description == "It counts things."

    def test_brief_auto_multiline_first_sentence(
        self, parser: DoxygenParser
    ) -> None:
        """Auto-brief works when first sentence spans lines."""
        doc = parser.parse("/// A simple counter\n/// module. More details here.")
        assert doc.brief == "A simple counter\nmodule."
        assert doc.description == "More details here."

    def test_brief_auto_no_period(self, parser: DoxygenParser) -> None:
        """Auto-brief uses entire text if no period found."""
        doc = parser.parse("/// A simple counter module")
        assert doc.brief == "A simple counter module"
        assert doc.description == ""

    def test_description_after_brief(self, parser: DoxygenParser) -> None:
        """Text between brief and first tag becomes description."""
        text = (
            "/// @brief Short description.\n"
            "///\n"
            "/// This is a longer description that\n"
            "/// spans multiple lines.\n"
            "///\n"
            "/// @param clk The clock signal."
        )
        doc = parser.parse(text)
        assert doc.brief == "Short description."
        assert "longer description" in doc.description
        assert len(doc.params) == 1

    def test_param_simple(self, parser: DoxygenParser) -> None:
        """@param name description."""
        doc = parser.parse("/// @param clk The clock signal.")
        assert len(doc.params) == 1
        assert doc.params[0].name == "clk"
        assert doc.params[0].description == "The clock signal."
        assert doc.params[0].direction is None

    def test_param_with_direction(self, parser: DoxygenParser) -> None:
        """@param[in] name description, @param[out], @param[inout]."""
        text = (
            "/// @param[in] clk Clock input.\n"
            "/// @param[out] data Output data.\n"
            "/// @param[inout] bus Bidirectional bus."
        )
        doc = parser.parse(text)
        assert len(doc.params) == 3
        assert doc.params[0].direction == "in"
        assert doc.params[0].name == "clk"
        assert doc.params[1].direction == "out"
        assert doc.params[1].name == "data"
        assert doc.params[2].direction == "inout"
        assert doc.params[2].name == "bus"

    def test_param_multiline(self, parser: DoxygenParser) -> None:
        """@param with description spanning multiple lines."""
        text = (
            "/// @param clk The clock signal that drives\n"
            "///   the entire synchronous design."
        )
        doc = parser.parse(text)
        assert len(doc.params) == 1
        assert "entire synchronous design" in doc.params[0].description

    def test_multiple_params(self, parser: DoxygenParser) -> None:
        """Multiple @param tags in one comment."""
        text = (
            "/// @param clk Clock signal.\n"
            "/// @param rst_n Active-low reset.\n"
            "/// @param en Enable signal.\n"
            "/// @param count Counter output."
        )
        doc = parser.parse(text)
        assert len(doc.params) == 4
        assert doc.params[0].name == "clk"
        assert doc.params[3].name == "count"

    def test_return_simple(self, parser: DoxygenParser) -> None:
        """@return description."""
        doc = parser.parse("/// @return The formatted string.")
        assert doc.returns is not None
        assert doc.returns.description == "The formatted string."
        assert doc.returns.type_hint is None

    def test_return_with_type(self, parser: DoxygenParser) -> None:
        """@return {int} description."""
        doc = parser.parse("/// @return {int} The byte count.")
        assert doc.returns is not None
        assert doc.returns.type_hint == "int"
        assert doc.returns.description == "The byte count."

    def test_returns_alias(self, parser: DoxygenParser) -> None:
        """@returns works the same as @return."""
        doc = parser.parse("/// @returns The value.")
        assert doc.returns is not None
        assert doc.returns.description == "The value."

    def test_see_also(self, parser: DoxygenParser) -> None:
        """@see pkg::module::signal."""
        doc = parser.parse("/// @see pkg::my_module::clk")
        assert len(doc.see_also) == 1
        assert doc.see_also[0] == "pkg::my_module::clk"

    def test_note(self, parser: DoxygenParser) -> None:
        """@note adds to notes list."""
        doc = parser.parse(
            "/// @note This is synthesis-only.\n"
            "/// @note Another important note."
        )
        assert len(doc.notes) == 2
        assert "synthesis-only" in doc.notes[0]

    def test_warning(self, parser: DoxygenParser) -> None:
        """@warning adds to warnings list."""
        doc = parser.parse("/// @warning Do not use in production.")
        assert len(doc.warnings) == 1
        assert "production" in doc.warnings[0]

    def test_deprecated_simple(self, parser: DoxygenParser) -> None:
        """@deprecated with simple message."""
        doc = parser.parse("/// @deprecated This module is obsolete.")
        assert doc.deprecated is not None
        assert "obsolete" in doc.deprecated.message

    def test_deprecated_with_replacement(self, parser: DoxygenParser) -> None:
        """@deprecated with since and replacement info."""
        doc = parser.parse(
            "/// @deprecated since 2.0 use new_module instead."
        )
        assert doc.deprecated is not None
        assert doc.deprecated.since == "2.0"
        assert doc.deprecated.replacement == "new_module"

    def test_since(self, parser: DoxygenParser) -> None:
        """@since sets version."""
        doc = parser.parse("/// @since 1.5.0")
        assert doc.since == "1.5.0"

    def test_author(self, parser: DoxygenParser) -> None:
        """@author sets author name."""
        doc = parser.parse("/// @author John Doe")
        assert doc.author == "John Doe"

    def test_version(self, parser: DoxygenParser) -> None:
        """@version sets version string."""
        doc = parser.parse("/// @version 3.2.1")
        assert doc.version == "3.2.1"

    def test_todo(self, parser: DoxygenParser) -> None:
        """@todo adds to todos list."""
        doc = parser.parse("/// @todo Add overflow detection.")
        assert len(doc.todos) == 1
        assert "overflow" in doc.todos[0]

    def test_example(self, parser: DoxygenParser) -> None:
        """@example followed by code text."""
        doc = parser.parse(
            "/// @example\n"
            "/// counter #(.WIDTH(16)) u_cnt (.clk(clk));"
        )
        assert len(doc.examples) == 1

    def test_file_tag(self, parser: DoxygenParser) -> None:
        """@file sets file_doc."""
        doc = parser.parse("/// @file counter.sv")
        assert doc.file_doc == "counter.sv"

    def test_file_tag_empty(self, parser: DoxygenParser) -> None:
        """@file with no name sets file_doc to empty string."""
        doc = parser.parse("/// @file")
        assert doc.file_doc == ""

    def test_group(self, parser: DoxygenParser) -> None:
        """@group sets group name."""
        doc = parser.parse("/// @group clocking")
        assert doc.group == "clocking"

    def test_constraint(self, parser: DoxygenParser) -> None:
        """@constraint adds to constraints list."""
        doc = parser.parse("/// @constraint Address must be aligned to 4 bytes.")
        assert len(doc.constraints) == 1
        assert "aligned" in doc.constraints[0]

    def test_coverage(self, parser: DoxygenParser) -> None:
        """@coverage adds to coverage list."""
        doc = parser.parse("/// @coverage All transitions must be hit.")
        assert len(doc.coverage) == 1
        assert "transitions" in doc.coverage[0]

    def test_custom_tags(self, custom_parser: DoxygenParser) -> None:
        """Custom tags from config are parsed into custom_tags dict."""
        doc = custom_parser.parse(
            "/// @synthesis Use register balancing.\n"
            "/// @timing Critical path through ALU."
        )
        assert "synthesis" in doc.custom_tags
        assert "timing" in doc.custom_tags
        assert "register balancing" in doc.custom_tags["synthesis"][0]

    def test_backslash_prefix(self, backslash_parser: DoxygenParser) -> None:
        r"""Tags with \\ prefix instead of @."""
        doc = backslash_parser.parse(
            "/// \\brief A counter module.\n"
            "/// \\param clk The clock."
        )
        assert doc.brief == "A counter module."
        assert len(doc.params) == 1
        assert doc.params[0].name == "clk"

    def test_inline_markdown_preserved(self, parser: DoxygenParser) -> None:
        """**bold**, `code`, [link](url) survive parsing."""
        text = (
            "/// @brief A **bold** module with `code` and "
            "[link](http://example.com)."
        )
        doc = parser.parse(text)
        assert "**bold**" in doc.brief
        assert "`code`" in doc.brief
        assert "[link](http://example.com)" in doc.brief

    def test_empty_comment(self, parser: DoxygenParser) -> None:
        """Empty comment produces empty DocComment."""
        doc = parser.parse("")
        assert doc.brief == ""
        assert doc.description == ""
        assert len(doc.params) == 0

    def test_comment_only_tags_no_description(
        self, parser: DoxygenParser
    ) -> None:
        """Comment with only tags and no description text."""
        text = (
            "/// @param clk Clock.\n"
            "/// @param rst Reset.\n"
            "/// @return The value."
        )
        doc = parser.parse(text)
        assert doc.brief == ""
        assert doc.description == ""
        assert len(doc.params) == 2
        assert doc.returns is not None

    def test_block_comment_style(self, parser: DoxygenParser) -> None:
        """Block comment /** ... */ is parsed correctly."""
        text = (
            "/**\n"
            " * @brief A block comment module.\n"
            " *\n"
            " * @param clk The clock.\n"
            " */"
        )
        doc = parser.parse(text)
        assert doc.brief == "A block comment module."
        assert len(doc.params) == 1

    def test_port_tag(self, parser: DoxygenParser) -> None:
        """@port tag creates PortTagDoc."""
        doc = parser.parse("/// @port clk System clock input.")
        assert len(doc.ports) == 1
        assert doc.ports[0].name == "clk"
        assert "System clock" in doc.ports[0].description

    def test_signal_tag(self, parser: DoxygenParser) -> None:
        """@signal tag creates SignalTagDoc."""
        doc = parser.parse("/// @signal ready Indicates readiness.")
        assert len(doc.signals) == 1
        assert doc.signals[0].name == "ready"
        assert "readiness" in doc.signals[0].description

    def test_details_tag(self, parser: DoxygenParser) -> None:
        """@details appends to description."""
        text = (
            "/// @brief Short.\n"
            "/// @details Longer description\n"
            "/// that spans lines."
        )
        doc = parser.parse(text)
        assert doc.brief == "Short."
        assert "Longer description" in doc.description

    def test_code_block(self, parser: DoxygenParser) -> None:
        """@code/@endcode blocks are extracted."""
        text = (
            "/// @brief Example usage.\n"
            "/// @code{.sv}\n"
            "/// always_ff @(posedge clk)\n"
            "///   count <= count + 1;\n"
            "/// @endcode"
        )
        doc = parser.parse(text)
        assert len(doc.code_blocks) == 1
        assert doc.code_blocks[0].language == "sv"
        assert "always_ff" in doc.code_blocks[0].content

    def test_multiple_see_also(self, parser: DoxygenParser) -> None:
        """Multiple @see tags accumulate."""
        text = (
            "/// @see module_a\n"
            "/// @see module_b\n"
            "/// @see module_c"
        )
        doc = parser.parse(text)
        assert len(doc.see_also) == 3


# ---------------------------------------------------------------------------
# TestWavedromExtractor
# ---------------------------------------------------------------------------


class TestWavedromExtractor:
    """Tests for the WaveDrom extractor."""

    def test_simple_wavedrom(self, parser: DoxygenParser) -> None:
        """Simple WaveDrom JSON extraction."""
        text = (
            '/// @wavedrom\n'
            '/// { "signal": [\n'
            '///     {"name": "clk", "wave": "p...."}\n'
            '/// ]}'
        )
        doc = parser.parse(text)
        assert len(doc.wavedrom_blocks) == 1
        assert "signal" in doc.wavedrom_blocks[0].json_data
        assert len(doc.wavedrom_blocks[0].warnings) == 0

    def test_wavedrom_with_config(self, parser: DoxygenParser) -> None:
        """WaveDrom with config section."""
        text = (
            '/// @wavedrom\n'
            '/// {"signal": [{"name": "a", "wave": "01010101"}],'
            ' "config": {"hscale": 2}}'
        )
        doc = parser.parse(text)
        assert len(doc.wavedrom_blocks) == 1
        data = doc.wavedrom_blocks[0].json_data
        assert "config" in data

    def test_wavedrom_nested_json(self, parser: DoxygenParser) -> None:
        """WaveDrom with nested JSON objects (brace matching test)."""
        text = (
            '/// @wavedrom\n'
            '/// {\n'
            '///   "signal": [\n'
            '///     {"name": "clk", "wave": "p.....|..."},\n'
            '///     {"name": "req", "wave": "0.1..0|1.0"},\n'
            '///     {},\n'
            '///     {"name": "ack", "wave": "1.....|01."}\n'
            '///   ]\n'
            '/// }'
        )
        doc = parser.parse(text)
        assert len(doc.wavedrom_blocks) == 1
        signals = doc.wavedrom_blocks[0].json_data["signal"]
        assert isinstance(signals, list)
        assert len(signals) == 4

    def test_wavedrom_signal_groups(self, parser: DoxygenParser) -> None:
        """WaveDrom with signal groups (nested arrays)."""
        text = (
            '/// @wavedrom\n'
            '/// {\n'
            '///   "signal": [\n'
            '///     ["bus",\n'
            '///       {"name": "addr", "wave": "x.==.=x",'
            ' "data": ["A0", "A1", "A2"]},\n'
            '///       {"name": "data", "wave": "x.=..=x",'
            ' "data": ["D0", "D1"]}\n'
            '///     ]\n'
            '///   ],\n'
            '///   "head": {"text": "Bus Transaction", "tick": 0}\n'
            '/// }'
        )
        doc = parser.parse(text)
        assert len(doc.wavedrom_blocks) == 1
        assert "head" in doc.wavedrom_blocks[0].json_data

    def test_wavedrom_validation_missing_signal(self) -> None:
        """WaveDrom without signal/reg/assign gets warning."""
        extractor = WavedromExtractor()
        warnings = extractor.validate_wavedrom({"foo": "bar"})
        assert len(warnings) > 0
        assert "signal" in warnings[0].lower() or "reg" in warnings[0].lower()

    def test_wavedrom_invalid_json(self, parser: DoxygenParser) -> None:
        """Invalid JSON after @wavedrom is skipped."""
        text = '/// @wavedrom\n/// { not valid json }'
        doc = parser.parse(text)
        assert len(doc.wavedrom_blocks) == 0

    def test_multiple_wavedrom_blocks(self, parser: DoxygenParser) -> None:
        """Multiple @wavedrom blocks in one comment."""
        text = (
            '/// @wavedrom\n'
            '/// {"signal": [{"name": "a", "wave": "010101"}]}\n'
            '///\n'
            '/// @wavedrom\n'
            '/// {"signal": [{"name": "b", "wave": "101010"}]}'
        )
        doc = parser.parse(text)
        assert len(doc.wavedrom_blocks) == 2

    def test_wavedrom_brace_in_string(self) -> None:
        """Braces inside JSON strings do not break matching."""
        extractor = WavedromExtractor()
        text = (
            '@wavedrom\n'
            '{"signal": [{"name": "d{0}", "wave": "01"}]}'
        )
        _, blocks = extractor.extract(text)
        assert len(blocks) == 1
        assert blocks[0].json_data["signal"][0]["name"] == "d{0}"

    def test_wavedrom_reg_key(self) -> None:
        """WaveDrom with 'reg' key is valid."""
        extractor = WavedromExtractor()
        warnings = extractor.validate_wavedrom(
            {"reg": [{"bits": 8, "name": "ctrl"}]}
        )
        assert len(warnings) == 0


# ---------------------------------------------------------------------------
# TestMermaidExtractor
# ---------------------------------------------------------------------------


class TestMermaidExtractor:
    """Tests for the Mermaid extractor."""

    def test_sequence_diagram(self, parser: DoxygenParser) -> None:
        """Sequence diagram extraction."""
        text = (
            "/// @mermaid\n"
            "/// sequenceDiagram\n"
            "///     participant M as Master\n"
            "///     participant S as Slave\n"
            "///     M->>S: Request\n"
            "/// @endmermaid"
        )
        doc = parser.parse(text)
        assert len(doc.mermaid_blocks) == 1
        assert doc.mermaid_blocks[0].diagram_type == "sequenceDiagram"
        assert "participant M" in doc.mermaid_blocks[0].source

    def test_class_diagram(self, parser: DoxygenParser) -> None:
        """Class diagram extraction."""
        text = (
            "/// @mermaid\n"
            "/// classDiagram\n"
            "///     class Transaction {\n"
            "///         +bit addr\n"
            "///     }\n"
            "/// @endmermaid"
        )
        doc = parser.parse(text)
        assert len(doc.mermaid_blocks) == 1
        assert doc.mermaid_blocks[0].diagram_type == "classDiagram"

    def test_flowchart(self, parser: DoxygenParser) -> None:
        """Flowchart extraction."""
        text = (
            "/// @mermaid\n"
            "/// flowchart LR\n"
            "///     A --> B\n"
            "///     B --> C\n"
            "/// @endmermaid"
        )
        doc = parser.parse(text)
        assert len(doc.mermaid_blocks) == 1
        assert doc.mermaid_blocks[0].diagram_type == "flowchart"

    def test_state_diagram(self, parser: DoxygenParser) -> None:
        """State diagram extraction."""
        text = (
            "/// @mermaid\n"
            "/// stateDiagram-v2\n"
            "///     [*] --> Idle\n"
            "///     Idle --> Active\n"
            "/// @endmermaid"
        )
        doc = parser.parse(text)
        assert len(doc.mermaid_blocks) == 1
        assert doc.mermaid_blocks[0].diagram_type == "stateDiagram-v2"

    def test_diagram_type_detection(self) -> None:
        """Detection of various Mermaid diagram types."""
        extractor = MermaidExtractor()
        assert extractor.detect_diagram_type("flowchart LR\n  A-->B") == "flowchart"
        assert extractor.detect_diagram_type("graph TD\n  A-->B") == "graph"
        assert extractor.detect_diagram_type("sequenceDiagram\n  A->>B: msg") == (
            "sequenceDiagram"
        )
        assert extractor.detect_diagram_type("erDiagram\n  A ||--o{ B : has") == (
            "erDiagram"
        )
        assert extractor.detect_diagram_type("gantt\n  title Plan") == "gantt"
        assert extractor.detect_diagram_type("pie\n  title Usage") == "pie"
        assert extractor.detect_diagram_type("unknown_type\n  stuff") == "unknown"

    def test_multiple_mermaid_blocks(self, parser: DoxygenParser) -> None:
        """Multiple @mermaid blocks in one comment."""
        text = (
            "/// @mermaid\n"
            "/// flowchart LR\n"
            "///     A --> B\n"
            "/// @endmermaid\n"
            "///\n"
            "/// @mermaid\n"
            "/// sequenceDiagram\n"
            "///     A->>B: Hello\n"
            "/// @endmermaid"
        )
        doc = parser.parse(text)
        assert len(doc.mermaid_blocks) == 2
        assert doc.mermaid_blocks[0].diagram_type == "flowchart"
        assert doc.mermaid_blocks[1].diagram_type == "sequenceDiagram"

    def test_block_comment_mermaid(self, parser: DoxygenParser) -> None:
        """Mermaid in block comment style."""
        text = (
            "/**\n"
            " * @mermaid\n"
            " * classDiagram\n"
            " *     class Foo {\n"
            " *         +int x\n"
            " *     }\n"
            " * @endmermaid\n"
            " */"
        )
        doc = parser.parse(text)
        assert len(doc.mermaid_blocks) == 1
        assert doc.mermaid_blocks[0].diagram_type == "classDiagram"


# ---------------------------------------------------------------------------
# TestCommentAssociator
# ---------------------------------------------------------------------------


def _make_symbol(
    name: str,
    qualified_name: str,
    trivia_before: list[TriviaInfo] | None = None,
    trivia_after: list[TriviaInfo] | None = None,
    children: list[SymbolInfo] | None = None,
) -> SymbolInfo:
    """Helper to build a SymbolInfo for testing."""
    return SymbolInfo(
        name=name,
        kind="module",
        qualified_name=qualified_name,
        file_path=Path("test.sv"),
        line=1,
        end_line=10,
        source_text="",
        trivia_before=trivia_before or [],
        trivia_after=trivia_after or [],
        children=children or [],
    )


def _make_trivia(text: str, kind: str = "line_comment") -> TriviaInfo:
    """Helper to build a TriviaInfo for testing."""
    return TriviaInfo(kind=kind, text=text, line=1, column=1)


class TestCommentAssociator:
    """Tests for the comment associator."""

    def test_leading_comment_association(
        self, default_config: CommentsConfig
    ) -> None:
        """Leading doc comment associates with following symbol."""
        parser = DoxygenParser(default_config)
        assoc = CommentAssociator(parser)

        sym = _make_symbol(
            "counter",
            "counter",
            trivia_before=[_make_trivia("/// @brief A counter module.")],
        )
        result = assoc.associate([sym])
        assert "counter" in result
        assert result["counter"].brief == "A counter module."

    def test_trailing_comment_association(
        self, default_config: CommentsConfig
    ) -> None:
        """Trailing //!< comment associates with preceding symbol."""
        parser = DoxygenParser(default_config)
        assoc = CommentAssociator(parser)

        sym = _make_symbol(
            "clk",
            "counter::clk",
            trivia_after=[_make_trivia("//!< The clock signal.")],
        )
        result = assoc.associate([sym])
        assert "counter::clk" in result
        assert "clock signal" in result["counter::clk"].brief

    def test_merged_leading_and_trailing(
        self, default_config: CommentsConfig
    ) -> None:
        """Leading and trailing comments merge for same symbol."""
        parser = DoxygenParser(default_config)
        assoc = CommentAssociator(parser)

        sym = _make_symbol(
            "data",
            "mod::data",
            trivia_before=[_make_trivia("/// @brief Data signal.")],
            trivia_after=[_make_trivia("//!< @note Width is 32 bits.")],
        )
        result = assoc.associate([sym])
        assert "mod::data" in result
        doc = result["mod::data"]
        assert doc.brief == "Data signal."
        assert len(doc.notes) == 1

    def test_file_level_comment(
        self, default_config: CommentsConfig
    ) -> None:
        """@file comment gets stored as file-level documentation."""
        parser = DoxygenParser(default_config)
        assoc = CommentAssociator(parser)

        sym = _make_symbol(
            "top",
            "top",
            trivia_before=[_make_trivia("/// @file top.sv")],
        )
        result = assoc.associate([sym])
        # File comments go to __file__<path> key, not the symbol
        file_key = "__file__test.sv"
        assert file_key in result
        assert "top" not in result

    def test_enum_member_trailing_comments(
        self, default_config: CommentsConfig
    ) -> None:
        """Enum members with trailing comments each get own doc."""
        parser = DoxygenParser(default_config)
        assoc = CommentAssociator(parser)

        sym_a = _make_symbol(
            "IDLE",
            "state_t::IDLE",
            trivia_after=[_make_trivia("//!< Idle state.")],
        )
        sym_b = _make_symbol(
            "ACTIVE",
            "state_t::ACTIVE",
            trivia_after=[_make_trivia("//!< Active state.")],
        )
        result = assoc.associate([sym_a, sym_b])
        assert "state_t::IDLE" in result
        assert "state_t::ACTIVE" in result
        assert "Idle" in result["state_t::IDLE"].brief
        assert "Active" in result["state_t::ACTIVE"].brief

    def test_port_trailing_comments(
        self, default_config: CommentsConfig
    ) -> None:
        """Port with trailing comment."""
        parser = DoxygenParser(default_config)
        assoc = CommentAssociator(parser)

        sym = _make_symbol(
            "rst_n",
            "counter::rst_n",
            trivia_after=[_make_trivia("//!< Active-low reset.")],
        )
        result = assoc.associate([sym])
        assert "counter::rst_n" in result

    def test_group_assignment(
        self, default_config: CommentsConfig
    ) -> None:
        """@group tag assigns group to subsequent symbols."""
        parser = DoxygenParser(default_config)
        assoc = CommentAssociator(parser)

        sym1 = _make_symbol(
            "clk",
            "mod::clk",
            trivia_before=[_make_trivia("/// @group clocking\n/// @brief Clock.")],
        )
        sym2 = _make_symbol(
            "rst",
            "mod::rst",
            trivia_before=[_make_trivia("/// @brief Reset.")],
        )
        result = assoc.associate([sym1, sym2])
        assert result["mod::clk"].group == "clocking"
        assert result["mod::rst"].group == "clocking"

    def test_no_doc_comment_returns_none(
        self, default_config: CommentsConfig
    ) -> None:
        """Symbol with no doc trivia is not in result."""
        parser = DoxygenParser(default_config)
        assoc = CommentAssociator(parser)

        sym = _make_symbol("x", "mod::x")
        result = assoc.associate([sym])
        assert "mod::x" not in result

    def test_regular_comment_not_doc(
        self, default_config: CommentsConfig
    ) -> None:
        """Regular // comment is not treated as doc comment."""
        parser = DoxygenParser(default_config)
        assoc = CommentAssociator(parser)

        sym = _make_symbol(
            "x",
            "mod::x",
            trivia_before=[_make_trivia("// Just a regular comment.")],
        )
        result = assoc.associate([sym])
        assert "mod::x" not in result

    def test_nested_children(
        self, default_config: CommentsConfig
    ) -> None:
        """Associator walks nested symbol children."""
        parser = DoxygenParser(default_config)
        assoc = CommentAssociator(parser)

        child = _make_symbol(
            "clk",
            "mod::clk",
            trivia_before=[_make_trivia("/// @brief Clock input.")],
        )
        parent = _make_symbol(
            "mod",
            "mod",
            trivia_before=[_make_trivia("/// @brief A module.")],
            children=[child],
        )
        result = assoc.associate([parent])
        assert "mod" in result
        assert "mod::clk" in result
