"""SystemVerilog parser subsystem using pyslang."""

from __future__ import annotations

from veriscribe.parser._types import (
    Diagnostic,
    ParseResult,
    SymbolInfo,
    TriviaInfo,
)
from veriscribe.parser.sv_parser import SVParser
from veriscribe.parser.trivia import TriviaExtractor

__all__ = [
    "Diagnostic",
    "ParseResult",
    "SVParser",
    "SymbolInfo",
    "TriviaExtractor",
    "TriviaInfo",
]
