"""Global documentation registry for VeriScribe.

Provides ``DocRegistry``, the central data store of all documented entities.
All downstream systems (diagram generators, renderers) query the registry
to find, filter, and cross-reference entities.
"""

from __future__ import annotations

import contextlib
import logging
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

from veriscribe.model.base import DocumentedEntity, EntityKind
from veriscribe.model.hierarchy import HierarchyBuilder, HierarchyTree

_log = logging.getLogger("veriscribe.model.registry")


@dataclass
class DocStats:
    """Documentation coverage statistics.

    Attributes:
        total_entities: Total number of registered entities.
        documented_entities: Number of entities with documentation.
        coverage_percent: Percentage of entities that are documented.
        by_kind: Per-kind counts as ``{kind_value: (total, documented)}``.
        undocumented: Qualified names of undocumented public entities.
    """

    total_entities: int
    documented_entities: int
    coverage_percent: float
    by_kind: dict[str, tuple[int, int]]
    undocumented: list[str]


class DocRegistry:
    """Global registry of all documented entities.

    Central data store that all downstream systems query. Supports lookup
    by qualified name, kind, file, group, and free-text substring search.
    """

    def __init__(self) -> None:
        """Initialise an empty registry."""
        self._entities: dict[str, DocumentedEntity] = {}
        self._by_kind: dict[EntityKind, list[DocumentedEntity]] = defaultdict(list)
        self._by_file: dict[Path, list[DocumentedEntity]] = defaultdict(list)
        self._by_group: dict[str, list[DocumentedEntity]] = defaultdict(list)
        self._module_hierarchy: HierarchyTree | None = None
        self._class_hierarchy: HierarchyTree | None = None

    def register(self, entity: DocumentedEntity) -> None:
        """Register an entity in the registry.

        Logs a warning if a duplicate qualified name is encountered.

        Args:
            entity: The entity to register.
        """
        qname = entity.qualified_name
        if qname in self._entities:
            _log.warning(
                "Duplicate qualified name %r, overwriting previous entry.",
                qname,
            )
            # Remove the old entry from the kind/file indexes before overwriting.
            old = self._entities[qname]
            with contextlib.suppress(ValueError):
                self._by_kind[old.kind].remove(old)
            with contextlib.suppress(ValueError):
                self._by_file[old.file_path].remove(old)
        self._entities[qname] = entity
        self._by_kind[entity.kind].append(entity)
        self._by_file[entity.file_path].append(entity)
        if entity.group:
            self._by_group[entity.group].append(entity)

    def get(self, qualified_name: str) -> DocumentedEntity | None:
        """Look up an entity by its fully qualified name.

        Args:
            qualified_name: The qualified name to search for.

        Returns:
            The entity, or None if not found.
        """
        return self._entities.get(qualified_name)

    def get_all(self, kind: EntityKind) -> list[DocumentedEntity]:
        """Get all entities of a given kind, sorted by name.

        Args:
            kind: The entity kind to filter by.

        Returns:
            Sorted list of matching entities.
        """
        return sorted(self._by_kind.get(kind, []), key=lambda e: e.name)

    def get_by_file(self, path: Path) -> list[DocumentedEntity]:
        """Get all entities defined in a given file.

        Args:
            path: The source file path.

        Returns:
            List of entities in the file.
        """
        return self._by_file.get(path, [])

    def get_by_group(self, group: str) -> list[DocumentedEntity]:
        """Get all entities in a named documentation group.

        Args:
            group: The group name.

        Returns:
            List of entities in the group.
        """
        return self._by_group.get(group, [])

    def search(self, query: str) -> list[DocumentedEntity]:
        """Simple substring search across entity names and briefs.

        Case-insensitive search that matches against both the entity
        name and its brief description.

        Args:
            query: The search query string.

        Returns:
            List of matching entities.
        """
        query_lower = query.lower()
        results: list[DocumentedEntity] = []
        for entity in self._entities.values():
            if query_lower in entity.name.lower() or query_lower in entity.brief.lower():
                results.append(entity)
        return sorted(results, key=lambda e: e.name)

    def resolve_references(self) -> None:
        """Resolve all cross-references in the registry.

        Resolves:
        - ``@see`` tags to ``_resolved_see_also`` pointers
        - ``ClassDoc.base_class`` to ``base_class_ref`` pointer
        - ``ClassDoc.derived_classes`` population
        """
        from veriscribe.model.classobj import ClassDoc

        cls_by_name: dict[str, ClassDoc] = {}

        for entity in self._entities.values():
            # Resolve @see tags
            for see_ref in entity.see_also:
                target = self._entities.get(see_ref)
                if target is not None:
                    entity._resolved_see_also.append(target)

            # Build class name map
            if isinstance(entity, ClassDoc):
                cls_by_name[entity.name] = entity

        # Resolve class inheritance
        for cls in cls_by_name.values():
            if cls.base_class and cls.base_class in cls_by_name:
                base = cls_by_name[cls.base_class]
                cls.base_class_ref = base
                if cls not in base.derived_classes:
                    base.derived_classes.append(cls)

    def build_hierarchies(self, top_modules: list[str] | None = None) -> None:
        """Build module and class hierarchy trees.

        Args:
            top_modules: Optional list of top-level module names.
                If not provided, roots are auto-detected.
        """
        from veriscribe.model.classobj import ClassDoc
        from veriscribe.model.module import ModuleDoc

        builder = HierarchyBuilder()

        all_modules: list[DocumentedEntity] = [
            e for e in self._entities.values() if isinstance(e, ModuleDoc)
        ]
        if all_modules:
            self._module_hierarchy = builder.build_module_hierarchy(all_modules, top_modules)

        all_classes: list[DocumentedEntity] = [
            e for e in self._entities.values() if isinstance(e, ClassDoc)
        ]
        if all_classes:
            self._class_hierarchy = builder.build_class_hierarchy(all_classes)

    @property
    def modules(self) -> list[DocumentedEntity]:
        """All registered module entities."""
        return self.get_all(EntityKind.MODULE)

    @property
    def interfaces(self) -> list[DocumentedEntity]:
        """All registered interface entities."""
        return self.get_all(EntityKind.INTERFACE)

    @property
    def classes(self) -> list[DocumentedEntity]:
        """All registered class entities."""
        return self.get_all(EntityKind.CLASS)

    @property
    def packages(self) -> list[DocumentedEntity]:
        """All registered package entities."""
        return self.get_all(EntityKind.PACKAGE)

    @property
    def programs(self) -> list[DocumentedEntity]:
        """All registered program entities."""
        return self.get_all(EntityKind.PROGRAM)

    @property
    def functions(self) -> list[DocumentedEntity]:
        """All registered function entities."""
        return self.get_all(EntityKind.FUNCTION)

    @property
    def module_hierarchy(self) -> HierarchyTree | None:
        """The module instantiation hierarchy tree, if built."""
        return self._module_hierarchy

    @property
    def class_hierarchy(self) -> HierarchyTree | None:
        """The class inheritance hierarchy tree, if built."""
        return self._class_hierarchy

    @property
    def all_entities(self) -> dict[str, DocumentedEntity]:
        """All registered entities by qualified name."""
        return dict(self._entities)

    def statistics(self) -> DocStats:
        """Compute documentation coverage statistics.

        Returns:
            A ``DocStats`` with totals, per-kind breakdown, and undocumented list.
        """
        total = len(self._entities)
        documented = sum(1 for e in self._entities.values() if e.is_documented)
        coverage = (documented / total * 100.0) if total > 0 else 0.0

        by_kind: dict[str, tuple[int, int]] = {}
        for kind, entities in self._by_kind.items():
            kind_total = len(entities)
            kind_documented = sum(1 for e in entities if e.is_documented)
            by_kind[kind.value] = (kind_total, kind_documented)

        undocumented = [e.qualified_name for e in self._entities.values() if not e.is_documented]

        return DocStats(
            total_entities=total,
            documented_entities=documented,
            coverage_percent=round(coverage, 1),
            by_kind=by_kind,
            undocumented=sorted(undocumented),
        )
