"""Interface and modport entity models for VeriScribe.

Covers ``interface`` and ``modport`` constructs. ``InterfaceDoc`` extends
``ModuleDoc`` since interfaces share most structural elements with modules.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from veriscribe.model.base import DocumentedEntity, EntityKind
from veriscribe.model.module import ModuleDoc, PortDoc


@dataclass
class ModportDoc(DocumentedEntity):
    """Documentation for a modport declaration.

    Attributes:
        port_list: Ports included in this modport view.
    """

    port_list: list[PortDoc] = field(default_factory=list)

    def __post_init__(self) -> None:
        """Ensure kind is set correctly."""
        if self.kind != EntityKind.MODPORT:
            object.__setattr__(self, "kind", EntityKind.MODPORT)


@dataclass
class InterfaceDoc(ModuleDoc):
    """Documentation for an interface (extends ModuleDoc with modports).

    Attributes:
        modports: Modport declarations within this interface.
    """

    modports: list[ModportDoc] = field(default_factory=list)

    def __post_init__(self) -> None:
        """Ensure kind is set to INTERFACE."""
        if self.kind != EntityKind.INTERFACE:
            object.__setattr__(self, "kind", EntityKind.INTERFACE)
