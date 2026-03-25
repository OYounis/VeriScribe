"""Checker entity model for VeriScribe.

Covers the SystemVerilog ``checker`` construct.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from veriscribe.model.assertion import AssertionDoc, SequenceDoc, SVPropertyDoc
from veriscribe.model.base import DocumentedEntity, EntityKind
from veriscribe.model.module import PortDoc


@dataclass
class CheckerDoc(DocumentedEntity):
    """Documentation for a SystemVerilog checker.

    Checkers encapsulate assertion-related logic and can contain ports,
    properties, sequences, and assertions.

    Attributes:
        ports: Formal port declarations.
        properties: Property declarations.
        sequences: Sequence declarations.
        assertions: Assertion statements.
    """

    ports: list[PortDoc] = field(default_factory=list)
    properties: list[SVPropertyDoc] = field(default_factory=list)
    sequences: list[SequenceDoc] = field(default_factory=list)
    assertions: list[AssertionDoc] = field(default_factory=list)

    def __post_init__(self) -> None:
        """Ensure kind is set correctly."""
        if self.kind != EntityKind.CHECKER:
            object.__setattr__(self, "kind", EntityKind.CHECKER)
