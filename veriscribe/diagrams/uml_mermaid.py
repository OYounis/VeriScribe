"""Mermaid classDiagram generator for SystemVerilog class hierarchies.

Generates Mermaid ``classDiagram`` source from ``ClassDoc`` objects,
supporting inheritance, composition, dependency relationships, visibility
markers, and abstract stereotypes.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from veriscribe.config import UmlConfig
from veriscribe.model.base import Visibility

if TYPE_CHECKING:
    from veriscribe.model.classobj import ClassDoc, ClassPropertyDoc
    from veriscribe.model.function import FunctionDoc
    from veriscribe.model.package import PackageDoc

_log = logging.getLogger("veriscribe.diagrams.uml_mermaid")


class UMLMermaidGenerator:
    """Generates Mermaid classDiagram source from ClassDoc objects.

    Supports:
    - Inheritance relationships (<|--)
    - Composition (class members that are other classes) (*--)
    - Dependency (function args that reference other classes) (..>)
    - Visibility markers (+, -, #)
    - Abstract class annotations (<<abstract>>)
    - Type parameters shown as generics
    - Constraint annotations (<<constraint>> stereotypes)

    Args:
        config: UML diagram configuration.
    """

    def __init__(self, config: UmlConfig) -> None:
        self.config = config

    def generate_hierarchy(self, classes: list[ClassDoc]) -> str:
        """Generate Mermaid classDiagram for a set of related classes.

        Emits ``classDiagram`` header, then for each class emits its
        definition block and relationship edges.

        Args:
            classes: List of class documentation objects.

        Returns:
            Mermaid classDiagram source string.
        """
        lines: list[str] = ["classDiagram"]
        all_names = {cls.name for cls in classes}

        for cls in classes:
            lines.extend(self._emit_class_block(cls))

        for cls in classes:
            lines.extend(self._emit_relationships(cls, all_names))

        return "\n".join(lines)

    def generate_single_class(self, cls: ClassDoc, include_related: bool = True) -> str:
        """Generate diagram for one class and its direct relationships.

        Args:
            cls: The class to generate a diagram for.
            include_related: Whether to include related classes.

        Returns:
            Mermaid classDiagram source string.
        """
        classes: list[ClassDoc] = [cls]
        if include_related:
            if cls.base_class_ref is not None:
                classes.append(cls.base_class_ref)
            classes.extend(cls.derived_classes)
        return self.generate_hierarchy(classes)

    def generate_package_classes(self, package: PackageDoc) -> str:
        """Generate diagram for all classes in a package.

        Args:
            package: The package whose classes to diagram.

        Returns:
            Mermaid classDiagram source string.
        """
        return self.generate_hierarchy(package.classes)

    def _emit_class_block(self, cls: ClassDoc) -> list[str]:
        """Generate Mermaid lines for a class definition.

        Args:
            cls: The class to emit.

        Returns:
            List of Mermaid source lines.
        """
        safe_name = _safe_id(cls.name)
        lines: list[str] = [f"    class {safe_name} {{"]

        if cls.is_abstract or cls.is_virtual:
            lines.append("        <<abstract>>")

        if self.config.show_properties:
            for prop in cls.properties:
                lines.append(f"        {self._format_property(prop)}")

        if self.config.show_methods:
            for method in cls.methods:
                lines.append(f"        {self._format_method(method)}")

        if self.config.show_constraints:
            for constraint in cls.constraints:
                lines.append(f"        <<constraint>> {_safe_id(constraint.name)}")

        lines.append("    }")

        # Add display name alias if different from safe_name
        if safe_name != cls.name:
            lines.append(f'    {safe_name} : "{cls.name}"')

        return lines

    def _emit_relationships(self, cls: ClassDoc, all_classes: set[str]) -> list[str]:
        """Generate relationship lines.

        - Inheritance: ``ParentClass <|-- ChildClass``
        - Composition: ``Container *-- Contained``
        - Dependency: ``User ..> Used``

        Args:
            cls: The class to emit relationships for.
            all_classes: Set of all class names in the diagram.

        Returns:
            List of Mermaid relationship lines.
        """
        lines: list[str] = []
        safe_name = _safe_id(cls.name)

        # Inheritance
        if (
            "inheritance" in self.config.relationship_types
            and cls.base_class
            and cls.base_class in all_classes
        ):
            parent = _safe_id(cls.base_class)
            lines.append(f"    {parent} <|-- {safe_name}")

        # Composition - properties whose type is another class
        if "composition" in self.config.relationship_types:
            seen_comp: set[str] = set()
            for prop in cls.properties:
                type_name = _extract_type_name(prop.type_str)
                if (
                    type_name in all_classes
                    and type_name != cls.name
                    and type_name not in seen_comp
                ):
                    seen_comp.add(type_name)
                    lines.append(f"    {safe_name} *-- {_safe_id(type_name)}")

        # Dependency - method args/returns referencing other classes
        if "dependency" in self.config.relationship_types:
            seen_dep: set[str] = set()
            comp_types = {_extract_type_name(p.type_str) for p in cls.properties}
            for method in cls.methods:
                ref_types = _extract_referenced_types(method)
                for ref in ref_types:
                    if (
                        ref in all_classes
                        and ref != cls.name
                        and ref not in seen_dep
                        and ref not in comp_types
                    ):
                        seen_dep.add(ref)
                        lines.append(f"    {safe_name} ..> {_safe_id(ref)}")

        return lines

    def _visibility_marker(self, vis: Visibility) -> str:
        """Map Visibility enum to Mermaid marker.

        Args:
            vis: The visibility level.

        Returns:
            Mermaid visibility character: ``+`` (public), ``#`` (protected),
            ``-`` (local).
        """
        mapping = {
            Visibility.PUBLIC: "+",
            Visibility.PROTECTED: "#",
            Visibility.LOCAL: "-",
        }
        return mapping.get(vis, "+")

    def _format_property(self, prop: ClassPropertyDoc) -> str:
        """Format a class property for Mermaid display.

        Args:
            prop: The property to format.

        Returns:
            Formatted property string like ``'+bit[31:0] addr'``.
        """
        vis = self._visibility_marker(prop.visibility)
        annotations: list[str] = []
        if prop.is_rand:
            annotations.append("rand")
        if prop.is_randc:
            annotations.append("randc")
        if prop.is_static:
            annotations.append("static")

        prefix = f"{'<<' + ' '.join(annotations) + '>> ' if annotations else ''}"
        type_str = prop.type_str if prop.type_str else "logic"
        return f"{vis}{prefix}{type_str} {prop.name}"

    def _format_method(self, method: FunctionDoc) -> str:
        """Format a method for Mermaid display.

        Args:
            method: The method to format.

        Returns:
            Formatted method string like ``'+void build_phase(uvm_phase phase)'``.
        """
        vis = self._visibility_marker(method.visibility)
        ret = method.return_type if method.return_type else "void"
        args: list[str] = []
        for arg in method.arguments:
            arg_str = f"{arg.type_str} {arg.name}" if arg.type_str else arg.name
            args.append(arg_str)
        args_str = ", ".join(args)
        return f"{vis}{ret} {method.name}({args_str})"


def _safe_id(name: str) -> str:
    """Convert a SystemVerilog name to a Mermaid-safe identifier.

    Replaces ``::`` with ``__`` since Mermaid does not support ``::``
    in identifiers.

    Args:
        name: The original name.

    Returns:
        Mermaid-safe identifier string.
    """
    return name.replace("::", "__")


def _extract_type_name(type_str: str) -> str:
    """Extract the base type name from a type string.

    Strips array dimensions and parameterization to get the core type name.

    Args:
        type_str: Full type string (e.g. ``"MyClass [3:0]"``).

    Returns:
        Base type name (e.g. ``"MyClass"``).
    """
    # Strip array dimensions
    name = type_str.split("[")[0].strip()
    # Strip parameterization
    name = name.split("#")[0].strip()
    # Take last token if there are qualifiers
    parts = name.split()
    return parts[-1] if parts else name


def _extract_referenced_types(method: FunctionDoc) -> set[str]:
    """Extract type names referenced in a method's signature.

    Looks at argument types and return type.

    Args:
        method: The method to inspect.

    Returns:
        Set of type name strings.
    """
    refs: set[str] = set()
    if method.return_type:
        name = _extract_type_name(method.return_type)
        if name and name not in _SV_BUILTINS:
            refs.add(name)
    for arg in method.arguments:
        if arg.type_str:
            name = _extract_type_name(arg.type_str)
            if name and name not in _SV_BUILTINS:
                refs.add(name)
    return refs


# Common SV built-in types that should not be treated as class references
_SV_BUILTINS = frozenset(
    {
        "bit",
        "logic",
        "reg",
        "wire",
        "integer",
        "int",
        "byte",
        "shortint",
        "longint",
        "real",
        "shortreal",
        "realtime",
        "time",
        "string",
        "void",
        "chandle",
        "event",
        "signed",
        "unsigned",
    }
)
