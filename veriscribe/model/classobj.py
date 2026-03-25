"""Class-related entity models for VeriScribe.

Covers ``class``, class properties, and class-level documentation.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from veriscribe.model.base import DocumentedEntity, EntityKind, Visibility
from veriscribe.model.constraint import ConstraintDoc
from veriscribe.model.covergroup import CovergroupDoc
from veriscribe.model.function import FunctionDoc
from veriscribe.model.module import ParameterDoc


@dataclass
class ClassPropertyDoc(DocumentedEntity):
    """Documentation for a class property (field/member variable).

    Attributes:
        type_str: The property type string.
        is_rand: Whether declared ``rand``.
        is_randc: Whether declared ``randc``.
        is_static: Whether declared ``static``.
        is_const: Whether declared ``const``.
        visibility: Access visibility.
        default_value: Default value expression, if any.
    """

    type_str: str = ""
    is_rand: bool = False
    is_randc: bool = False
    is_static: bool = False
    is_const: bool = False
    visibility: Visibility = Visibility.PUBLIC
    default_value: str | None = None

    def __post_init__(self) -> None:
        """Ensure kind is set correctly."""
        if self.kind != EntityKind.VARIABLE:
            object.__setattr__(self, "kind", EntityKind.VARIABLE)


@dataclass
class ClassDoc(DocumentedEntity):
    """Complete documentation for a SystemVerilog class.

    Attributes:
        base_class: Name of the base class, if any.
        base_class_ref: Resolved reference to the base ClassDoc.
        implements: List of interface class names implemented.
        type_params: Type parameter declarations.
        properties: Class property declarations.
        methods: Method (function) declarations.
        constraints: Constraint block declarations.
        covergroups: Covergroup declarations.
        is_virtual: Whether declared virtual.
        is_abstract: Whether considered abstract (has pure virtual methods).
        lifetime: Default lifetime (``"automatic"`` or ``"static"``).
        derived_classes: Classes that extend this class (populated during resolution).
        uml_svg: Generated UML diagram SVG, if any.
    """

    base_class: str | None = None
    base_class_ref: ClassDoc | None = field(default=None, repr=False)
    implements: list[str] = field(default_factory=list)
    type_params: list[ParameterDoc] = field(default_factory=list)
    properties: list[ClassPropertyDoc] = field(default_factory=list)
    methods: list[FunctionDoc] = field(default_factory=list)
    constraints: list[ConstraintDoc] = field(default_factory=list)
    covergroups: list[CovergroupDoc] = field(default_factory=list)
    is_virtual: bool = False
    is_abstract: bool = False
    lifetime: str = "automatic"
    derived_classes: list[ClassDoc] = field(default_factory=list, repr=False)
    uml_svg: str | None = field(default=None, repr=False)

    def __post_init__(self) -> None:
        """Ensure kind is set correctly."""
        if self.kind != EntityKind.CLASS:
            object.__setattr__(self, "kind", EntityKind.CLASS)
