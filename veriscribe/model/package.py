"""Package entity model for VeriScribe.

Covers the ``package`` construct that aggregates types, classes,
functions, tasks, and constants.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from veriscribe.model.base import DocumentedEntity, EntityKind
from veriscribe.model.classobj import ClassDoc
from veriscribe.model.function import FunctionDoc, TaskDoc
from veriscribe.model.module import SignalDoc
from veriscribe.model.typedef import EnumDoc, StructDoc, TypedefDoc, UnionDoc


@dataclass
class PackageDoc(DocumentedEntity):
    """Complete documentation for a SystemVerilog package.

    Attributes:
        imports: Package import statements.
        typedefs: Typedef declarations.
        enums: Enum type declarations.
        structs: Struct type declarations.
        unions: Union type declarations.
        classes: Class declarations.
        functions: Function declarations.
        tasks: Task declarations.
        constants: Constant/parameter declarations.
    """

    imports: list[str] = field(default_factory=list)
    typedefs: list[TypedefDoc] = field(default_factory=list)
    enums: list[EnumDoc] = field(default_factory=list)
    structs: list[StructDoc] = field(default_factory=list)
    unions: list[UnionDoc] = field(default_factory=list)
    classes: list[ClassDoc] = field(default_factory=list)
    functions: list[FunctionDoc] = field(default_factory=list)
    tasks: list[TaskDoc] = field(default_factory=list)
    constants: list[SignalDoc] = field(default_factory=list)

    def __post_init__(self) -> None:
        """Ensure kind is set correctly."""
        if self.kind != EntityKind.PACKAGE:
            object.__setattr__(self, "kind", EntityKind.PACKAGE)
