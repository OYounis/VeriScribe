"""Covergroup-related entity models for VeriScribe.

Covers ``covergroup``, ``coverpoint``, ``cross``, and bin constructs.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from veriscribe.model.base import DocumentedEntity, EntityKind


@dataclass
class BinDoc:
    """A single bin definition within a coverpoint.

    Attributes:
        name: The bin name.
        expression: The bin value expression.
        description: Optional description text.
    """

    name: str
    expression: str = ""
    description: str = ""


@dataclass
class CoverpointDoc(DocumentedEntity):
    """Documentation for a coverpoint.

    Attributes:
        expression: The coverpoint sample expression.
        bins: Bin definitions within the coverpoint.
    """

    expression: str = ""
    bins: list[BinDoc] = field(default_factory=list)

    def __post_init__(self) -> None:
        """Ensure kind is set correctly."""
        if self.kind != EntityKind.COVERPOINT:
            object.__setattr__(self, "kind", EntityKind.COVERPOINT)


@dataclass
class CrossDoc(DocumentedEntity):
    """Documentation for a cross coverage definition.

    Attributes:
        coverpoints: Names of the coverpoints being crossed.
    """

    coverpoints: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        """Ensure kind is set correctly."""
        if self.kind != EntityKind.CROSS:
            object.__setattr__(self, "kind", EntityKind.CROSS)


@dataclass
class CovergroupDoc(DocumentedEntity):
    """Documentation for a covergroup.

    Attributes:
        coverpoints: Coverpoint definitions.
        crosses: Cross coverage definitions.
        sample_event: The sample triggering event expression.
        options: Covergroup option key-value pairs.
    """

    coverpoints: list[CoverpointDoc] = field(default_factory=list)
    crosses: list[CrossDoc] = field(default_factory=list)
    sample_event: str | None = None
    options: dict[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        """Ensure kind is set correctly."""
        if self.kind != EntityKind.COVERGROUP:
            object.__setattr__(self, "kind", EntityKind.COVERGROUP)
