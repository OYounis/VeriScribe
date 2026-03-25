"""Documentation model dataclasses and registry.

This package defines the complete internal documentation model for VeriScribe,
covering every documentable SystemVerilog construct as a typed dataclass.
The ``DocRegistry`` provides lookup, search, and cross-reference resolution.
The ``ModelBuilder`` merges parser output with documentation comments.
"""

from __future__ import annotations

from veriscribe.model.assertion import AssertionDoc, SequenceDoc, SVPropertyDoc
from veriscribe.model.base import DocumentedEntity, EntityKind, Visibility
from veriscribe.model.bind import BindDoc
from veriscribe.model.builder import DocComment, ModelBuilder, ParamDoc, build_model
from veriscribe.model.checker import CheckerDoc
from veriscribe.model.classobj import ClassDoc, ClassPropertyDoc
from veriscribe.model.config import ConfigDoc
from veriscribe.model.constraint import ConstraintDoc
from veriscribe.model.covergroup import (
    BinDoc,
    CovergroupDoc,
    CoverpointDoc,
    CrossDoc,
)
from veriscribe.model.function import ArgumentDoc, FunctionDoc, TaskDoc
from veriscribe.model.hierarchy import (
    HierarchyBuilder,
    HierarchyNode,
    HierarchyTree,
)
from veriscribe.model.interface import InterfaceDoc, ModportDoc
from veriscribe.model.module import (
    AlwaysBlockDoc,
    ClockingBlockDoc,
    GenerateBlockDoc,
    InstanceDoc,
    ModuleDoc,
    ParameterDoc,
    PortDoc,
    SignalDoc,
)
from veriscribe.model.package import PackageDoc
from veriscribe.model.program import ProgramDoc
from veriscribe.model.registry import DocRegistry, DocStats
from veriscribe.model.typedef import (
    EnumDoc,
    EnumMemberDoc,
    StructDoc,
    StructMemberDoc,
    TypedefDoc,
    UnionDoc,
)

__all__ = [
    "AlwaysBlockDoc",
    "ArgumentDoc",
    "AssertionDoc",
    "BinDoc",
    "BindDoc",
    "CheckerDoc",
    "ClassDoc",
    "ClassPropertyDoc",
    "ClockingBlockDoc",
    "ConfigDoc",
    "ConstraintDoc",
    "CovergroupDoc",
    "CoverpointDoc",
    "CrossDoc",
    "DocComment",
    "DocRegistry",
    "DocStats",
    "DocumentedEntity",
    "EntityKind",
    "EnumDoc",
    "EnumMemberDoc",
    "FunctionDoc",
    "GenerateBlockDoc",
    "HierarchyBuilder",
    "HierarchyNode",
    "HierarchyTree",
    "InstanceDoc",
    "InterfaceDoc",
    "ModportDoc",
    "ModelBuilder",
    "ModuleDoc",
    "PackageDoc",
    "ParamDoc",
    "ParameterDoc",
    "PortDoc",
    "ProgramDoc",
    "SVPropertyDoc",
    "SequenceDoc",
    "SignalDoc",
    "StructDoc",
    "StructMemberDoc",
    "TaskDoc",
    "TypedefDoc",
    "UnionDoc",
    "Visibility",
    "build_model",
]
