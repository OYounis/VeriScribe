"""Graphviz DOT UML class diagram generator for SystemVerilog classes.

Generates UML class diagrams using Graphviz DOT output with HTML-like
labels for class boxes and proper UML edge styles for inheritance,
composition, and dependency relationships.
"""

from __future__ import annotations

import html
import logging
from pathlib import Path
from typing import TYPE_CHECKING

from veriscribe.config import UmlConfig
from veriscribe.model.base import Visibility

if TYPE_CHECKING:
    from veriscribe.model.classobj import ClassDoc, ClassPropertyDoc
    from veriscribe.model.function import FunctionDoc

_log = logging.getLogger("veriscribe.diagrams.uml_graphviz")

# Style constants
_CLASS_HEADER_BG = "#37474F"
_CLASS_HEADER_FG = "white"
_PROPS_BG = "#FAFAFA"
_METHODS_BG = "#F5F5F5"
_FONT_NAME = "Courier New"


class UMLGraphvizGenerator:
    """Generates Graphviz DOT UML class diagrams.

    Uses HTML-like labels (``<<TABLE>>``) for class boxes with three
    compartments (name, properties, methods) and proper UML edge styles.

    Args:
        config: UML diagram configuration.
    """

    def __init__(self, config: UmlConfig) -> None:
        self.config = config

    def generate_hierarchy(self, classes: list[ClassDoc]) -> str:
        """Generate DOT source for a class hierarchy.

        Args:
            classes: List of class documentation objects.

        Returns:
            DOT source string for the UML diagram.
        """
        all_names = {cls.name for cls in classes}
        lines: list[str] = [
            "digraph uml {",
            "    rankdir=TB;",
            f'    node [shape=plaintext, fontname="{_FONT_NAME}"];',
            f'    edge [fontname="{_FONT_NAME}"];',
            "",
        ]

        for cls in classes:
            node_label = self._build_class_node(cls)
            safe = _safe_dot_id(cls.name)
            lines.append(f"    {safe} [label=<{node_label}>];")
            lines.append("")

        for cls in classes:
            lines.extend(self._emit_edges(cls, all_names))

        lines.append("}")
        return "\n".join(lines)

    def render_to_file(self, classes: list[ClassDoc], output_path: Path, fmt: str = "svg") -> Path:
        """Render UML diagram to SVG/PNG file.

        Args:
            classes: Classes to include in the diagram.
            output_path: Destination file path (without extension).
            fmt: Output format (``"svg"`` or ``"png"``).

        Returns:
            Path to the rendered file.
        """
        try:
            import graphviz  # type: ignore[import-untyped]
        except ImportError:
            _log.warning("graphviz Python package not installed; cannot render UML to file")
            dot_path = output_path.with_suffix(".dot")
            dot_path.write_text(self.generate_hierarchy(classes), encoding="utf-8")
            return dot_path

        dot_source = self.generate_hierarchy(classes)
        graph = graphviz.Source(dot_source)
        rendered = graph.render(
            filename=str(output_path.with_suffix("")),
            format=fmt,
            cleanup=True,
        )
        return Path(rendered)

    def render_to_string(self, classes: list[ClassDoc]) -> str:
        """Render UML diagram to inline SVG string.

        Args:
            classes: Classes to include in the diagram.

        Returns:
            SVG markup string, or empty string on failure.
        """
        try:
            import graphviz
        except ImportError:
            _log.warning("graphviz Python package not installed; cannot render UML SVG")
            return ""

        dot_source = self.generate_hierarchy(classes)
        try:
            graph = graphviz.Source(dot_source)
            svg_bytes: str = graph.pipe(format="svg").decode("utf-8")
            lines = svg_bytes.split("\n")
            svg_lines = [
                ln for ln in lines if not ln.startswith("<?xml") and not ln.startswith("<!DOCTYPE")
            ]
            return "\n".join(svg_lines)
        except Exception:
            _log.warning("Failed to render UML SVG", exc_info=True)
            return ""

    def _build_class_node(self, cls: ClassDoc) -> str:
        """Build Graphviz HTML-like label for a UML class box.

        Three compartments:
        1. Class name (bold, centered, with <<abstract>> stereotype)
        2. Properties (visibility marker + type + name)
        3. Methods (visibility marker + return_type + name(args))

        Args:
            cls: The class to build the node for.

        Returns:
            HTML TABLE label string.
        """
        rows: list[str] = []

        # --- Header: class name ---
        stereotype = ""
        if cls.is_abstract or cls.is_virtual:
            stereotype = (
                f'<FONT COLOR="{_CLASS_HEADER_FG}" POINT-SIZE="9">'
                f"&lt;&lt;abstract&gt;&gt;</FONT><BR/>"
            )
        header = (
            f'<TR><TD BGCOLOR="{_CLASS_HEADER_BG}" ALIGN="CENTER">'
            f"{stereotype}"
            f'<FONT COLOR="{_CLASS_HEADER_FG}" POINT-SIZE="12">'
            f"<B>{_esc(cls.name)}</B></FONT>"
            f"</TD></TR>"
        )
        rows.append(header)

        # --- Properties compartment ---
        if self.config.show_properties and cls.properties:
            prop_lines: list[str] = []
            for prop in cls.properties:
                prop_lines.append(f"{_esc(self._format_property(prop))}<BR/>")
            props_content = "".join(prop_lines)
            rows.append(f'<TR><TD BGCOLOR="{_PROPS_BG}" ALIGN="LEFT">{props_content}</TD></TR>')
        else:
            rows.append(f'<TR><TD BGCOLOR="{_PROPS_BG}" ALIGN="LEFT"> </TD></TR>')

        # --- Methods compartment ---
        if self.config.show_methods and cls.methods:
            method_lines: list[str] = []
            for method in cls.methods:
                method_lines.append(f"{_esc(self._format_method(method))}<BR/>")
            methods_content = "".join(method_lines)
            rows.append(f'<TR><TD BGCOLOR="{_METHODS_BG}" ALIGN="LEFT">{methods_content}</TD></TR>')
        else:
            rows.append(f'<TR><TD BGCOLOR="{_METHODS_BG}" ALIGN="LEFT"> </TD></TR>')

        body = "\n            ".join(rows)
        return (
            f'\n        <TABLE BORDER="1" CELLBORDER="0" CELLSPACING="0" '
            f'CELLPADDING="4">\n            {body}\n        </TABLE>\n    '
        )

    def _emit_edges(self, cls: ClassDoc, all_classes: set[str]) -> list[str]:
        """Generate DOT edge lines for a class's relationships.

        Args:
            cls: The class to emit edges for.
            all_classes: Set of all class names in the diagram.

        Returns:
            List of DOT edge lines.
        """
        lines: list[str] = []
        safe = _safe_dot_id(cls.name)

        # Inheritance
        if (
            "inheritance" in self.config.relationship_types
            and cls.base_class
            and cls.base_class in all_classes
        ):
            parent = _safe_dot_id(cls.base_class)
            lines.append(self._build_edge(safe, parent, "inheritance"))

        # Composition
        if "composition" in self.config.relationship_types:
            seen: set[str] = set()
            for prop in cls.properties:
                type_name = _extract_type_name(prop.type_str)
                if type_name in all_classes and type_name != cls.name and type_name not in seen:
                    seen.add(type_name)
                    lines.append(self._build_edge(safe, _safe_dot_id(type_name), "composition"))

        # Dependency
        if "dependency" in self.config.relationship_types:
            seen_dep: set[str] = set()
            comp_types = {_extract_type_name(p.type_str) for p in cls.properties}
            for method in cls.methods:
                for ref in _extract_referenced_types(method):
                    if (
                        ref in all_classes
                        and ref != cls.name
                        and ref not in seen_dep
                        and ref not in comp_types
                    ):
                        seen_dep.add(ref)
                        lines.append(self._build_edge(safe, _safe_dot_id(ref), "dependency"))

        return lines

    def _build_edge(self, from_class: str, to_class: str, rel_type: str) -> str:
        """Build a UML relationship edge.

        Args:
            from_class: Source node ID.
            to_class: Target node ID.
            rel_type: Relationship type (``"inheritance"``, ``"composition"``,
                or ``"dependency"``).

        Returns:
            DOT edge line string.
        """
        if rel_type == "inheritance":
            return f"    {from_class} -> {to_class} [arrowhead=empty, style=solid];"
        elif rel_type == "composition":
            return f"    {from_class} -> {to_class} [arrowhead=diamond, style=solid];"
        else:  # dependency
            return f"    {from_class} -> {to_class} [arrowhead=open, style=dashed];"

    def _format_property(self, prop: ClassPropertyDoc) -> str:
        """Format property for DOT label.

        Args:
            prop: The property to format.

        Returns:
            Formatted property string.
        """
        vis = _vis_marker(prop.visibility)
        type_str = prop.type_str if prop.type_str else "logic"
        return f"{vis} {type_str} {prop.name}"

    def _format_method(self, method: FunctionDoc) -> str:
        """Format method for DOT label.

        Args:
            method: The method to format.

        Returns:
            Formatted method string.
        """
        vis = _vis_marker(method.visibility)
        ret = method.return_type if method.return_type else "void"
        args: list[str] = []
        for arg in method.arguments:
            arg_str = f"{arg.type_str} {arg.name}" if arg.type_str else arg.name
            args.append(arg_str)
        args_str = ", ".join(args)
        return f"{vis} {ret} {method.name}({args_str})"


def _esc(text: str) -> str:
    """Escape text for Graphviz HTML labels.

    Args:
        text: The text to escape.

    Returns:
        Escaped text.
    """
    return html.escape(text, quote=True)


def _safe_dot_id(name: str) -> str:
    """Convert a name to a safe DOT identifier.

    Args:
        name: The original name.

    Returns:
        DOT-safe identifier.
    """
    return name.replace("::", "__").replace(".", "_")


def _vis_marker(vis: Visibility) -> str:
    """Map Visibility to UML marker character.

    Args:
        vis: The visibility level.

    Returns:
        UML visibility marker: ``+``, ``#``, or ``-``.
    """
    mapping = {
        Visibility.PUBLIC: "+",
        Visibility.PROTECTED: "#",
        Visibility.LOCAL: "-",
    }
    return mapping.get(vis, "+")


def _extract_type_name(type_str: str) -> str:
    """Extract the base type name from a type string.

    Args:
        type_str: Full type string.

    Returns:
        Base type name.
    """
    name = type_str.split("[")[0].strip()
    name = name.split("#")[0].strip()
    parts = name.split()
    return parts[-1] if parts else name


def _extract_referenced_types(method: FunctionDoc) -> set[str]:
    """Extract type names referenced in a method's signature.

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
