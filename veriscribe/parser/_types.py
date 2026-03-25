"""Core dataclasses shared across the parser subsystem.

These are placed in a private module to avoid circular imports between
``sv_parser``, ``ast_visitors``, and ``trivia``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class TriviaInfo:
    """A single comment/trivia token from the source.

    Attributes:
        kind: The trivia kind, either ``"line_comment"`` or ``"block_comment"``.
        text: Raw text including comment markers (``//`` or ``/* */``).
        line: Source line number (1-based).
        column: Source column (1-based).
    """

    kind: str
    text: str
    line: int
    column: int


@dataclass
class SymbolInfo:
    """Extracted information about a single SystemVerilog symbol/construct.

    Attributes:
        name: The symbol name.
        kind: Normalised string such as ``"module"``, ``"class"``, ``"function"``.
        qualified_name: Full hierarchical path, e.g. ``"pkg::cls::method"``.
        file_path: Path to the source file that contains the symbol.
        line: Starting source line (1-based).
        end_line: Ending source line (1-based).
        source_text: Original SystemVerilog source text for this declaration.
        trivia_before: Comments immediately before this symbol.
        trivia_after: Trailing comments (``//!<`` style).
        attributes: Kind-specific data dictionary (see agent spec).
        children: Nested symbols.
    """

    name: str
    kind: str
    qualified_name: str
    file_path: Path
    line: int
    end_line: int
    source_text: str
    trivia_before: list[TriviaInfo] = field(default_factory=list)
    trivia_after: list[TriviaInfo] = field(default_factory=list)
    attributes: dict[str, Any] = field(default_factory=dict)
    children: list[SymbolInfo] = field(default_factory=list)


@dataclass
class Diagnostic:
    """A parse warning or error.

    Attributes:
        severity: One of ``"error"``, ``"warning"``, or ``"note"``.
        message: Human-readable diagnostic message.
        file_path: Path to the source file, or ``None`` if unavailable.
        line: Line number in the source (1-based), or ``None``.
        column: Column number in the source (1-based), or ``None``.
    """

    severity: str
    message: str
    file_path: Path | None
    line: int | None
    column: int | None


@dataclass
class ParseResult:
    """Result of parsing one or more SystemVerilog files.

    Attributes:
        file_paths: The paths that were parsed.
        symbols: Top-level symbols found across all files.
        diagnostics: Parse warnings and errors.
        success: ``True`` when no errors were emitted (warnings are OK).
    """

    file_paths: list[Path]
    symbols: list[SymbolInfo]
    diagnostics: list[Diagnostic]
    success: bool
