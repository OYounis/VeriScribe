"""Base classes and common types for the VeriScribe documentation model.

This module defines the foundational types used by all documented entity
representations: the ``EntityKind`` enum listing every documentable
SystemVerilog construct, the ``Visibility`` enum for access control, and
the ``DocumentedEntity`` base dataclass that every concrete entity inherits.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any


class EntityKind(Enum):
    """All documentable SystemVerilog construct types (IEEE 1800-2023)."""

    MODULE = "module"
    INTERFACE = "interface"
    MODPORT = "modport"
    CLASS = "class"
    PACKAGE = "package"
    PROGRAM = "program"
    FUNCTION = "function"
    TASK = "task"
    PARAMETER = "parameter"
    PORT = "port"
    TYPEDEF = "typedef"
    ENUM = "enum"
    ENUM_MEMBER = "enum_member"
    STRUCT = "struct"
    UNION = "union"
    COVERGROUP = "covergroup"
    COVERPOINT = "coverpoint"
    CROSS = "cross"
    CONSTRAINT = "constraint"
    SV_PROPERTY = "sv_property"
    SEQUENCE = "sequence"
    ASSERTION = "assertion"
    CHECKER = "checker"
    CONFIG = "config"
    BIND = "bind"
    CLOCKING_BLOCK = "clocking_block"
    GENERATE_BLOCK = "generate_block"
    LET = "let"
    NET = "net"
    VARIABLE = "variable"
    ALWAYS_BLOCK = "always_block"
    INSTANCE = "instance"
    ARGUMENT = "argument"


class Visibility(Enum):
    """Access visibility for class members."""

    PUBLIC = "public"
    PROTECTED = "protected"
    LOCAL = "local"


@dataclass
class DocumentedEntity:
    """Base class for all documented SystemVerilog entities.

    Every concrete entity type (``ModuleDoc``, ``ClassDoc``, etc.) inherits
    from this base, which captures metadata common to all constructs:
    location, documentation text, cross-reference tags, and provenance.

    Attributes:
        name: The simple (unqualified) name of the entity.
        qualified_name: Fully qualified hierarchical name (e.g. ``"pkg::cls"``).
        kind: The kind of SystemVerilog construct.
        file_path: Path to the source file containing this entity.
        line_number: Starting source line (1-based).
        end_line: Ending source line (1-based).
        brief: One-line summary from ``@brief``.
        description: Full description body (Markdown).
        tags: Arbitrary tag collections keyed by tag name.
        wavedrom_blocks: Extracted WaveDrom JSON blocks.
        mermaid_blocks: Extracted Mermaid diagram text blocks.
        deprecated: Whether the entity is marked ``@deprecated``.
        deprecated_message: Deprecation reason text.
        since: Version the entity was introduced (``@since``).
        author: Author tag value.
        version: Version tag value.
        see_also: List of ``@see`` cross-reference strings.
        notes: List of ``@note`` text blocks.
        warnings_doc: List of ``@warning`` text blocks.
        examples: List of ``@example`` code blocks.
        todos: List of ``@todo`` items.
        custom_tags: User-defined tag collections.
        source_text: Original SystemVerilog source text.
        group: Documentation group name (``@ingroup``).
        parent: Parent entity, if any.
    """

    name: str
    qualified_name: str
    kind: EntityKind
    file_path: Path
    line_number: int
    end_line: int
    brief: str = ""
    description: str = ""
    tags: dict[str, list[str]] = field(default_factory=dict)
    wavedrom_blocks: list[dict[str, Any]] = field(default_factory=list)
    mermaid_blocks: list[str] = field(default_factory=list)
    deprecated: bool = False
    deprecated_message: str = ""
    since: str | None = None
    author: str | None = None
    version: str | None = None
    see_also: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    warnings_doc: list[str] = field(default_factory=list)
    examples: list[str] = field(default_factory=list)
    todos: list[str] = field(default_factory=list)
    custom_tags: dict[str, list[str]] = field(default_factory=dict)
    source_text: str = ""
    group: str | None = None
    parent: DocumentedEntity | None = field(default=None, repr=False)
    _resolved_see_also: list[DocumentedEntity] = field(default_factory=list, repr=False)

    @property
    def is_documented(self) -> bool:
        """Return True if this entity has any documentation attached."""
        return bool(self.brief or self.description)

    @property
    def anchor_id(self) -> str:
        """Return an HTML-safe anchor ID for linking."""
        return self.qualified_name.replace("::", "-").replace(".", "-").lower()

    @property
    def display_kind(self) -> str:
        """Return a human-readable kind string."""
        return self.kind.value.replace("_", " ").title()
