"""Type definition entity models for VeriScribe.

Covers ``typedef``, ``enum``, ``struct``, and ``union`` constructs
as documentable entities in the SystemVerilog documentation model.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from veriscribe.model.base import DocumentedEntity, EntityKind


@dataclass
class TypedefDoc(DocumentedEntity):
    """Documentation for a typedef declaration.

    Attributes:
        underlying_type: The type being aliased.
        is_forward: Whether this is a forward typedef declaration.
    """

    underlying_type: str = ""
    is_forward: bool = False

    def __post_init__(self) -> None:
        """Ensure kind is set correctly."""
        if self.kind != EntityKind.TYPEDEF:
            object.__setattr__(self, "kind", EntityKind.TYPEDEF)


@dataclass
class EnumMemberDoc(DocumentedEntity):
    """Documentation for a single enum member.

    Attributes:
        value: The explicit value assigned to this member, if any.
    """

    value: str | None = None

    def __post_init__(self) -> None:
        """Ensure kind is set correctly."""
        if self.kind != EntityKind.ENUM_MEMBER:
            object.__setattr__(self, "kind", EntityKind.ENUM_MEMBER)


@dataclass
class EnumDoc(DocumentedEntity):
    """Documentation for an enum type.

    Attributes:
        base_type: The base integer type of the enum.
        members: The enum member declarations.
    """

    base_type: str = ""
    members: list[EnumMemberDoc] = field(default_factory=list)

    def __post_init__(self) -> None:
        """Ensure kind is set correctly."""
        if self.kind != EntityKind.ENUM:
            object.__setattr__(self, "kind", EntityKind.ENUM)


@dataclass
class StructMemberDoc(DocumentedEntity):
    """Documentation for a struct or union member field.

    Attributes:
        type_str: The data type of this member.
    """

    type_str: str = ""


@dataclass
class StructDoc(DocumentedEntity):
    """Documentation for a struct type.

    Attributes:
        members: The struct member declarations.
        is_packed: Whether this is a packed struct.
    """

    members: list[StructMemberDoc] = field(default_factory=list)
    is_packed: bool = False

    def __post_init__(self) -> None:
        """Ensure kind is set correctly."""
        if self.kind != EntityKind.STRUCT:
            object.__setattr__(self, "kind", EntityKind.STRUCT)


@dataclass
class UnionDoc(DocumentedEntity):
    """Documentation for a union type.

    Attributes:
        members: The union member declarations.
        is_packed: Whether this is a packed union.
        is_tagged: Whether this is a tagged union.
    """

    members: list[StructMemberDoc] = field(default_factory=list)
    is_packed: bool = False
    is_tagged: bool = False

    def __post_init__(self) -> None:
        """Ensure kind is set correctly."""
        if self.kind != EntityKind.UNION:
            object.__setattr__(self, "kind", EntityKind.UNION)
