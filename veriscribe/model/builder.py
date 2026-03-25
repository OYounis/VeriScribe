"""Model builder that merges parser output with documentation comments.

Provides ``ModelBuilder`` which converts ``SymbolInfo`` trees (from the parser)
and ``DocComment`` maps (from the comment parser) into fully-typed
``DocumentedEntity`` objects registered in a ``DocRegistry``.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

from veriscribe.comments.doxygen_parser import DocComment, ParamDoc
from veriscribe.model.assertion import AssertionDoc, SequenceDoc, SVPropertyDoc
from veriscribe.model.base import DocumentedEntity, EntityKind, Visibility
from veriscribe.model.bind import BindDoc
from veriscribe.model.checker import CheckerDoc
from veriscribe.model.classobj import ClassDoc, ClassPropertyDoc
from veriscribe.model.config import ConfigDoc
from veriscribe.model.constraint import ConstraintDoc
from veriscribe.model.covergroup import CovergroupDoc
from veriscribe.model.function import ArgumentDoc, FunctionDoc, TaskDoc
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
    detect_clock_reset,
)
from veriscribe.model.package import PackageDoc
from veriscribe.model.program import ProgramDoc
from veriscribe.model.registry import DocRegistry
from veriscribe.model.typedef import (
    EnumDoc,
    StructDoc,
    TypedefDoc,
    UnionDoc,
)
from veriscribe.parser._types import ParseResult, SymbolInfo

_log = logging.getLogger("veriscribe.model.builder")


# ---------------------------------------------------------------------------
# Kind string mapping
# ---------------------------------------------------------------------------

_KIND_MAP: dict[str, EntityKind] = {
    "module": EntityKind.MODULE,
    "interface": EntityKind.INTERFACE,
    "modport": EntityKind.MODPORT,
    "class": EntityKind.CLASS,
    "package": EntityKind.PACKAGE,
    "program": EntityKind.PROGRAM,
    "function": EntityKind.FUNCTION,
    "task": EntityKind.TASK,
    "parameter": EntityKind.PARAMETER,
    "port": EntityKind.PORT,
    "typedef": EntityKind.TYPEDEF,
    "enum": EntityKind.ENUM,
    "enum_member": EntityKind.ENUM_MEMBER,
    "struct": EntityKind.STRUCT,
    "union": EntityKind.UNION,
    "covergroup": EntityKind.COVERGROUP,
    "coverpoint": EntityKind.COVERPOINT,
    "cross": EntityKind.CROSS,
    "constraint": EntityKind.CONSTRAINT,
    "property": EntityKind.SV_PROPERTY,
    "sv_property": EntityKind.SV_PROPERTY,
    "sequence": EntityKind.SEQUENCE,
    "assertion": EntityKind.ASSERTION,
    "checker": EntityKind.CHECKER,
    "config": EntityKind.CONFIG,
    "bind": EntityKind.BIND,
    "clocking_block": EntityKind.CLOCKING_BLOCK,
    "generate_block": EntityKind.GENERATE_BLOCK,
    "let": EntityKind.LET,
    "net": EntityKind.NET,
    "variable": EntityKind.VARIABLE,
    "always_block": EntityKind.ALWAYS_BLOCK,
    "always": EntityKind.ALWAYS_BLOCK,
    "always_ff": EntityKind.ALWAYS_BLOCK,
    "always_comb": EntityKind.ALWAYS_BLOCK,
    "always_latch": EntityKind.ALWAYS_BLOCK,
    "instance": EntityKind.INSTANCE,
    "argument": EntityKind.ARGUMENT,
}


def _resolve_kind(kind_str: str) -> EntityKind:
    """Resolve a kind string from the parser to an EntityKind enum value.

    Args:
        kind_str: The kind string from ``SymbolInfo.kind``.

    Returns:
        The corresponding ``EntityKind``.
    """
    return _KIND_MAP.get(kind_str.lower(), EntityKind.VARIABLE)


# ---------------------------------------------------------------------------
# ModelBuilder
# ---------------------------------------------------------------------------


_BuilderFn = Callable[[SymbolInfo, DocComment | None], DocumentedEntity]


class ModelBuilder:
    """Converts SymbolInfo + DocComment pairs into DocumentedEntity objects.

    The builder walks the symbol tree produced by the parser, creates the
    appropriate typed entity for each symbol, attaches documentation from
    the corresponding ``DocComment`` (if any), and registers everything in
    a ``DocRegistry``.

    Args:
        top_modules: Optional list of top-level module names for hierarchy.
    """

    def __init__(self, top_modules: list[str] | None = None) -> None:
        """Initialise the model builder.

        Args:
            top_modules: Optional list of top-level module names.
        """
        self.registry = DocRegistry()
        self.top_modules = top_modules or []
        self._warnings: list[str] = []

    def build(
        self,
        parse_results: list[ParseResult],
        doc_comments: dict[str, DocComment] | None = None,
    ) -> DocRegistry:
        """Build the full documentation model from parse results.

        Args:
            parse_results: List of parse results from the parser.
            doc_comments: Map of qualified_name to DocComment.

        Returns:
            A populated ``DocRegistry``.
        """
        if doc_comments is None:
            doc_comments = {}

        for result in parse_results:
            for sym in result.symbols:
                self._process_symbol(sym, doc_comments, parent=None)

        self.registry.resolve_references()
        self.registry.build_hierarchies(self.top_modules if self.top_modules else None)

        if self._warnings:
            for warning in self._warnings:
                _log.warning("%s", warning)

        return self.registry

    def _process_symbol(
        self,
        sym: SymbolInfo,
        doc_comments: dict[str, DocComment],
        parent: DocumentedEntity | None,
    ) -> DocumentedEntity | None:
        """Process a single symbol and its children recursively.

        Args:
            sym: The symbol info from the parser.
            doc_comments: Map of qualified_name to DocComment.
            parent: The parent entity, if any.

        Returns:
            The created entity, or None if the kind is unrecognized.
        """
        doc = doc_comments.get(sym.qualified_name)
        entity = self._build_entity(sym, doc)
        if entity is None:
            return None

        entity.parent = parent
        self.registry.register(entity)

        # Process children for container entities
        self._process_children(entity, sym, doc_comments)

        return entity

    def _build_entity(self, sym: SymbolInfo, doc: DocComment | None) -> DocumentedEntity | None:
        """Create the appropriate entity subclass from SymbolInfo + DocComment.

        Dispatches to the correct builder method based on the symbol kind.

        Args:
            sym: The symbol info.
            doc: The documentation comment, if any.

        Returns:
            The created entity, or None on failure.
        """
        kind = _resolve_kind(sym.kind)

        builders: dict[EntityKind, _BuilderFn] = {
            EntityKind.MODULE: self._build_module,
            EntityKind.INTERFACE: self._build_interface,
            EntityKind.CLASS: self._build_class,
            EntityKind.PACKAGE: self._build_package,
            EntityKind.PROGRAM: self._build_program,
            EntityKind.FUNCTION: self._build_function,
            EntityKind.TASK: self._build_task,
            EntityKind.PORT: self._build_port,
            EntityKind.PARAMETER: self._build_parameter,
            EntityKind.INSTANCE: self._build_instance,
            EntityKind.TYPEDEF: self._build_typedef,
            EntityKind.ENUM: self._build_enum,
            EntityKind.STRUCT: self._build_struct,
            EntityKind.UNION: self._build_union,
            EntityKind.COVERGROUP: self._build_covergroup,
            EntityKind.CONSTRAINT: self._build_constraint,
            EntityKind.SV_PROPERTY: self._build_sv_property,
            EntityKind.SEQUENCE: self._build_sequence,
            EntityKind.ASSERTION: self._build_assertion,
            EntityKind.ALWAYS_BLOCK: self._build_always_block,
            EntityKind.CHECKER: self._build_checker,
            EntityKind.CONFIG: self._build_config,
            EntityKind.BIND: self._build_bind,
            EntityKind.VARIABLE: self._build_variable,
            EntityKind.NET: self._build_variable,
        }

        builder = builders.get(kind)
        entity = builder(sym, doc) if builder is not None else self._build_generic(sym, doc, kind)

        if entity is not None and doc is not None:
            self._apply_doc_comment(entity, doc)

        return entity

    def _base_kwargs(self, sym: SymbolInfo, kind: EntityKind) -> dict[str, Any]:
        """Build the common keyword arguments for an entity constructor.

        Args:
            sym: The symbol info.
            kind: The entity kind.

        Returns:
            Dict of keyword arguments for the entity dataclass.
        """
        return {
            "name": sym.name,
            "qualified_name": sym.qualified_name,
            "kind": kind,
            "file_path": sym.file_path,
            "line_number": sym.line,
            "end_line": sym.end_line,
            "source_text": sym.source_text,
        }

    # -- Entity builders ---------------------------------------------------

    def _build_module(self, sym: SymbolInfo, doc: DocComment | None) -> ModuleDoc:
        """Build a ModuleDoc from a symbol.

        Args:
            sym: The module symbol info.
            doc: The documentation comment.

        Returns:
            A ModuleDoc entity.
        """
        return ModuleDoc(**self._base_kwargs(sym, EntityKind.MODULE))

    def _build_interface(self, sym: SymbolInfo, doc: DocComment | None) -> InterfaceDoc:
        """Build an InterfaceDoc from a symbol.

        Args:
            sym: The interface symbol info.
            doc: The documentation comment.

        Returns:
            An InterfaceDoc entity.
        """
        return InterfaceDoc(**self._base_kwargs(sym, EntityKind.INTERFACE))

    def _build_class(self, sym: SymbolInfo, doc: DocComment | None) -> ClassDoc:
        """Build a ClassDoc from a symbol.

        Args:
            sym: The class symbol info.
            doc: The documentation comment.

        Returns:
            A ClassDoc entity.
        """
        attrs = sym.attributes
        return ClassDoc(
            **self._base_kwargs(sym, EntityKind.CLASS),
            base_class=attrs.get("base_class"),
            is_virtual=bool(attrs.get("is_virtual", False)),
            is_abstract=bool(attrs.get("is_abstract", False)),
            lifetime=str(attrs.get("lifetime", "automatic")),
        )

    def _build_package(self, sym: SymbolInfo, doc: DocComment | None) -> PackageDoc:
        """Build a PackageDoc from a symbol.

        Args:
            sym: The package symbol info.
            doc: The documentation comment.

        Returns:
            A PackageDoc entity.
        """
        return PackageDoc(**self._base_kwargs(sym, EntityKind.PACKAGE))

    def _build_program(self, sym: SymbolInfo, doc: DocComment | None) -> ProgramDoc:
        """Build a ProgramDoc from a symbol.

        Args:
            sym: The program symbol info.
            doc: The documentation comment.

        Returns:
            A ProgramDoc entity.
        """
        return ProgramDoc(**self._base_kwargs(sym, EntityKind.PROGRAM))

    def _build_function(self, sym: SymbolInfo, doc: DocComment | None) -> FunctionDoc:
        """Build a FunctionDoc from a symbol.

        Args:
            sym: The function symbol info.
            doc: The documentation comment.

        Returns:
            A FunctionDoc entity.
        """
        attrs = sym.attributes
        vis_str = str(attrs.get("visibility", "public"))
        try:
            visibility = Visibility(vis_str)
        except ValueError:
            visibility = Visibility.PUBLIC

        func = FunctionDoc(
            **self._base_kwargs(sym, EntityKind.FUNCTION),
            return_type=attrs.get("return_type"),
            is_virtual=bool(attrs.get("is_virtual", False)),
            is_static=bool(attrs.get("is_static", False)),
            is_pure=bool(attrs.get("is_pure", False)),
            is_extern=bool(attrs.get("is_extern", False)),
            is_dpi=bool(attrs.get("is_dpi", False)),
            visibility=visibility,
            lifetime=str(attrs.get("lifetime", "automatic")),
        )

        # Match @param docs to actual arguments
        if doc is not None:
            self._match_params(doc.params, func.arguments)

        return func

    def _build_task(self, sym: SymbolInfo, doc: DocComment | None) -> TaskDoc:
        """Build a TaskDoc from a symbol.

        Args:
            sym: The task symbol info.
            doc: The documentation comment.

        Returns:
            A TaskDoc entity.
        """
        attrs = sym.attributes
        vis_str = str(attrs.get("visibility", "public"))
        try:
            visibility = Visibility(vis_str)
        except ValueError:
            visibility = Visibility.PUBLIC

        return TaskDoc(
            **self._base_kwargs(sym, EntityKind.TASK),
            is_virtual=bool(attrs.get("is_virtual", False)),
            is_static=bool(attrs.get("is_static", False)),
            is_extern=bool(attrs.get("is_extern", False)),
            visibility=visibility,
            lifetime=str(attrs.get("lifetime", "automatic")),
        )

    def _build_port(self, sym: SymbolInfo, doc: DocComment | None) -> PortDoc:
        """Build a PortDoc from a symbol.

        Args:
            sym: The port symbol info.
            doc: The documentation comment.

        Returns:
            A PortDoc entity.
        """
        attrs = sym.attributes
        port = PortDoc(
            **self._base_kwargs(sym, EntityKind.PORT),
            direction=str(attrs.get("direction", "")),
            type_str=str(attrs.get("type_str", "")),
            width=attrs.get("width"),
            is_array=bool(attrs.get("is_array", False)),
            dimensions=str(attrs.get("dimensions", "")),
            is_interface_port=bool(attrs.get("is_interface_port", False)),
            interface_name=attrs.get("interface_name"),
            modport_name=attrs.get("modport_name"),
        )
        detect_clock_reset(port)
        return port

    def _build_parameter(self, sym: SymbolInfo, doc: DocComment | None) -> ParameterDoc:
        """Build a ParameterDoc from a symbol.

        Args:
            sym: The parameter symbol info.
            doc: The documentation comment.

        Returns:
            A ParameterDoc entity.
        """
        attrs = sym.attributes
        return ParameterDoc(
            **self._base_kwargs(sym, EntityKind.PARAMETER),
            type_str=str(attrs.get("type_str", "")),
            default_value=attrs.get("default_value"),
            is_local=bool(attrs.get("is_local", False)),
            is_type_param=bool(attrs.get("is_type_param", False)),
        )

    def _build_instance(self, sym: SymbolInfo, doc: DocComment | None) -> InstanceDoc:
        """Build an InstanceDoc from a symbol.

        Args:
            sym: The instance symbol info.
            doc: The documentation comment.

        Returns:
            An InstanceDoc entity.
        """
        attrs = sym.attributes
        return InstanceDoc(
            **self._base_kwargs(sym, EntityKind.INSTANCE),
            module_name=str(attrs.get("module_name", "")),
        )

    def _build_typedef(self, sym: SymbolInfo, doc: DocComment | None) -> TypedefDoc:
        """Build a TypedefDoc from a symbol.

        Args:
            sym: The typedef symbol info.
            doc: The documentation comment.

        Returns:
            A TypedefDoc entity.
        """
        attrs = sym.attributes
        return TypedefDoc(
            **self._base_kwargs(sym, EntityKind.TYPEDEF),
            underlying_type=str(attrs.get("underlying_type", "")),
            is_forward=bool(attrs.get("is_forward", False)),
        )

    def _build_enum(self, sym: SymbolInfo, doc: DocComment | None) -> EnumDoc:
        """Build an EnumDoc from a symbol.

        Args:
            sym: The enum symbol info.
            doc: The documentation comment.

        Returns:
            An EnumDoc entity.
        """
        attrs = sym.attributes
        return EnumDoc(
            **self._base_kwargs(sym, EntityKind.ENUM),
            base_type=str(attrs.get("base_type", "")),
        )

    def _build_struct(self, sym: SymbolInfo, doc: DocComment | None) -> StructDoc:
        """Build a StructDoc from a symbol.

        Args:
            sym: The struct symbol info.
            doc: The documentation comment.

        Returns:
            A StructDoc entity.
        """
        attrs = sym.attributes
        return StructDoc(
            **self._base_kwargs(sym, EntityKind.STRUCT),
            is_packed=bool(attrs.get("is_packed", False)),
        )

    def _build_union(self, sym: SymbolInfo, doc: DocComment | None) -> UnionDoc:
        """Build a UnionDoc from a symbol.

        Args:
            sym: The union symbol info.
            doc: The documentation comment.

        Returns:
            A UnionDoc entity.
        """
        attrs = sym.attributes
        return UnionDoc(
            **self._base_kwargs(sym, EntityKind.UNION),
            is_packed=bool(attrs.get("is_packed", False)),
            is_tagged=bool(attrs.get("is_tagged", False)),
        )

    def _build_covergroup(self, sym: SymbolInfo, doc: DocComment | None) -> CovergroupDoc:
        """Build a CovergroupDoc from a symbol.

        Args:
            sym: The covergroup symbol info.
            doc: The documentation comment.

        Returns:
            A CovergroupDoc entity.
        """
        attrs = sym.attributes
        return CovergroupDoc(
            **self._base_kwargs(sym, EntityKind.COVERGROUP),
            sample_event=attrs.get("sample_event"),
        )

    def _build_constraint(self, sym: SymbolInfo, doc: DocComment | None) -> ConstraintDoc:
        """Build a ConstraintDoc from a symbol.

        Args:
            sym: The constraint symbol info.
            doc: The documentation comment.

        Returns:
            A ConstraintDoc entity.
        """
        attrs = sym.attributes
        return ConstraintDoc(
            **self._base_kwargs(sym, EntityKind.CONSTRAINT),
            expression_text=str(attrs.get("expression_text", "")),
            is_static=bool(attrs.get("is_static", False)),
        )

    def _build_sv_property(self, sym: SymbolInfo, doc: DocComment | None) -> SVPropertyDoc:
        """Build an SVPropertyDoc from a symbol.

        Args:
            sym: The property symbol info.
            doc: The documentation comment.

        Returns:
            An SVPropertyDoc entity.
        """
        attrs = sym.attributes
        return SVPropertyDoc(
            **self._base_kwargs(sym, EntityKind.SV_PROPERTY),
            expression_text=str(attrs.get("expression_text", "")),
            is_local=bool(attrs.get("is_local", False)),
        )

    def _build_sequence(self, sym: SymbolInfo, doc: DocComment | None) -> SequenceDoc:
        """Build a SequenceDoc from a symbol.

        Args:
            sym: The sequence symbol info.
            doc: The documentation comment.

        Returns:
            A SequenceDoc entity.
        """
        attrs = sym.attributes
        return SequenceDoc(
            **self._base_kwargs(sym, EntityKind.SEQUENCE),
            expression_text=str(attrs.get("expression_text", "")),
        )

    def _build_assertion(self, sym: SymbolInfo, doc: DocComment | None) -> AssertionDoc:
        """Build an AssertionDoc from a symbol.

        Args:
            sym: The assertion symbol info.
            doc: The documentation comment.

        Returns:
            An AssertionDoc entity.
        """
        attrs = sym.attributes
        return AssertionDoc(
            **self._base_kwargs(sym, EntityKind.ASSERTION),
            assertion_type=str(attrs.get("assertion_type", "")),
            property_text=str(attrs.get("property_text", "")),
        )

    def _build_always_block(self, sym: SymbolInfo, doc: DocComment | None) -> AlwaysBlockDoc:
        """Build an AlwaysBlockDoc from a symbol.

        Args:
            sym: The always block symbol info.
            doc: The documentation comment.

        Returns:
            An AlwaysBlockDoc entity.
        """
        attrs = sym.attributes
        return AlwaysBlockDoc(
            **self._base_kwargs(sym, EntityKind.ALWAYS_BLOCK),
            always_type=str(attrs.get("always_type", sym.kind)),
            sensitivity=attrs.get("sensitivity"),
        )

    def _build_checker(self, sym: SymbolInfo, doc: DocComment | None) -> CheckerDoc:
        """Build a CheckerDoc from a symbol.

        Args:
            sym: The checker symbol info.
            doc: The documentation comment.

        Returns:
            A CheckerDoc entity.
        """
        return CheckerDoc(**self._base_kwargs(sym, EntityKind.CHECKER))

    def _build_config(self, sym: SymbolInfo, doc: DocComment | None) -> ConfigDoc:
        """Build a ConfigDoc from a symbol.

        Args:
            sym: The config symbol info.
            doc: The documentation comment.

        Returns:
            A ConfigDoc entity.
        """
        attrs = sym.attributes
        return ConfigDoc(
            **self._base_kwargs(sym, EntityKind.CONFIG),
            design_name=str(attrs.get("design_name", "")),
        )

    def _build_bind(self, sym: SymbolInfo, doc: DocComment | None) -> BindDoc:
        """Build a BindDoc from a symbol.

        Args:
            sym: The bind symbol info.
            doc: The documentation comment.

        Returns:
            A BindDoc entity.
        """
        attrs = sym.attributes
        return BindDoc(
            **self._base_kwargs(sym, EntityKind.BIND),
            target_name=str(attrs.get("target_name", "")),
            bound_module=str(attrs.get("bound_module", "")),
            instance_name=str(attrs.get("instance_name", "")),
        )

    def _build_variable(self, sym: SymbolInfo, doc: DocComment | None) -> ClassPropertyDoc:
        """Build a ClassPropertyDoc for a variable or net symbol.

        Used for class properties, module variables/nets, and package constants.

        Args:
            sym: The variable/net symbol info.
            doc: The documentation comment.

        Returns:
            A ClassPropertyDoc entity.
        """
        attrs = sym.attributes
        is_net = attrs.get("net_type") is not None
        kind = EntityKind.NET if is_net else EntityKind.VARIABLE
        vis_str = str(attrs.get("visibility", "public"))
        try:
            visibility = Visibility(vis_str)
        except ValueError:
            visibility = Visibility.PUBLIC
        return ClassPropertyDoc(
            **self._base_kwargs(sym, kind),
            type_str=str(attrs.get("type_str", "")),
            is_rand=bool(attrs.get("is_rand", False)),
            is_randc=bool(attrs.get("is_randc", False)),
            is_static=bool(attrs.get("is_static", False)),
            is_const=bool(attrs.get("is_const", False)),
            visibility=visibility,
            default_value=attrs.get("default_value"),
        )

    def _build_generic(
        self, sym: SymbolInfo, doc: DocComment | None, kind: EntityKind
    ) -> DocumentedEntity:
        """Build a generic DocumentedEntity for unrecognized kinds.

        Args:
            sym: The symbol info.
            doc: The documentation comment.
            kind: The resolved entity kind.

        Returns:
            A base DocumentedEntity.
        """
        return DocumentedEntity(**self._base_kwargs(sym, kind))

    # -- DocComment application -------------------------------------------

    def _apply_doc_comment(self, entity: DocumentedEntity, doc: DocComment) -> None:
        """Apply DocComment fields to the entity's base fields.

        Args:
            entity: The entity to enrich.
            doc: The documentation comment to apply.
        """
        entity.brief = doc.brief

        # For ports with ``@port name desc`` inline comments: brief is empty but
        # doc.ports holds the description — pull it out here.
        if not entity.brief and doc.ports:
            for port_tag in doc.ports:
                if not port_tag.name or port_tag.name == entity.name:
                    entity.brief = port_tag.description
                    break
        entity.description = doc.description
        entity.see_also = list(doc.see_also)
        entity.notes = list(doc.notes)
        entity.warnings_doc = list(doc.warnings)
        entity.examples = list(doc.examples)
        entity.todos = list(doc.todos)
        entity.custom_tags = dict(doc.custom_tags)
        entity.wavedrom_blocks = [b.json_data for b in doc.wavedrom_blocks]
        entity.mermaid_blocks = [b.source for b in doc.mermaid_blocks]

        if doc.deprecated is not None:
            entity.deprecated = True
            entity.deprecated_message = doc.deprecated.message

        entity.since = doc.since
        entity.author = doc.author
        entity.version = doc.version
        entity.group = doc.group

    # -- Param matching ---------------------------------------------------

    def _match_params(
        self, doc_params: list[ParamDoc], actual_args: list[ArgumentDoc]
    ) -> list[str]:
        """Match documented @param names to actual arguments.

        Updates the brief field of matching ArgumentDoc entities with
        the description from the corresponding ParamDoc. Generates
        warnings for mismatches.

        Args:
            doc_params: Documented parameter entries from the comment.
            actual_args: Actual function/task arguments.

        Returns:
            List of warning messages for mismatches.
        """
        warnings: list[str] = []
        arg_map = {a.name: a for a in actual_args}

        for param in doc_params:
            if param.name in arg_map:
                arg_map[param.name].brief = param.description
            else:
                msg = (
                    f"@param '{param.name}' does not match any argument. "
                    f"Available: {list(arg_map.keys())}"
                )
                warnings.append(msg)
                self._warnings.append(msg)

        return warnings

    # -- Child processing -------------------------------------------------

    def _process_children(
        self,
        entity: DocumentedEntity,
        sym: SymbolInfo,
        doc_comments: dict[str, DocComment],
    ) -> None:
        """Recursively process children and attach to parent containers.

        Args:
            entity: The parent entity.
            sym: The parent symbol info.
            doc_comments: Map of qualified_name to DocComment.
        """
        for child_sym in sym.children:
            child = self._process_symbol(child_sym, doc_comments, parent=entity)
            if child is None:
                continue
            self._attach_child(entity, child)

    def _attach_child(self, parent: DocumentedEntity, child: DocumentedEntity) -> None:
        """Attach a child entity to its parent container.

        Args:
            parent: The parent entity.
            child: The child entity to attach.
        """
        if isinstance(parent, ModuleDoc):
            self._attach_to_module(parent, child)
        elif isinstance(parent, ClassDoc):
            self._attach_to_class(parent, child)
        elif isinstance(parent, PackageDoc):
            self._attach_to_package(parent, child)

    def _attach_to_module(self, mod: ModuleDoc, child: DocumentedEntity) -> None:
        """Attach a child entity to a module or interface.

        Args:
            mod: The module entity.
            child: The child entity.
        """
        if isinstance(child, PortDoc):
            mod.ports.append(child)
        elif isinstance(child, ParameterDoc):
            if child.is_local:
                mod.localparams.append(child)
            else:
                mod.parameters.append(child)
        elif isinstance(child, InstanceDoc):
            mod.instances.append(child)
        elif isinstance(child, FunctionDoc):
            mod.functions.append(child)
        elif isinstance(child, TaskDoc):
            mod.tasks.append(child)
        elif isinstance(child, AlwaysBlockDoc):
            mod.always_blocks.append(child)
        elif isinstance(child, GenerateBlockDoc):
            mod.generate_blocks.append(child)
        elif isinstance(child, ClockingBlockDoc):
            mod.clocking_blocks.append(child)
        elif isinstance(child, AssertionDoc):
            mod.assertions.append(child)
        elif isinstance(child, TypedefDoc):
            mod.typedefs.append(child)
        elif isinstance(child, EnumDoc):
            mod.enums.append(child)
        elif isinstance(child, (SignalDoc, ClassPropertyDoc)):
            if child.kind == EntityKind.NET:
                mod.nets.append(child)
            else:
                mod.variables.append(child)

        # Interface-specific
        if isinstance(mod, InterfaceDoc) and isinstance(child, ModportDoc):
            mod.modports.append(child)

    def _attach_to_class(self, cls: ClassDoc, child: DocumentedEntity) -> None:
        """Attach a child entity to a class.

        Args:
            cls: The class entity.
            child: The child entity.
        """
        if isinstance(child, FunctionDoc):
            cls.methods.append(child)
        elif isinstance(child, ClassPropertyDoc):
            cls.properties.append(child)
        elif isinstance(child, ConstraintDoc):
            cls.constraints.append(child)
        elif isinstance(child, CovergroupDoc):
            cls.covergroups.append(child)
        elif isinstance(child, ParameterDoc):
            cls.type_params.append(child)

    def _attach_to_package(self, pkg: PackageDoc, child: DocumentedEntity) -> None:
        """Attach a child entity to a package.

        Args:
            pkg: The package entity.
            child: The child entity.
        """
        if isinstance(child, TypedefDoc):
            pkg.typedefs.append(child)
        elif isinstance(child, EnumDoc):
            pkg.enums.append(child)
        elif isinstance(child, StructDoc):
            pkg.structs.append(child)
        elif isinstance(child, UnionDoc):
            pkg.unions.append(child)
        elif isinstance(child, ClassDoc):
            pkg.classes.append(child)
        elif isinstance(child, FunctionDoc):
            pkg.functions.append(child)
        elif isinstance(child, TaskDoc):
            pkg.tasks.append(child)
        elif isinstance(child, (SignalDoc, ClassPropertyDoc)):
            pkg.constants.append(child)


# ---------------------------------------------------------------------------
# Convenience function
# ---------------------------------------------------------------------------


def build_model(
    parse_results: list[ParseResult],
    doc_comments: dict[str, DocComment] | None = None,
    top_modules: list[str] | None = None,
) -> DocRegistry:
    """Merge parsed AST data with documentation comments into the full model.

    Convenience wrapper around ``ModelBuilder``.

    Args:
        parse_results: Parse results from the parser.
        doc_comments: Map of qualified_name to DocComment.
        top_modules: Optional list of top-level module names.

    Returns:
        A populated ``DocRegistry``.
    """
    builder = ModelBuilder(top_modules=top_modules)
    return builder.build(parse_results, doc_comments)
