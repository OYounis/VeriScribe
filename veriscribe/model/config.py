"""Config entity model for VeriScribe.

Covers the SystemVerilog ``config`` construct used for design configuration.
Note: this is *not* the VeriScribe tool configuration (see ``veriscribe.config``).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from veriscribe.model.base import DocumentedEntity, EntityKind


@dataclass
class ConfigDoc(DocumentedEntity):
    """Documentation for a SystemVerilog config block.

    Config blocks specify design configuration rules for library mapping
    and cell binding.

    Attributes:
        design_name: The design cell being configured.
        rules: Configuration rules as string descriptions.
    """

    design_name: str = ""
    rules: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        """Ensure kind is set correctly."""
        if self.kind != EntityKind.CONFIG:
            object.__setattr__(self, "kind", EntityKind.CONFIG)
