"""Constraint entity model for VeriScribe.

Covers SystemVerilog ``constraint`` blocks within classes.
"""

from __future__ import annotations

from dataclasses import dataclass

from veriscribe.model.base import DocumentedEntity, EntityKind


@dataclass
class ConstraintDoc(DocumentedEntity):
    """Documentation for a constraint block.

    Attributes:
        expression_text: The constraint body expression text.
        is_static: Whether declared as a static constraint.
        is_pure: Whether declared as pure (in abstract class).
    """

    expression_text: str = ""
    is_static: bool = False
    is_pure: bool = False

    def __post_init__(self) -> None:
        """Ensure kind is set correctly."""
        if self.kind != EntityKind.CONSTRAINT:
            object.__setattr__(self, "kind", EntityKind.CONSTRAINT)
