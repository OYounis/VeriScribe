"""AST visitor that converts pyslang symbols into ``SymbolInfo`` trees.

The visitor dispatches on ``SymbolKind`` to type-specific ``visit_*``
methods.  Unknown symbol kinds are logged as debug messages and skipped.
"""

from __future__ import annotations

import contextlib
import logging
from pathlib import Path
from typing import Any

from veriscribe.parser._types import SymbolInfo
from veriscribe.parser.trivia import TriviaExtractor

_log = logging.getLogger("veriscribe.parser.ast_visitors")

# Mapping from pyslang SymbolKind names to our normalised kind strings.
_KIND_MAP: dict[str, str] = {
    "Instance": "instance",
    "InstanceBody": "instance_body",
    "Module": "module",
    "Interface": "interface",
    "Program": "program",
    "Package": "package",
    "ClassType": "class",
    "Subroutine": "subroutine",
    "Port": "port",
    "InterfacePort": "port",
    "MultiPort": "port",
    "Parameter": "parameter",
    "TypeParameter": "parameter",
    "TypeAlias": "typedef",
    "ForwardingTypedef": "typedef",
    "EnumType": "enum",
    "PackedStructType": "struct",
    "UnpackedStructType": "struct",
    "PackedUnionType": "union",
    "UnpackedUnionType": "union",
    "CovergroupType": "covergroup",
    "CovergroupBody": "covergroup_body",
    "Coverpoint": "coverpoint",
    "CoverCross": "covercross",
    "ConstraintBlock": "constraint",
    "Property": "sv_property",
    "Sequence": "sequence",
    "Checker": "checker",
    "CheckerInstance": "checker",
    "ConfigBlock": "config",
    "Net": "net",
    "Variable": "variable",
    "ClassProperty": "variable",
    "ClockingBlock": "clocking_block",
    "GenerateBlock": "generate_block",
    "GenerateBlockArray": "generate_block",
    "ProceduralBlock": "always_block",
    "Modport": "modport",
    "ModportPort": "modport_port",
    "FormalArgument": "argument",
    "Field": "field",
    "EnumValue": "enum_value",
    "LetDecl": "let",
    "Definition": "definition",
    "Genvar": "genvar",
    "GenericClassDef": "class",
}


