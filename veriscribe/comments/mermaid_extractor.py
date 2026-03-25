"""Mermaid diagram extraction from documentation comments.

Extracts Mermaid diagram source code from ``@mermaid`` / ``@endmermaid`` blocks
and auto-detects the diagram type from the first non-empty line.
"""

from __future__ import annotations

import re

from veriscribe.comments.doxygen_parser import MermaidBlock

# Recognized Mermaid diagram type keywords.
_DIAGRAM_TYPES: frozenset[str] = frozenset(
    {
        "flowchart",
        "graph",
        "sequenceDiagram",
        "classDiagram",
        "stateDiagram",
        "stateDiagram-v2",
        "erDiagram",
        "gantt",
        "pie",
        "gitgraph",
        "mindmap",
        "timeline",
        "quadrantChart",
        "sankey-beta",
        "xychart-beta",
    }
)


class MermaidExtractor:
    """Extracts Mermaid diagram definitions from documentation comments.

    Finds all ``@mermaid`` ... ``@endmermaid`` blocks, strips comment markers,
    and detects the diagram type from the first non-empty line of each block.

    Args:
        tag_prefix: The tag prefix character (``"@"`` or ``"\\"``).
    """

    def __init__(self, tag_prefix: str = "@") -> None:
        self.tag_prefix = tag_prefix

    def extract(self, text: str) -> tuple[str, list[MermaidBlock]]:
        """Find all @mermaid ... @endmermaid blocks.

        The Mermaid source is everything between the tags, with comment markers
        stripped. Detects diagram type from the first non-empty line of the block.

        Args:
            text: Normalized comment text.

        Returns:
            Tuple of (text with mermaid blocks removed, list of MermaidBlock).
        """
        prefix = re.escape(self.tag_prefix)
        pattern = re.compile(
            rf"{prefix}mermaid\s*\n(.*?){prefix}endmermaid",
            re.DOTALL,
        )

        blocks: list[MermaidBlock] = []
        for match in pattern.finditer(text):
            source = match.group(1).strip()
            source_line = text[: match.start()].count("\n")
            diagram_type = self.detect_diagram_type(source)
            blocks.append(
                MermaidBlock(
                    source=source,
                    diagram_type=diagram_type,
                    source_line=source_line,
                )
            )

        result = pattern.sub("", text)
        return result, blocks

    def detect_diagram_type(self, source: str) -> str:
        """Detect Mermaid diagram type from first non-empty line.

        Args:
            source: Raw Mermaid diagram source.

        Returns:
            The diagram type string, or ``"unknown"`` if not recognized.
        """
        for line in source.split("\n"):
            stripped = line.strip()
            if not stripped:
                continue
            # The first word on the first non-empty line is the diagram type
            first_word = stripped.split()[0] if stripped.split() else ""
            if first_word in _DIAGRAM_TYPES:
                return first_word
            # Some types may have direction suffix (e.g., "flowchart LR")
            for dtype in _DIAGRAM_TYPES:
                if stripped.startswith(dtype):
                    return dtype
            break

        return "unknown"
