"""Doxygen-style comment parsing and extraction.

This package provides the comment parser, associator, and embedded diagram
extractors for VeriScribe. It transforms raw documentation comments (``///``,
``/** */``) into structured ``DocComment`` objects and maps them to their
corresponding SystemVerilog symbols.

Primary public API:
    - ``DoxygenParser``: Parses raw comment text into ``DocComment``.
    - ``CommentAssociator``: Maps ``SymbolInfo`` nodes to ``DocComment`` objects.
    - ``WavedromExtractor``: Extracts WaveDrom timing diagram JSON blocks.
    - ``MermaidExtractor``: Extracts Mermaid diagram source blocks.
"""

from __future__ import annotations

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

__all__ = [
    "CodeBlock",
    "CommentAssociator",
    "DeprecatedInfo",
    "DocComment",
    "DoxygenParser",
    "MermaidBlock",
    "MermaidExtractor",
    "ParamDoc",
    "PortTagDoc",
    "ReturnDoc",
    "SignalTagDoc",
    "WavedromBlock",
    "WavedromExtractor",
]
