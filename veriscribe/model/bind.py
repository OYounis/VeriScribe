"""Bind entity model for VeriScribe.

Covers the SystemVerilog ``bind`` construct for binding modules/interfaces
to design instances.
"""

from __future__ import annotations

from dataclasses import dataclass

from veriscribe.model.base import DocumentedEntity, EntityKind


@dataclass
class BindDoc(DocumentedEntity):
    """Documentation for a SystemVerilog bind directive.

    Bind directives instantiate a module or interface inside another
    design hierarchy without modifying the original source.

    Attributes:
        target_name: The name of the target module/instance being bound to.
        bound_module: The name of the module being bound (instantiated).
        instance_name: The instance name of the bound module.
    """

    target_name: str = ""
    bound_module: str = ""
    instance_name: str = ""

    def __post_init__(self) -> None:
        """Ensure kind is set correctly."""
        if self.kind != EntityKind.BIND:
            object.__setattr__(self, "kind", EntityKind.BIND)
