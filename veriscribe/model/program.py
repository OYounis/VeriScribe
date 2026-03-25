"""Program entity model for VeriScribe.

Covers the ``program`` construct, which is structurally similar to a module.
"""

from __future__ import annotations

from dataclasses import dataclass

from veriscribe.model.base import EntityKind
from veriscribe.model.module import ModuleDoc


@dataclass
class ProgramDoc(ModuleDoc):
    """Documentation for a SystemVerilog program block.

    A program is structurally similar to a module but is used for
    testbench scheduling semantics. Inherits all fields from ``ModuleDoc``.
    """

    def __post_init__(self) -> None:
        """Ensure kind is set to PROGRAM."""
        if self.kind != EntityKind.PROGRAM:
            object.__setattr__(self, "kind", EntityKind.PROGRAM)