class ASTVisitor:
    """Visits every node in the pyslang AST and extracts ``SymbolInfo`` objects.

    Dispatches to type-specific ``visit_*`` methods based on ``symbol.kind``.
    Unknown symbol kinds are logged as debug messages and skipped.

    Args:
        trivia_extractor: Extracts comments from syntax nodes.
        source_manager: The pyslang ``SourceManager`` for resolving
            line / column / file information.
    """

    def __init__(self, trivia_extractor: TriviaExtractor, source_manager: Any) -> None:
        self.trivia_extractor = trivia_extractor
        self._sm: Any = source_manager

    # ------------------------------------------------------------------
    # Main dispatch
    # ------------------------------------------------------------------

    def visit(self, symbol: Any, parent_qname: str = "") -> SymbolInfo | None:
        """Main dispatch method.

        1. Determine the symbol kind.
        2. Build a qualified name (``parent::name``).
        3. Dispatch to the appropriate ``visit_*`` method.

        Args:
            symbol: A pyslang symbol.
            parent_qname: Qualified name of the parent.

        Returns:
            A ``SymbolInfo``, or ``None`` if the symbol should be skipped.
        """
        kind_str = self._symbol_kind_name(symbol)
        normalised = _KIND_MAP.get(kind_str)

        if normalised is None:
            _log.debug("Skipping unknown symbol kind: %s (name=%r)", kind_str, _safe_name(symbol))
            return None

        name = _safe_name(symbol)
        qname = f"{parent_qname}::{name}" if parent_qname else name

        # Skip compiler-generated helpers.
        if name in (
            "this",
            "randomize",
            "pre_randomize",
            "post_randomize",
            "get_randstate",
            "set_randstate",
            "srandom",
            "rand_mode",
            "constraint_mode",
        ):
            return None

        # Route to per-kind handler.
        if kind_str == "Instance":
            return self._visit_instance_top(symbol, qname, parent_qname)
        if kind_str == "Package":
            return self.visit_package(symbol, qname)
        if kind_str in ("ClassType", "GenericClassDef"):
            return self.visit_class(symbol, qname)
        if kind_str == "Subroutine":
            return self._visit_subroutine(symbol, qname)
        if kind_str in ("Port", "InterfacePort", "MultiPort"):
            return self.visit_port(symbol, qname)
        if kind_str in ("Parameter", "TypeParameter"):
            return self.visit_parameter(symbol, qname)
        if kind_str in ("TypeAlias", "ForwardingTypedef"):
            return self.visit_typedef(symbol, qname)
        if kind_str == "EnumType":
            return self.visit_enum(symbol, qname)
        if kind_str in ("PackedStructType", "UnpackedStructType"):
            return self.visit_struct(symbol, qname)
        if kind_str in ("PackedUnionType", "UnpackedUnionType"):
            return self.visit_union(symbol, qname)
        if kind_str in ("CovergroupType",):
            return self.visit_covergroup(symbol, qname)
        if kind_str == "ConstraintBlock":
            return self.visit_constraint(symbol, qname)
        if kind_str == "Property":
            return self.visit_property(symbol, qname)
        if kind_str == "Sequence":
            return self.visit_sequence(symbol, qname)
        if kind_str in ("Checker", "CheckerInstance"):
            return self.visit_checker(symbol, qname)
        if kind_str == "ConfigBlock":
            return self.visit_config(symbol, qname)
        if kind_str == "Net":
            return self.visit_net(symbol, qname)
        if kind_str in ("Variable", "ClassProperty"):
            return self.visit_variable(symbol, qname)
        if kind_str == "ClockingBlock":
            return self.visit_clocking_block(symbol, qname)
        if kind_str in ("GenerateBlock", "GenerateBlockArray"):
            return self.visit_generate(symbol, qname)
        if kind_str == "ProceduralBlock":
            return self.visit_always(symbol, qname)
        if kind_str == "Modport":
            return self.visit_modport(symbol, qname)
        if kind_str == "FormalArgument":
            return self.visit_argument(symbol, qname)
        if kind_str == "Field":
            return self.visit_field(symbol, qname)
        if kind_str == "LetDecl":
            return self.visit_let(symbol, qname)

        return None

    # ------------------------------------------------------------------
    # Compilation-unit scope (classes, standalone typedefs, etc.)
    # ------------------------------------------------------------------

    def visit_compilation_unit(
        self,
        cu: Any,
        output: list[SymbolInfo],
    ) -> None:
        """Visit a compilation unit and append top-level class/typedef symbols.

        This handles symbols that live at compilation-unit scope rather
        than inside a package or module.

        Args:
            cu: The pyslang ``CompilationUnitSymbol``.
            output: The list to append discovered ``SymbolInfo`` to.
        """
        seen_names: set[str] = set()
        collected: list[Any] = []

        def _visitor(sym: Any) -> bool:
            kind_name = self._symbol_kind_name(sym)
            name = _safe_name(sym)
            # Only visit direct children of the CU, not their sub-members.
            if kind_name == "CompilationUnit":
                return True  # recurse into CU itself
            if kind_name in (
                "ClassType",
                "GenericClassDef",
                "TypeAlias",
                "ForwardingTypedef",
                "Subroutine",
                "EnumType",
                "PackedStructType",
                "UnpackedStructType",
                "PackedUnionType",
                "UnpackedUnionType",
            ):
                # Deduplicate by name only — a GenericClassDef and its
                # default ClassType specialisation share the same name and
                # would both appear at CU scope; keep only the first one.
                # Also skip symbols that belong to a package (their
                # hierarchicalPath will contain "::").
                hp = ""
                with contextlib.suppress(Exception):
                    hp = sym.hierarchicalPath
                if name and name not in seen_names and "::" not in hp:
                    seen_names.add(name)
                    collected.append(sym)
            return False

        cu.visit(_visitor)
        for sym in collected:
            info = self.visit(sym)
            if info is not None:
                output.append(info)

    # ------------------------------------------------------------------
    # Definition handling (uninstantiated modules/interfaces)
    # ------------------------------------------------------------------

    def visit_definition(self, defn: Any) -> SymbolInfo | None:
        """Extract a ``SymbolInfo`` from an uninstantiated ``DefinitionSymbol``.

        When a module or interface is not instantiated it only appears
        as a ``DefinitionSymbol``.  We extract what we can from the
        syntax tree.

        Args:
            defn: A pyslang ``DefinitionSymbol``.

        Returns:
            A ``SymbolInfo``, or ``None`` if extraction fails.
        """
        name = _safe_name(defn)
        def_kind_str = str(getattr(defn, "definitionKind", ""))
        if "Interface" in def_kind_str:
            kind = "interface"
        elif "Program" in def_kind_str:
            kind = "program"
        else:
            kind = "module"

        syn = _safe_syntax(defn)
        source_text = str(syn) if syn else ""
        file_path, line, end_line = self._location_info(defn, syn)
        trivia_before = self.trivia_extractor.extract_leading_trivia(syn)
        trivia_after = self.trivia_extractor.extract_trailing_trivia(syn)

        return SymbolInfo(
            name=name,
            kind=kind,
            qualified_name=name,
            file_path=file_path,
            line=line,
            end_line=end_line,
            source_text=source_text,
            trivia_before=trivia_before,
            trivia_after=trivia_after,
            attributes={},
            children=[],
        )

    # ------------------------------------------------------------------
    # Per-kind visitors
    # ------------------------------------------------------------------

    def _visit_instance_top(
        self,
        inst: Any,
        qname: str,
        parent_qname: str,
    ) -> SymbolInfo | None:
        """Visit a top-level ``Instance`` (module or interface instantiation).

        For top-level instances this extracts the body members.  For
        instances inside modules (sub-instantiations) it captures
        the instantiation metadata.

        Args:
            inst: The pyslang ``InstanceSymbol``.
            qname: Qualified name.
            parent_qname: Parent qualified name.

        Returns:
            A ``SymbolInfo``.
        """
        body = getattr(inst, "body", None)
        if body is None:
            return None

        is_interface = getattr(inst, "isInterface", False)
        is_module = getattr(inst, "isModule", False)

        if is_interface:
            kind = "interface"
        elif not is_module:
            kind = "program"
        else:
            kind = "module"

        name = _safe_name(inst)
        syn = _safe_syntax(body)
        source_text = str(syn) if syn else ""
        file_path, line, end_line = self._location_info(body, syn)
        trivia_before = self.trivia_extractor.extract_leading_trivia(syn)
        trivia_after = self.trivia_extractor.extract_trailing_trivia(syn)

        # Classify children.
        children = self._visit_scope_members(body, qname)

        attrs = self._build_container_attributes(children, kind)

        return SymbolInfo(
            name=name,
            kind=kind,
            qualified_name=qname,
            file_path=file_path,
            line=line,
            end_line=end_line,
            source_text=source_text,
            trivia_before=trivia_before,
            trivia_after=trivia_after,
            attributes=attrs,
            children=children,
        )

    def visit_package(self, sym: Any, qname: str) -> SymbolInfo:
        """Visit a ``Package`` symbol.

        Args:
            sym: The pyslang package symbol.
            qname: Qualified name.

        Returns:
            A ``SymbolInfo`` for the package.
        """
        syn = _safe_syntax(sym)
        source_text = str(syn) if syn else ""
        file_path, line, end_line = self._location_info(sym, syn)
        trivia_before = self.trivia_extractor.extract_leading_trivia(syn)
        trivia_after = self.trivia_extractor.extract_trailing_trivia(syn)

        children = self._visit_scope_members(sym, qname)

        attrs: dict[str, Any] = {
            "typedefs": [c for c in children if c.kind == "typedef"],
            "enums": [c for c in children if c.kind == "enum"],
            "functions": [c for c in children if c.kind == "function"],
            "tasks": [c for c in children if c.kind == "task"],
            "classes": [c for c in children if c.kind == "class"],
            "parameters": [c for c in children if c.kind == "parameter"],
            "variables": [c for c in children if c.kind == "variable"],
        }

        return SymbolInfo(
            name=_safe_name(sym),
            kind="package",
            qualified_name=qname,
            file_path=file_path,
            line=line,
            end_line=end_line,
            source_text=source_text,
            trivia_before=trivia_before,
            trivia_after=trivia_after,
            attributes=attrs,
            children=children,
        )

    def visit_class(self, sym: Any, qname: str) -> SymbolInfo:
        """Visit a ``ClassType`` symbol.

        Args:
            sym: The pyslang class symbol.
            qname: Qualified name.

        Returns:
            A ``SymbolInfo`` for the class.
        """
        syn = _safe_syntax(sym)
        source_text = str(syn) if syn else ""
        file_path, line, end_line = self._location_info(sym, syn)
        trivia_before = self.trivia_extractor.extract_leading_trivia(syn)
        trivia_after = self.trivia_extractor.extract_trailing_trivia(syn)

        children = self._visit_scope_members(sym, qname)

        base_class: str | None = None
        try:
            bc = sym.baseClass
            if bc is not None:
                base_class = str(bc)
        except Exception:
            pass

        is_abstract = getattr(sym, "isAbstract", False)
        is_interface_cls = getattr(sym, "isInterface", False)

        implements: list[str] = []
        try:
            for iface in sym.implementedInterfaces:
                implements.append(str(iface))
        except Exception:
            pass

        attrs: dict[str, Any] = {
            "base_class": base_class,
            "implements": implements,
            "type_params": [],
            "is_virtual": is_abstract or is_interface_cls,
            "is_abstract": is_abstract,
            "lifetime": "automatic",
            "properties": [c for c in children if c.kind == "variable"],
            "methods": [c for c in children if c.kind in ("function", "task")],
            "constraints": [c for c in children if c.kind == "constraint"],
            "covergroups": [c for c in children if c.kind == "covergroup"],
        }

        return SymbolInfo(
            name=_safe_name(sym),
            kind="class",
            qualified_name=qname,
            file_path=file_path,
            line=line,
            end_line=end_line,
            source_text=source_text,
            trivia_before=trivia_before,
            trivia_after=trivia_after,
            attributes=attrs,
            children=children,
        )

    def _visit_subroutine(self, sym: Any, qname: str) -> SymbolInfo | None:
        """Visit a ``Subroutine`` (function or task) symbol.

        Args:
            sym: The pyslang subroutine symbol.
            qname: Qualified name.

        Returns:
            A ``SymbolInfo`` for the function or task.
        """
        sub_kind = str(getattr(sym, "subroutineKind", ""))
        kind = "task" if "Task" in sub_kind else "function"

        name = _safe_name(sym)
        syn = _safe_syntax(sym)
        source_text = str(syn) if syn else ""
        file_path, line, end_line = self._location_info(sym, syn)
        trivia_before = self.trivia_extractor.extract_leading_trivia(syn)
        trivia_after = self.trivia_extractor.extract_trailing_trivia(syn)

        # Arguments
        arguments: list[SymbolInfo] = []
        try:
            for arg in sym.arguments:
                arg_info = self.visit_argument(arg, f"{qname}::{_safe_name(arg)}")
                if arg_info is not None:
                    arguments.append(arg_info)
        except Exception:
            pass

        # Return type (functions only)
        return_type: str | None = None
        if kind == "function":
            try:
                rt = sym.returnType
                return_type = str(rt) if rt else None
            except Exception:
                pass

        # Flags
        flags = getattr(sym, "flags", None)
        flags_str = str(flags) if flags else ""
        is_virtual = getattr(sym, "isVirtual", False)
        is_static = "Static" in flags_str
        is_pure = "Pure" in flags_str
        is_extern = "InterfaceExtern" in flags_str
        is_dpi = "DPIImport" in flags_str

        attrs: dict[str, Any] = {
            "arguments": arguments,
            "return_type": return_type,
            "is_virtual": is_virtual,
            "is_static": is_static,
            "is_pure": is_pure,
            "is_extern": is_extern,
            "is_dpi": is_dpi,
            "lifetime": "automatic",
        }

        return SymbolInfo(
            name=name,
            kind=kind,
            qualified_name=qname,
            file_path=file_path,
            line=line,
            end_line=end_line,
            source_text=source_text,
            trivia_before=trivia_before,
            trivia_after=trivia_after,
            attributes=attrs,
            children=arguments,
        )

    def visit_port(self, sym: Any, qname: str) -> SymbolInfo:
        """Visit a ``Port`` symbol.

        Args:
            sym: The pyslang port symbol.
            qname: Qualified name.

        Returns:
            A ``SymbolInfo`` for the port.
        """
        name = _safe_name(sym)
        syn = _safe_syntax(sym)
        # Port symbols use a DeclaratorSyntax (just the identifier) as their
        # syntax node; the doc comments are on the parent AnsiPort declaration.
        # Walk up to the parent to capture leading trivia (e.g. /// @port ...).
        trivia_syn = syn
        with contextlib.suppress(Exception):
            parent = syn.parent if syn is not None else None
            if parent is not None:
                trivia_syn = parent
        source_text = str(syn) if syn else ""
        file_path, line, end_line = self._location_info(sym, syn)
        trivia_before = self.trivia_extractor.extract_leading_trivia(trivia_syn)
        trivia_after = self.trivia_extractor.extract_trailing_trivia(trivia_syn)

        direction = _direction_str(getattr(sym, "direction", None))

        # Type information
        type_str = ""
        width: int | None = None
        is_array = False
        dimensions = ""
        is_interface_port = False
        interface_name: str | None = None
        modport_name: str | None = None

        kind_name = self._symbol_kind_name(sym)
        if kind_name == "InterfacePort":
            is_interface_port = True
            with contextlib.suppress(Exception):
                interface_name = str(getattr(sym, "interfaceDef", "") or "")
        else:
            try:
                t = sym.type
                type_str = str(t)
                is_array = getattr(t, "isArray", False)
                with contextlib.suppress(Exception):
                    width = int(t.bitWidth)
                with contextlib.suppress(Exception):
                    fr = t.fixedRange
                    if fr is not None:
                        dimensions = str(fr)
            except Exception:
                pass

        attrs: dict[str, Any] = {
            "direction": direction,
            "type_str": type_str,
            "width": width,
            "is_array": is_array,
            "dimensions": dimensions,
            "is_interface": is_interface_port,
            "interface_name": interface_name,
            "modport_name": modport_name,
        }

        return SymbolInfo(
            name=name,
            kind="port",
            qualified_name=qname,
            file_path=file_path,
            line=line,
            end_line=end_line,
            source_text=source_text,
            trivia_before=trivia_before,
            trivia_after=trivia_after,
            attributes=attrs,
            children=[],
        )

    def visit_parameter(self, sym: Any, qname: str) -> SymbolInfo:
        """Visit a ``Parameter`` or ``TypeParameter`` symbol.

        Args:
            sym: The pyslang parameter symbol.
            qname: Qualified name.

        Returns:
            A ``SymbolInfo`` for the parameter.
        """
        name = _safe_name(sym)
        syn = _safe_syntax(sym)
        source_text = str(syn) if syn else ""
        file_path, line, end_line = self._location_info(sym, syn)
        trivia_before = self.trivia_extractor.extract_leading_trivia(syn)
        trivia_after = self.trivia_extractor.extract_trailing_trivia(syn)

        kind_name = self._symbol_kind_name(sym)
        is_type_param = kind_name == "TypeParameter"
        is_local = getattr(sym, "isLocalParam", False)

        type_str = ""
        default_value: str | None = None
        try:
            t = sym.type
            type_str = str(t)
        except Exception:
            pass
        try:
            v = sym.value
            if v is not None:
                default_value = str(v)
        except Exception:
            pass

        attrs: dict[str, Any] = {
            "type_str": type_str,
            "default_value": default_value,
            "is_local": is_local,
            "is_type_param": is_type_param,
        }

        return SymbolInfo(
            name=name,
            kind="parameter",
            qualified_name=qname,
            file_path=file_path,
            line=line,
            end_line=end_line,
            source_text=source_text,
            trivia_before=trivia_before,
            trivia_after=trivia_after,
            attributes=attrs,
            children=[],
        )

    def visit_typedef(self, sym: Any, qname: str) -> SymbolInfo:
        """Visit a ``TypeAlias`` or ``ForwardingTypedef`` symbol.

        Args:
            sym: The pyslang typedef symbol.
            qname: Qualified name.

        Returns:
            A ``SymbolInfo`` for the typedef.
        """
        name = _safe_name(sym)
        syn = _safe_syntax(sym)
        source_text = str(syn) if syn else ""
        file_path, line, end_line = self._location_info(sym, syn)
        trivia_before = self.trivia_extractor.extract_leading_trivia(syn)
        trivia_after = self.trivia_extractor.extract_trailing_trivia(syn)

        kind_name = self._symbol_kind_name(sym)
        is_forward = kind_name == "ForwardingTypedef"

        underlying = ""
        try:
            ct = sym.canonicalType
            underlying = str(ct)
        except Exception:
            pass

        attrs: dict[str, Any] = {
            "underlying_type": underlying,
            "is_forward": is_forward,
        }

        return SymbolInfo(
            name=name,
            kind="typedef",
            qualified_name=qname,
            file_path=file_path,
            line=line,
            end_line=end_line,
            source_text=source_text,
            trivia_before=trivia_before,
            trivia_after=trivia_after,
            attributes=attrs,
            children=[],
        )

    def visit_enum(self, sym: Any, qname: str) -> SymbolInfo:
        """Visit an ``EnumType`` symbol.

        Args:
            sym: The pyslang enum type symbol.
            qname: Qualified name.

        Returns:
            A ``SymbolInfo`` for the enum.
        """
        name = _safe_name(sym)
        syn = _safe_syntax(sym)
        source_text = str(syn) if syn else ""
        file_path, line, end_line = self._location_info(sym, syn)
        trivia_before = self.trivia_extractor.extract_leading_trivia(syn)
        trivia_after = self.trivia_extractor.extract_trailing_trivia(syn)

        base_type = ""
        try:
            bt = sym.baseType
            base_type = str(bt)
        except Exception:
            pass

        enum_members: list[dict[str, Any]] = []
        try:
            collected: list[Any] = []

            def _ev(s: Any) -> bool:
                if hasattr(s, "kind") and "EnumValue" in str(s.kind):
                    collected.append(s)
                return hasattr(s, "kind") and "EnumType" in str(s.kind)

            sym.visit(_ev)
            for ev in collected:
                val_str = str(getattr(ev, "value", ""))
                enum_members.append({"name": _safe_name(ev), "value": val_str, "trivia": []})
        except Exception:
            pass

        attrs: dict[str, Any] = {
            "base_type": base_type,
            "members": enum_members,
        }

        return SymbolInfo(
            name=name,
            kind="enum",
            qualified_name=qname,
            file_path=file_path,
            line=line,
            end_line=end_line,
            source_text=source_text,
            trivia_before=trivia_before,
            trivia_after=trivia_after,
            attributes=attrs,
            children=[],
        )

    def visit_struct(self, sym: Any, qname: str) -> SymbolInfo:
        """Visit a ``PackedStructType`` or ``UnpackedStructType`` symbol.

        Args:
            sym: The pyslang struct symbol.
            qname: Qualified name.

        Returns:
            A ``SymbolInfo`` for the struct.
        """
        name = _safe_name(sym)
        syn = _safe_syntax(sym)
        source_text = str(syn) if syn else ""
        file_path, line, end_line = self._location_info(sym, syn)
        trivia_before = self.trivia_extractor.extract_leading_trivia(syn)
        trivia_after = self.trivia_extractor.extract_trailing_trivia(syn)

        kind_name = self._symbol_kind_name(sym)
        is_packed = "Packed" in kind_name

        fields: list[SymbolInfo] = []
        try:
            collected: list[Any] = []

            def _fv(s: Any) -> bool:
                if hasattr(s, "kind") and "Field" in str(s.kind):
                    collected.append(s)
                return hasattr(s, "kind") and "Struct" in str(s.kind)

            sym.visit(_fv)
            for f in collected:
                fi = self.visit_field(f, f"{qname}::{_safe_name(f)}")
                if fi is not None:
                    fields.append(fi)
        except Exception:
            pass

        attrs: dict[str, Any] = {
            "members": fields,
            "is_packed": is_packed,
            "is_tagged": False,
        }

        return SymbolInfo(
            name=name,
            kind="struct",
            qualified_name=qname,
            file_path=file_path,
            line=line,
            end_line=end_line,
            source_text=source_text,
            trivia_before=trivia_before,
            trivia_after=trivia_after,
            attributes=attrs,
            children=fields,
        )

    def visit_union(self, sym: Any, qname: str) -> SymbolInfo:
        """Visit a ``PackedUnionType`` or ``UnpackedUnionType`` symbol.

        Args:
            sym: The pyslang union symbol.
            qname: Qualified name.

        Returns:
            A ``SymbolInfo`` for the union.
        """
        name = _safe_name(sym)
        syn = _safe_syntax(sym)
        source_text = str(syn) if syn else ""
        file_path, line, end_line = self._location_info(sym, syn)
        trivia_before = self.trivia_extractor.extract_leading_trivia(syn)
        trivia_after = self.trivia_extractor.extract_trailing_trivia(syn)

        kind_name = self._symbol_kind_name(sym)
        is_packed = "Packed" in kind_name
        is_tagged = getattr(sym, "isTaggedUnion", False)

        fields: list[SymbolInfo] = []
        try:
            collected: list[Any] = []

            def _fv(s: Any) -> bool:
                if hasattr(s, "kind") and "Field" in str(s.kind):
                    collected.append(s)
                return hasattr(s, "kind") and "Union" in str(s.kind)

            sym.visit(_fv)
            for f in collected:
                fi = self.visit_field(f, f"{qname}::{_safe_name(f)}")
                if fi is not None:
                    fields.append(fi)
        except Exception:
            pass

        attrs: dict[str, Any] = {
            "members": fields,
            "is_packed": is_packed,
            "is_tagged": is_tagged,
        }

        return SymbolInfo(
            name=name,
            kind="union",
            qualified_name=qname,
            file_path=file_path,
            line=line,
            end_line=end_line,
            source_text=source_text,
            trivia_before=trivia_before,
            trivia_after=trivia_after,
            attributes=attrs,
            children=fields,
        )

    def visit_covergroup(self, sym: Any, qname: str) -> SymbolInfo:
        """Visit a ``CovergroupType`` symbol.

        Args:
            sym: The pyslang covergroup symbol.
            qname: Qualified name.

        Returns:
            A ``SymbolInfo`` for the covergroup.
        """
        name = _safe_name(sym)
        syn = _safe_syntax(sym)
        source_text = str(syn) if syn else ""
        file_path, line, end_line = self._location_info(sym, syn)
        trivia_before = self.trivia_extractor.extract_leading_trivia(syn)
        trivia_after = self.trivia_extractor.extract_trailing_trivia(syn)

        attrs: dict[str, Any] = {
            "coverpoints": [],
            "crosses": [],
            "options": {},
        }

        return SymbolInfo(
            name=name,
            kind="covergroup",
            qualified_name=qname,
            file_path=file_path,
            line=line,
            end_line=end_line,
            source_text=source_text,
            trivia_before=trivia_before,
            trivia_after=trivia_after,
            attributes=attrs,
            children=[],
        )

    def visit_constraint(self, sym: Any, qname: str) -> SymbolInfo:
        """Visit a ``ConstraintBlock`` symbol.

        Args:
            sym: The pyslang constraint symbol.
            qname: Qualified name.

        Returns:
            A ``SymbolInfo`` for the constraint.
        """
        name = _safe_name(sym)
        syn = _safe_syntax(sym)
        source_text = str(syn) if syn else ""
        file_path, line, end_line = self._location_info(sym, syn)
        trivia_before = self.trivia_extractor.extract_leading_trivia(syn)
        trivia_after = self.trivia_extractor.extract_trailing_trivia(syn)

        flags_str = str(getattr(sym, "flags", ""))
        is_static = "Static" in flags_str

        attrs: dict[str, Any] = {
            "expression_text": source_text.strip(),
            "is_static": is_static,
        }

        return SymbolInfo(
            name=name,
            kind="constraint",
            qualified_name=qname,
            file_path=file_path,
            line=line,
            end_line=end_line,
            source_text=source_text,
            trivia_before=trivia_before,
            trivia_after=trivia_after,
            attributes=attrs,
            children=[],
        )

    def visit_property(self, sym: Any, qname: str) -> SymbolInfo:
        """Visit an assertion ``Property`` symbol.

        Args:
            sym: The pyslang property symbol.
            qname: Qualified name.

        Returns:
            A ``SymbolInfo`` for the assertion property.
        """
        name = _safe_name(sym)
        syn = _safe_syntax(sym)
        source_text = str(syn) if syn else ""
        file_path, line, end_line = self._location_info(sym, syn)
        trivia_before = self.trivia_extractor.extract_leading_trivia(syn)
        trivia_after = self.trivia_extractor.extract_trailing_trivia(syn)

        attrs: dict[str, Any] = {
            "formal_args": [],
            "expression_text": source_text.strip(),
            "is_local": False,
        }

        return SymbolInfo(
            name=name,
            kind="sv_property",
            qualified_name=qname,
            file_path=file_path,
            line=line,
            end_line=end_line,
            source_text=source_text,
            trivia_before=trivia_before,
            trivia_after=trivia_after,
            attributes=attrs,
            children=[],
        )

    def visit_sequence(self, sym: Any, qname: str) -> SymbolInfo:
        """Visit a ``Sequence`` symbol.

        Args:
            sym: The pyslang sequence symbol.
            qname: Qualified name.

        Returns:
            A ``SymbolInfo`` for the sequence.
        """
        name = _safe_name(sym)
        syn = _safe_syntax(sym)
        source_text = str(syn) if syn else ""
        file_path, line, end_line = self._location_info(sym, syn)
        trivia_before = self.trivia_extractor.extract_leading_trivia(syn)
        trivia_after = self.trivia_extractor.extract_trailing_trivia(syn)

        attrs: dict[str, Any] = {
            "formal_args": [],
            "expression_text": source_text.strip(),
        }

        return SymbolInfo(
            name=name,
            kind="sequence",
            qualified_name=qname,
            file_path=file_path,
            line=line,
            end_line=end_line,
            source_text=source_text,
            trivia_before=trivia_before,
            trivia_after=trivia_after,
            attributes=attrs,
            children=[],
        )

    def visit_checker(self, sym: Any, qname: str) -> SymbolInfo:
        """Visit a ``Checker`` symbol.

        Args:
            sym: The pyslang checker symbol.
            qname: Qualified name.

        Returns:
            A ``SymbolInfo`` for the checker.
        """
        name = _safe_name(sym)
        syn = _safe_syntax(sym)
        source_text = str(syn) if syn else ""
        file_path, line, end_line = self._location_info(sym, syn)
        trivia_before = self.trivia_extractor.extract_leading_trivia(syn)
        trivia_after = self.trivia_extractor.extract_trailing_trivia(syn)

        attrs: dict[str, Any] = {
            "ports": [],
            "properties": [],
            "sequences": [],
            "assertions": [],
        }

        return SymbolInfo(
            name=name,
            kind="checker",
            qualified_name=qname,
            file_path=file_path,
            line=line,
            end_line=end_line,
            source_text=source_text,
            trivia_before=trivia_before,
            trivia_after=trivia_after,
            attributes=attrs,
            children=[],
        )

    def visit_config(self, sym: Any, qname: str) -> SymbolInfo:
        """Visit a ``ConfigBlock`` symbol.

        Args:
            sym: The pyslang config symbol.
            qname: Qualified name.

        Returns:
            A ``SymbolInfo`` for the config block.
        """
        name = _safe_name(sym)
        syn = _safe_syntax(sym)
        source_text = str(syn) if syn else ""
        file_path, line, end_line = self._location_info(sym, syn)
        trivia_before = self.trivia_extractor.extract_leading_trivia(syn)
        trivia_after = self.trivia_extractor.extract_trailing_trivia(syn)

        attrs: dict[str, Any] = {
            "design_rules": [],
            "instance_rules": [],
        }

        return SymbolInfo(
            name=name,
            kind="config",
            qualified_name=qname,
            file_path=file_path,
            line=line,
            end_line=end_line,
            source_text=source_text,
            trivia_before=trivia_before,
            trivia_after=trivia_after,
            attributes=attrs,
            children=[],
        )

    def visit_net(self, sym: Any, qname: str) -> SymbolInfo:
        """Visit a ``Net`` symbol.

        Args:
            sym: The pyslang net symbol.
            qname: Qualified name.

        Returns:
            A ``SymbolInfo`` for the net.
        """
        name = _safe_name(sym)
        syn = _safe_syntax(sym)
        source_text = str(syn) if syn else ""
        file_path, line, end_line = self._location_info(sym, syn)
        trivia_before = self.trivia_extractor.extract_leading_trivia(syn)
        trivia_after = self.trivia_extractor.extract_trailing_trivia(syn)

        type_str = ""
        width: int | None = None
        dimensions = ""
        try:
            t = sym.type
            type_str = str(t)
            with contextlib.suppress(Exception):
                width = int(t.bitWidth)
            with contextlib.suppress(Exception):
                fr = t.fixedRange
                if fr is not None:
                    dimensions = str(fr)
        except Exception:
            pass

        attrs: dict[str, Any] = {
            "type_str": type_str,
            "width": width,
            "dimensions": dimensions,
            "net_type": "wire",
            "is_const": False,
        }

        return SymbolInfo(
            name=name,
            kind="net",
            qualified_name=qname,
            file_path=file_path,
            line=line,
            end_line=end_line,
            source_text=source_text,
            trivia_before=trivia_before,
            trivia_after=trivia_after,
            attributes=attrs,
            children=[],
        )

    def visit_variable(self, sym: Any, qname: str) -> SymbolInfo:
        """Visit a ``Variable`` or ``ClassProperty`` symbol.

        Args:
            sym: The pyslang variable symbol.
            qname: Qualified name.

        Returns:
            A ``SymbolInfo`` for the variable.
        """
        name = _safe_name(sym)
        syn = _safe_syntax(sym)
        source_text = str(syn) if syn else ""
        file_path, line, end_line = self._location_info(sym, syn)
        trivia_before = self.trivia_extractor.extract_leading_trivia(syn)
        trivia_after = self.trivia_extractor.extract_trailing_trivia(syn)

        type_str = ""
        width: int | None = None
        dimensions = ""
        try:
            t = sym.type
            type_str = str(t)
            with contextlib.suppress(Exception):
                width = int(t.bitWidth)
            with contextlib.suppress(Exception):
                fr = t.fixedRange
                if fr is not None:
                    dimensions = str(fr)
        except Exception:
            pass

        attrs: dict[str, Any] = {
            "type_str": type_str,
            "width": width,
            "dimensions": dimensions,
            "net_type": None,
            "is_const": False,
        }

        return SymbolInfo(
            name=name,
            kind="variable",
            qualified_name=qname,
            file_path=file_path,
            line=line,
            end_line=end_line,
            source_text=source_text,
            trivia_before=trivia_before,
            trivia_after=trivia_after,
            attributes=attrs,
            children=[],
        )

    def visit_clocking_block(self, sym: Any, qname: str) -> SymbolInfo:
        """Visit a ``ClockingBlock`` symbol.

        Args:
            sym: The pyslang clocking block symbol.
            qname: Qualified name.

        Returns:
            A ``SymbolInfo`` for the clocking block.
        """
        name = _safe_name(sym)
        syn = _safe_syntax(sym)
        source_text = str(syn) if syn else ""
        file_path, line, end_line = self._location_info(sym, syn)
        trivia_before = self.trivia_extractor.extract_leading_trivia(syn)
        trivia_after = self.trivia_extractor.extract_trailing_trivia(syn)

        attrs: dict[str, Any] = {
            "clock_event": "",
            "items": [],
        }

        return SymbolInfo(
            name=name,
            kind="clocking_block",
            qualified_name=qname,
            file_path=file_path,
            line=line,
            end_line=end_line,
            source_text=source_text,
            trivia_before=trivia_before,
            trivia_after=trivia_after,
            attributes=attrs,
            children=[],
        )

    def visit_generate(self, sym: Any, qname: str) -> SymbolInfo:
        """Visit a ``GenerateBlock`` or ``GenerateBlockArray`` symbol.

        Args:
            sym: The pyslang generate block symbol.
            qname: Qualified name.

        Returns:
            A ``SymbolInfo`` for the generate block.
        """
        name = _safe_name(sym)
        syn = _safe_syntax(sym)
        source_text = str(syn) if syn else ""
        file_path, line, end_line = self._location_info(sym, syn)
        trivia_before = self.trivia_extractor.extract_leading_trivia(syn)
        trivia_after = self.trivia_extractor.extract_trailing_trivia(syn)

        kind_name = self._symbol_kind_name(sym)
        gen_type = "for" if "Array" in kind_name else "if"

        children = self._visit_scope_members(sym, qname) if hasattr(sym, "visit") else []

        attrs: dict[str, Any] = {
            "generate_type": gen_type,
            "condition": "",
            "body_children": children,
        }

        return SymbolInfo(
            name=name or f"generate_{gen_type}",
            kind="generate_block",
            qualified_name=qname,
            file_path=file_path,
            line=line,
            end_line=end_line,
            source_text=source_text,
            trivia_before=trivia_before,
            trivia_after=trivia_after,
            attributes=attrs,
            children=children,
        )

    def visit_always(self, sym: Any, qname: str) -> SymbolInfo:
        """Visit a ``ProceduralBlock`` symbol (always, always_ff, etc.).

        Args:
            sym: The pyslang procedural block symbol.
            qname: Qualified name.

        Returns:
            A ``SymbolInfo`` for the always block.
        """
        name = _safe_name(sym)
        syn = _safe_syntax(sym)
        source_text = str(syn) if syn else ""
        file_path, line, end_line = self._location_info(sym, syn)
        trivia_before = self.trivia_extractor.extract_leading_trivia(syn)
        trivia_after = self.trivia_extractor.extract_trailing_trivia(syn)

        proc_kind = str(getattr(sym, "procedureKind", ""))
        always_type = "always"
        if "AlwaysFF" in proc_kind:
            always_type = "always_ff"
        elif "AlwaysComb" in proc_kind:
            always_type = "always_comb"
        elif "AlwaysLatch" in proc_kind:
            always_type = "always_latch"
        elif "Initial" in proc_kind:
            always_type = "initial"
        elif "Final" in proc_kind:
            always_type = "final"

        display_name = name if name else always_type

        attrs: dict[str, Any] = {
            "always_type": always_type,
            "sensitivity": None,
        }

        return SymbolInfo(
            name=display_name,
            kind="always_block",
            qualified_name=qname
            if name
            else f"{qname.rsplit('::', 1)[0]}::{always_type}"
            if "::" in qname
            else always_type,
            file_path=file_path,
            line=line,
            end_line=end_line,
            source_text=source_text,
            trivia_before=trivia_before,
            trivia_after=trivia_after,
            attributes=attrs,
            children=[],
        )

    def visit_modport(self, sym: Any, qname: str) -> SymbolInfo:
        """Visit a ``Modport`` symbol.

        Args:
            sym: The pyslang modport symbol.
            qname: Qualified name.

        Returns:
            A ``SymbolInfo`` for the modport.
        """
        name = _safe_name(sym)
        syn = _safe_syntax(sym)
        source_text = str(syn) if syn else ""
        file_path, line, end_line = self._location_info(sym, syn)
        trivia_before = self.trivia_extractor.extract_leading_trivia(syn)
        trivia_after = self.trivia_extractor.extract_trailing_trivia(syn)

        # Collect modport ports.
        port_list: list[dict[str, str]] = []
        try:
            collected: list[Any] = []

            def _mpv(s: Any) -> bool:
                kn = self._symbol_kind_name(s)
                if kn == "ModportPort":
                    collected.append(s)
                    return False
                return kn == "Modport"

            sym.visit(_mpv)
            for mp in collected:
                d = _direction_str(getattr(mp, "direction", None))
                port_list.append({"name": _safe_name(mp), "direction": d})
        except Exception:
            pass

        attrs: dict[str, Any] = {
            "port_list": port_list,
        }

        return SymbolInfo(
            name=name,
            kind="modport",
            qualified_name=qname,
            file_path=file_path,
            line=line,
            end_line=end_line,
            source_text=source_text,
            trivia_before=trivia_before,
            trivia_after=trivia_after,
            attributes=attrs,
            children=[],
        )

    def visit_argument(self, sym: Any, qname: str) -> SymbolInfo:
        """Visit a ``FormalArgument`` symbol.

        Args:
            sym: The pyslang formal argument symbol.
            qname: Qualified name.

        Returns:
            A ``SymbolInfo`` for the argument.
        """
        name = _safe_name(sym)
        syn = _safe_syntax(sym)
        source_text = str(syn) if syn else ""
        file_path, line, end_line = self._location_info(sym, syn)
        trivia_before = self.trivia_extractor.extract_leading_trivia(syn)
        trivia_after = self.trivia_extractor.extract_trailing_trivia(syn)

        direction = _direction_str(getattr(sym, "direction", None))

        type_str = ""
        try:
            t = sym.type
            type_str = str(t)
        except Exception:
            pass

        default_value: str | None = None
        try:
            dv = sym.defaultValue
            if dv is not None:
                default_value = str(dv)
        except Exception:
            pass

        attrs: dict[str, Any] = {
            "direction": direction,
            "type_str": type_str,
            "default_value": default_value,
        }

        return SymbolInfo(
            name=name,
            kind="argument",
            qualified_name=qname,
            file_path=file_path,
            line=line,
            end_line=end_line,
            source_text=source_text,
            trivia_before=trivia_before,
            trivia_after=trivia_after,
            attributes=attrs,
            children=[],
        )

    def visit_field(self, sym: Any, qname: str) -> SymbolInfo:
        """Visit a struct/union ``Field`` symbol.

        Args:
            sym: The pyslang field symbol.
            qname: Qualified name.

        Returns:
            A ``SymbolInfo`` for the field.
        """
        name = _safe_name(sym)
        syn = _safe_syntax(sym)
        source_text = str(syn) if syn else ""
        file_path, line, end_line = self._location_info(sym, syn)

        type_str = ""
        width: int | None = None
        try:
            t = sym.type
            type_str = str(t)
            with contextlib.suppress(Exception):
                width = int(t.bitWidth)
        except Exception:
            pass

        attrs: dict[str, Any] = {
            "type_str": type_str,
            "width": width,
        }

        return SymbolInfo(
            name=name,
            kind="field",
            qualified_name=qname,
            file_path=file_path,
            line=line,
            end_line=end_line,
            source_text=source_text,
            attributes=attrs,
            children=[],
        )

    def visit_let(self, sym: Any, qname: str) -> SymbolInfo:
        """Visit a ``LetDecl`` symbol.

        Args:
            sym: The pyslang let declaration symbol.
            qname: Qualified name.

        Returns:
            A ``SymbolInfo`` for the let declaration.
        """
        name = _safe_name(sym)
        syn = _safe_syntax(sym)
        source_text = str(syn) if syn else ""
        file_path, line, end_line = self._location_info(sym, syn)
        trivia_before = self.trivia_extractor.extract_leading_trivia(syn)
        trivia_after = self.trivia_extractor.extract_trailing_trivia(syn)

        attrs: dict[str, Any] = {
            "formal_args": [],
            "expression_text": source_text.strip(),
        }

        return SymbolInfo(
            name=name,
            kind="let",
            qualified_name=qname,
            file_path=file_path,
            line=line,
            end_line=end_line,
            source_text=source_text,
            trivia_before=trivia_before,
            trivia_after=trivia_after,
            attributes=attrs,
            children=[],
        )

    def visit_instance_child(self, sym: Any, qname: str) -> SymbolInfo | None:
        """Visit a sub-instance (module / interface instantiation inside a module).

        Args:
            sym: The pyslang ``InstanceSymbol``.
            qname: Qualified name.

        Returns:
            A ``SymbolInfo`` for the instance, or ``None``.
        """
        name = _safe_name(sym)
        syn = _safe_syntax(sym)
        source_text = str(syn) if syn else ""
        file_path, line, end_line = self._location_info(sym, syn)
        trivia_before = self.trivia_extractor.extract_leading_trivia(syn)
        trivia_after = self.trivia_extractor.extract_trailing_trivia(syn)

        module_name = ""
        try:
            defn = sym.definition
            module_name = _safe_name(defn) if defn else ""
        except Exception:
            try:
                body = sym.body
                module_name = _safe_name(body) if body else ""
            except Exception:
                pass

        attrs: dict[str, Any] = {
            "module_name": module_name,
            "connections": [],
            "parameter_overrides": [],
        }

        return SymbolInfo(
            name=name,
            kind="instance",
            qualified_name=qname,
            file_path=file_path,
            line=line,
            end_line=end_line,
            source_text=source_text,
            trivia_before=trivia_before,
            trivia_after=trivia_after,
            attributes=attrs,
            children=[],
        )

    # ------------------------------------------------------------------
    # Scope member iteration
    # ------------------------------------------------------------------

    def _visit_scope_members(self, scope: Any, parent_qname: str) -> list[SymbolInfo]:
        """Iterate over the direct members of a scope and visit each one.

        Uses the ``visit()`` callback on the pyslang scope, filtering
        to direct children only via ``hierarchicalPath`` comparison.

        Args:
            scope: A pyslang scope symbol (module body, package, class, etc.).
            parent_qname: Qualified name of the parent.

        Returns:
            A list of ``SymbolInfo`` for the direct children.
        """
        scope_path: str = ""
        with contextlib.suppress(Exception):
            scope_path = scope.hierarchicalPath

        # pyslang uses different separators depending on scope type:
        #   module bodies use "."  (e.g. "foo.clk")
        #   classes/packages use "::" (e.g. "my_class::x")
        # We detect which one by looking at the first child.
        seps = (".", "::")

        collected: list[Any] = []
        seen_keys: set[str] = set()

        def _visitor(sym: Any) -> bool:
            kind_name = self._symbol_kind_name(sym)
            name = _safe_name(sym)

            # Skip the scope symbol itself.
            try:
                hp = sym.hierarchicalPath
            except Exception:
                return False

            if hp == scope_path:
                # Same path as the scope itself.  This is either the scope
                # or a nameless child that inherits the parent's path
                # (e.g. ProceduralBlock, GenerateBlock).
                scope_kind = self._symbol_kind_name(scope)
                if kind_name == scope_kind and name == _safe_name(scope):
                    return True  # This is the scope node; recurse into it.
                # Nameless or same-path children are direct children.
                # Fall through to the dedup/skip logic below.

            else:
                # Check it is a direct child (one level deeper).
                is_direct = False
                if scope_path:
                    for sep in seps:
                        prefix = scope_path + sep
                        if hp.startswith(prefix):
                            rest = hp[len(prefix) :]
                            # Direct child: no further separator in the rest.
                            if "." not in rest and "::" not in rest:
                                is_direct = True
                                break
                    if not is_direct:
                        return False
                # When scope_path is empty, everything is at top level.

            # Dedup: same (kind, name) pair -- but allow multiple unnamed symbols
            # of the same kind (e.g. multiple always blocks).
            if name:
                key = f"{kind_name}:{name}"
                if key in seen_keys:
                    return False
                seen_keys.add(key)

            # Skip some compiler-generated symbols.
            if kind_name in (
                "TransparentMember",
                "WildcardImport",
                "ExplicitImport",
                "EmptyMember",
                "DeferredMember",
                "Attribute",
                "Genvar",
                "CovergroupBody",
                "CoverCrossBody",
                "StatementBlock",
                "InstanceBody",
                "CheckerInstanceBody",
            ):
                return False

            collected.append(sym)
            return False

        try:
            scope.visit(_visitor)
        except Exception:
            _log.debug("visit() failed on scope %s", scope_path)

        results: list[SymbolInfo] = []
        for sym in collected:
            kind_name = self._symbol_kind_name(sym)
            name = _safe_name(sym)
            child_qname = f"{parent_qname}::{name}" if parent_qname else name

            # For Instance symbols that are children (sub-instantiations),
            # use the instance-child handler rather than the top-level one.
            if kind_name == "Instance":
                info = self.visit_instance_child(sym, child_qname)
            else:
                info = self.visit(sym, parent_qname)

            if info is not None:
                results.append(info)

        return results

    # ------------------------------------------------------------------
    # Container attribute builder
    # ------------------------------------------------------------------

    @staticmethod
    def _build_container_attributes(
        children: list[SymbolInfo],
        kind: str,
    ) -> dict[str, Any]:
        """Build the ``attributes`` dict for a container (module/interface/program).

        Args:
            children: Already-visited child ``SymbolInfo`` objects.
            kind: The container kind string.

        Returns:
            An attributes dictionary.
        """
        attrs: dict[str, Any] = {
            "ports": [c for c in children if c.kind == "port"],
            "parameters": [c for c in children if c.kind == "parameter"],
            "localparams": [
                c for c in children if c.kind == "parameter" and c.attributes.get("is_local", False)
            ],
            "instances": [c for c in children if c.kind == "instance"],
            "nets": [c for c in children if c.kind == "net"],
            "variables": [c for c in children if c.kind == "variable"],
            "typedefs": [c for c in children if c.kind == "typedef"],
            "enums": [c for c in children if c.kind == "enum"],
            "functions": [c for c in children if c.kind == "function"],
            "tasks": [c for c in children if c.kind == "task"],
            "always_blocks": [c for c in children if c.kind == "always_block"],
            "generate_blocks": [c for c in children if c.kind == "generate_block"],
            "assertions": [c for c in children if c.kind == "assertion"],
            "clocking_blocks": [c for c in children if c.kind == "clocking_block"],
        }

        if kind == "interface":
            attrs["modports"] = [c for c in children if c.kind == "modport"]

        return attrs

    # ------------------------------------------------------------------
    # Utility helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _symbol_kind_name(sym: Any) -> str:
        """Return the simple kind name for a pyslang symbol.

        Args:
            sym: A pyslang symbol.

        Returns:
            A string like ``"Module"``, ``"Instance"``, etc.
        """
        try:
            kind = sym.kind
            kind_str = str(kind)
            if "." in kind_str:
                return kind_str.rsplit(".", 1)[-1]
            return kind_str
        except Exception:
            return ""

    def _location_info(
        self,
        sym: Any,
        syn: Any,
    ) -> tuple[Path, int, int]:
        """Extract file path, start line, and end line.

        Args:
            sym: The pyslang symbol.
            syn: The syntax node (may be ``None``).

        Returns:
            A tuple ``(file_path, line, end_line)``.
        """
        file_path = Path("unknown")
        line = 0
        end_line = 0

        try:
            loc = sym.location
            fname = self._sm.getFileName(loc)
            if fname:
                file_path = Path(fname)
            line = int(self._sm.getLineNumber(loc))
        except Exception:
            pass

        if syn is not None:
            try:
                sr = syn.sourceRange
                end_line = int(self._sm.getLineNumber(sr.end))
            except Exception:
                end_line = line
        else:
            end_line = line

        return file_path, line, end_line


# ------------------------------------------------------------------
# Module-level helpers
# ------------------------------------------------------------------


def _safe_name(sym: Any) -> str:
    """Safely get a symbol's name."""
    try:
        return str(sym.name)
    except Exception:
        return ""


def _safe_syntax(sym: Any) -> Any:
    """Safely get a symbol's syntax node."""
    try:
        return sym.syntax
    except Exception:
        return None


def _direction_str(direction: Any) -> str:
    """Convert a pyslang ``ArgumentDirection`` to a lowercase string.

    Args:
        direction: A pyslang ``ArgumentDirection`` enum value.

    Returns:
        One of ``"input"``, ``"output"``, ``"inout"``, ``"ref"``, or ``""``.
    """
    if direction is None:
        return ""
    d = str(direction)
    if "In" in d and "Out" not in d:
        return "input"
    if "Out" in d and "In" not in d:
        return "output"
    if "InOut" in d:
        return "inout"
    if "Ref" in d:
        return "ref"
    return ""
