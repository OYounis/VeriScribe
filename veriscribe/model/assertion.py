"""Assertion-related entity models for VeriScribe.

Covers SystemVerilog assertion properties, sequences, and assertion
statements (``assert``, ``assume``, ``cover``, ``restrict``).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from veriscribe.model.base import DocumentedEntity, EntityKind


@dataclass
class _AssertionArgDoc:
    """Lightweight argument descriptor for assertion formal arguments.

    Attributes:
        name: Argument name.
        type_str: Argument type string.
    """

    name: str = ""
    type_str: str = ""


@dataclass
class SVPropertyDoc(DocumentedEntity):
    """Documentation for a SystemVerilog assertion property.

    Attributes:
        formal_args: Formal argument list.
        expression_text: The property expression body text.
        is_local: Whether this is a local property.
    """

    formal_args: list[_AssertionArgDoc] = field(default_factory=list)
    expression_text: str = ""
    is_local: bool = False

    def __post_init__(self) -> None:
        """Ensure kind is set correctly."""
        if self.kind != EntityKind.SV_PROPERTY:
            object.__setattr__(self, "kind", EntityKind.SV_PROPERTY)


@dataclass
class SequenceDoc(DocumentedEntity):
    """Documentation for a SystemVerilog sequence.

    Attributes:
        formal_args: Formal argument list.
        expression_text: The sequence expression body text.
    """

    formal_args: list[_AssertionArgDoc] = field(default_factory=list)
    expression_text: str = ""

    def __post_init__(self) -> None:
        """Ensure kind is set correctly."""
        if self.kind != EntityKind.SEQUENCE:
            object.__setattr__(self, "kind", EntityKind.SEQUENCE)


@dataclass
class AssertionDoc(DocumentedEntity):
    """Documentation for an assertion statement.

    Attributes:
        assertion_type: The assertion keyword (``"assert"``, ``"assume"``,
            ``"cover"``, ``"restrict"``).
        property_text: The property expression text.
    """

    assertion_type: str = ""
    property_text: str = ""

    def __post_init__(self) -> None:
        """Ensure kind is set correctly."""
        if self.kind != EntityKind.ASSERTION:
            object.__setattr__(self, "kind", EntityKind.ASSERTION)
