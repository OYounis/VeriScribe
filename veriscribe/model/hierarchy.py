"""Hierarchy tree builder for module instantiation and class inheritance.

Provides ``HierarchyBuilder`` which constructs ``HierarchyTree`` structures
from the document model, used by diagram generators and renderers to display
design hierarchies.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field

from veriscribe.model.base import DocumentedEntity

_log = logging.getLogger("veriscribe.model.hierarchy")


@dataclass
class HierarchyNode:
    """A single node in a hierarchy tree.

    Attributes:
        entity: The documented entity this node represents.
        children: Child nodes in the hierarchy.
        parent: Parent node (None for root nodes).
        depth: Depth level in the tree (0 for roots).
    """

    entity: DocumentedEntity
    children: list[HierarchyNode] = field(default_factory=list)
    parent: HierarchyNode | None = field(default=None, repr=False)
    depth: int = 0


@dataclass
class HierarchyTree:
    """A complete hierarchy tree with roots and a lookup index.

    Attributes:
        roots: Top-level root nodes of the tree.
        all_nodes: Mapping of qualified_name to node for fast lookup.
    """

    roots: list[HierarchyNode]
    all_nodes: dict[str, HierarchyNode]


class HierarchyBuilder:
    """Builds module instantiation and class inheritance hierarchy trees.

    This builder operates on lists of ``ModuleDoc`` and ``ClassDoc`` entities,
    producing ``HierarchyTree`` objects that represent the design hierarchy.
    """

    def build_module_hierarchy(
        self,
        modules: list[DocumentedEntity],
        top_modules: list[str] | None = None,
    ) -> HierarchyTree:
        """Build a module instantiation hierarchy tree.

        If ``top_modules`` is specified, those modules are used as roots.
        Otherwise, modules that are never instantiated by any other module
        are auto-detected as top-level.

        Args:
            modules: All module entities (``ModuleDoc`` instances).
            top_modules: Optional list of top module names.

        Returns:
            A ``HierarchyTree`` with the instantiation hierarchy.
        """
        from veriscribe.model.module import ModuleDoc

        mod_map: dict[str, DocumentedEntity] = {}
        for m in modules:
            if isinstance(m, ModuleDoc):
                mod_map[m.name] = m

        # Find which modules are instantiated somewhere
        instantiated: set[str] = set()
        for mod in mod_map.values():
            if isinstance(mod, ModuleDoc):
                for inst in mod.instances:
                    instantiated.add(inst.module_name)

        # Determine roots
        if top_modules:
            root_names = [n for n in top_modules if n in mod_map]
        else:
            root_names = [n for n in mod_map if n not in instantiated]

        if not root_names:
            root_names = list(mod_map.keys())[:1]

        all_nodes: dict[str, HierarchyNode] = {}
        roots: list[HierarchyNode] = []

        for name in root_names:
            if name in mod_map:
                node = self._build_module_subtree(
                    mod_map[name], mod_map, all_nodes, depth=0, visited=set()
                )
                roots.append(node)

        return HierarchyTree(roots=roots, all_nodes=all_nodes)

    def _build_module_subtree(
        self,
        mod: DocumentedEntity,
        mod_map: dict[str, DocumentedEntity],
        all_nodes: dict[str, HierarchyNode],
        depth: int,
        visited: set[str],
    ) -> HierarchyNode:
        """Recursively build a subtree for a module and its instances.

        Args:
            mod: The module entity.
            mod_map: Map of module name to ModuleDoc.
            all_nodes: Accumulator for all nodes.
            depth: Current depth in the tree.
            visited: Set of visited module names for cycle detection.

        Returns:
            The constructed HierarchyNode.
        """
        from veriscribe.model.module import ModuleDoc

        node = HierarchyNode(entity=mod, depth=depth)
        all_nodes[mod.qualified_name] = node

        if mod.name in visited:
            _log.warning(
                "Recursive instantiation detected for %s, stopping.",
                mod.name,
            )
            return node

        visited = visited | {mod.name}

        if isinstance(mod, ModuleDoc):
            for inst in mod.instances:
                child_mod = mod_map.get(inst.module_name)
                if child_mod is not None:
                    child_node = self._build_module_subtree(
                        child_mod, mod_map, all_nodes, depth + 1, visited
                    )
                    child_node.parent = node
                    node.children.append(child_node)

        return node

    def build_class_hierarchy(self, classes: list[DocumentedEntity]) -> HierarchyTree:
        """Build a class inheritance hierarchy tree.

        Finds root classes (those without a base class) and builds
        the inheritance tree. Also resolves ``base_class_ref`` and
        populates ``derived_classes``.

        Args:
            classes: All class entities (``ClassDoc`` instances).

        Returns:
            A ``HierarchyTree`` with the inheritance hierarchy.
        """
        from veriscribe.model.classobj import ClassDoc

        cls_map: dict[str, ClassDoc] = {}
        for c in classes:
            if isinstance(c, ClassDoc):
                cls_map[c.name] = c

        # Resolve base_class_ref and derived_classes
        for cls in cls_map.values():
            if cls.base_class and cls.base_class in cls_map:
                base = cls_map[cls.base_class]
                cls.base_class_ref = base
                if cls not in base.derived_classes:
                    base.derived_classes.append(cls)

        # Roots: classes with no base_class or whose base_class is not in our set
        root_classes = [
            c for c in cls_map.values() if not c.base_class or c.base_class not in cls_map
        ]

        all_nodes: dict[str, HierarchyNode] = {}
        roots: list[HierarchyNode] = []

        for cls in root_classes:
            node = self._build_class_subtree(cls, all_nodes, depth=0)
            roots.append(node)

        return HierarchyTree(roots=roots, all_nodes=all_nodes)

    def _build_class_subtree(
        self,
        cls: DocumentedEntity,
        all_nodes: dict[str, HierarchyNode],
        depth: int,
    ) -> HierarchyNode:
        """Recursively build a subtree for a class and its derived classes.

        Args:
            cls: The class entity.
            all_nodes: Accumulator for all nodes.
            depth: Current depth in the tree.

        Returns:
            The constructed HierarchyNode.
        """
        from veriscribe.model.classobj import ClassDoc

        node = HierarchyNode(entity=cls, depth=depth)
        all_nodes[cls.qualified_name] = node

        if isinstance(cls, ClassDoc):
            for derived in cls.derived_classes:
                child_node = self._build_class_subtree(derived, all_nodes, depth + 1)
                child_node.parent = node
                node.children.append(child_node)

        return node

    def find_instantiation_parents(
        self,
        module_name: str,
        all_modules: list[DocumentedEntity],
    ) -> list[DocumentedEntity]:
        """Find all modules that instantiate the given module.

        Args:
            module_name: Name of the module to search for.
            all_modules: All module entities to search through.

        Returns:
            List of modules containing an instance of the named module.
        """
        from veriscribe.model.module import ModuleDoc

        parents: list[DocumentedEntity] = []
        for mod in all_modules:
            if isinstance(mod, ModuleDoc):
                for inst in mod.instances:
                    if inst.module_name == module_name:
                        parents.append(mod)
                        break
        return parents
