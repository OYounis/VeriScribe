"""Diagram generation subsystem (pinout, UML, WaveDrom, Mermaid).

Provides ``DiagramEngine``, the orchestrator that generates all diagram
types for the documentation build: pinout diagrams for modules/interfaces,
UML class diagrams, and rendered WaveDrom/Mermaid blocks from doc comments.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from veriscribe.config import DiagramsConfig
from veriscribe.diagrams.mermaid_render import MermaidRenderer
from veriscribe.diagrams.pinout import PinoutGenerator
from veriscribe.diagrams.uml_graphviz import UMLGraphvizGenerator
from veriscribe.diagrams.uml_mermaid import UMLMermaidGenerator
from veriscribe.diagrams.wavedrom_render import WavedromRenderer
from veriscribe.model.registry import DocRegistry

_log = logging.getLogger("veriscribe.diagrams")


@dataclass
class DiagramResult:
    """Summary of generated diagrams from a build run.

    Attributes:
        pinout_count: Number of pinout diagrams generated.
        uml_count: Number of UML diagrams generated.
        wavedrom_count: Number of WaveDrom diagrams rendered.
        mermaid_count: Number of Mermaid diagrams rendered.
        errors: List of error messages from failed diagram generations.
        files: List of paths to generated diagram files.
    """

    pinout_count: int = 0
    uml_count: int = 0
    wavedrom_count: int = 0
    mermaid_count: int = 0
    errors: list[str] = field(default_factory=list)
    files: list[Path] = field(default_factory=list)

    @property
    def total(self) -> int:
        """Total number of diagrams generated."""
        return self.pinout_count + self.uml_count + self.wavedrom_count + self.mermaid_count


class DiagramEngine:
    """Orchestrates all diagram generation for the documentation build.

    Called by the engine after the model is built. Generates:
    1. Pinout diagrams for every module and interface
    2. UML diagrams for class hierarchies
    3. WaveDrom renders for all embedded timing diagrams
    4. Mermaid renders for all embedded diagrams

    Args:
        config: Top-level diagrams configuration.
    """

    def __init__(self, config: DiagramsConfig) -> None:
        self.config = config
        self.pinout: PinoutGenerator | None = (
            PinoutGenerator(config.pinout) if config.pinout.enabled else None
        )
        self.uml: UMLMermaidGenerator | UMLGraphvizGenerator | None = self._create_uml_generator()
        self.wavedrom: WavedromRenderer | None = (
            WavedromRenderer(config.wavedrom) if config.wavedrom.enabled else None
        )
        self.mermaid: MermaidRenderer | None = (
            MermaidRenderer(config.mermaid) if config.mermaid.enabled else None
        )

    def _create_uml_generator(
        self,
    ) -> UMLMermaidGenerator | UMLGraphvizGenerator | None:
        """Create the appropriate UML generator based on configuration.

        Returns:
            UML generator instance, or None if UML diagrams are disabled.
        """
        if not self.config.uml.enabled:
            return None
        if self.config.uml.engine == "mermaid":
            return UMLMermaidGenerator(self.config.uml)
        return UMLGraphvizGenerator(self.config.uml)

    def generate_all(self, registry: DocRegistry, output_dir: Path) -> DiagramResult:
        """Generate all diagrams for the entire documentation set.

        1. For each module: generate pinout, attach SVG to ModuleDoc
        2. For class groups: generate UML, attach SVG to ClassDoc
        3. For each entity with wavedrom_blocks: render each block
        4. For each entity with mermaid_blocks: render each block
        5. Return summary of generated diagrams

        Args:
            registry: The documentation registry with all entities.
            output_dir: Base output directory for diagram files.

        Returns:
            Summary of generated diagrams.
        """
        from veriscribe.model.classobj import ClassDoc
        from veriscribe.model.interface import InterfaceDoc
        from veriscribe.model.module import ModuleDoc

        result = DiagramResult()
        diagrams_dir = output_dir / "diagrams"
        diagrams_dir.mkdir(parents=True, exist_ok=True)

        # --- Pinout diagrams ---
        if self.pinout is not None:
            for entity in registry.modules:
                if isinstance(entity, ModuleDoc):
                    self._generate_pinout(entity, diagrams_dir, result)

            for entity in registry.interfaces:
                if isinstance(entity, InterfaceDoc):
                    self._generate_pinout(entity, diagrams_dir, result)

        # --- UML class diagrams ---
        if self.uml is not None:
            class_entities = [e for e in registry.classes if isinstance(e, ClassDoc)]
            if class_entities:
                self._generate_uml(class_entities, diagrams_dir, result)

        # --- WaveDrom blocks ---
        if self.wavedrom is not None:
            for entity in registry.all_entities.values():
                if entity.wavedrom_blocks:
                    self._render_wavedrom_blocks(
                        entity.wavedrom_blocks,
                        entity.qualified_name,
                        diagrams_dir,
                        result,
                    )

        # --- Mermaid blocks ---
        if self.mermaid is not None:
            for entity in registry.all_entities.values():
                if entity.mermaid_blocks:
                    self._render_mermaid_blocks(
                        entity.mermaid_blocks,
                        entity.qualified_name,
                        diagrams_dir,
                        result,
                    )

        _log.info(
            "Diagram generation complete: %d total (%d pinout, %d UML, "
            "%d WaveDrom, %d Mermaid, %d errors)",
            result.total,
            result.pinout_count,
            result.uml_count,
            result.wavedrom_count,
            result.mermaid_count,
            len(result.errors),
        )
        return result

    def _generate_pinout(
        self,
        module: Any,
        diagrams_dir: Path,
        result: DiagramResult,
    ) -> None:
        """Generate a pinout diagram for a module.

        Args:
            module: The ModuleDoc or InterfaceDoc entity.
            diagrams_dir: Output directory for diagram files.
            result: Result accumulator.
        """
        assert self.pinout is not None
        try:
            svg = self.pinout.render_to_string(module)
            if svg:
                module.pinout_svg = svg
            # Also write file
            out_path = diagrams_dir / f"pinout_{module.name}.svg"
            self.pinout.render_to_file(module, out_path, fmt="svg")
            result.pinout_count += 1
            result.files.append(out_path)
        except Exception as exc:
            msg = f"Pinout generation failed for {module.name}: {exc}"
            _log.warning(msg)
            result.errors.append(msg)

    def _generate_uml(
        self,
        classes: list[Any],
        diagrams_dir: Path,
        result: DiagramResult,
    ) -> None:
        """Generate UML diagrams for class hierarchies.

        Args:
            classes: List of ClassDoc entities.
            diagrams_dir: Output directory for diagram files.
            result: Result accumulator.
        """
        assert self.uml is not None
        try:
            if isinstance(self.uml, UMLMermaidGenerator):
                source = self.uml.generate_hierarchy(classes)
                svg = self.mermaid.render_to_string(source) if self.mermaid is not None else source

                for cls in classes:
                    cls.uml_svg = svg

                out_path = diagrams_dir / "uml_classes.mmd"
                out_path.write_text(source, encoding="utf-8")
                result.files.append(out_path)
            elif isinstance(self.uml, UMLGraphvizGenerator):
                svg = self.uml.render_to_string(classes)
                for cls in classes:
                    cls.uml_svg = svg if svg else None

                out_path = diagrams_dir / "uml_classes.svg"
                self.uml.render_to_file(classes, out_path, fmt="svg")
                result.files.append(out_path)

            result.uml_count += 1
        except Exception as exc:
            msg = f"UML generation failed: {exc}"
            _log.warning(msg)
            result.errors.append(msg)

    def _render_wavedrom_blocks(
        self,
        blocks: list[dict[str, Any]],
        entity_name: str,
        diagrams_dir: Path,
        result: DiagramResult,
    ) -> None:
        """Render WaveDrom blocks for an entity.

        Args:
            blocks: List of WaveDrom JSON dictionaries.
            entity_name: Qualified name of the owning entity.
            diagrams_dir: Output directory for diagram files.
            result: Result accumulator.
        """
        assert self.wavedrom is not None
        safe_name = entity_name.replace("::", "_").replace(".", "_")
        for idx, block in enumerate(blocks):
            try:
                out_path = diagrams_dir / f"wavedrom_{safe_name}_{idx}.svg"
                self.wavedrom.render_to_file(block, out_path)
                result.wavedrom_count += 1
                result.files.append(out_path)
            except Exception as exc:
                msg = f"WaveDrom render failed for {entity_name} block {idx}: {exc}"
                _log.warning(msg)
                result.errors.append(msg)

    def _render_mermaid_blocks(
        self,
        blocks: list[str],
        entity_name: str,
        diagrams_dir: Path,
        result: DiagramResult,
    ) -> None:
        """Render Mermaid blocks for an entity.

        Args:
            blocks: List of Mermaid source strings.
            entity_name: Qualified name of the owning entity.
            diagrams_dir: Output directory for diagram files.
            result: Result accumulator.
        """
        assert self.mermaid is not None
        safe_name = entity_name.replace("::", "_").replace(".", "_")
        for idx, block in enumerate(blocks):
            try:
                out_path = diagrams_dir / f"mermaid_{safe_name}_{idx}.svg"
                self.mermaid.render_to_file(block, out_path)
                result.mermaid_count += 1
                result.files.append(out_path)
            except Exception as exc:
                msg = f"Mermaid render failed for {entity_name} block {idx}: {exc}"
                _log.warning(msg)
                result.errors.append(msg)
