"""Lunr.js search index builder for the HTML renderer.

Builds a pre-computed search index in JSON format that the client-side
``search.js`` script loads. Each documented entity becomes a searchable
document with name, kind, brief, and (truncated) description fields.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from veriscribe.model.registry import DocRegistry

_log = logging.getLogger("veriscribe.renderers.html.search_index")

_DESCRIPTION_MAX_CHARS = 200


class SearchIndexBuilder:
    """Builds a Lunr.js-compatible search index from a ``DocRegistry``.

    The index contains document records and configuration for field boosts
    (name: 10, brief: 5, description: 1) so that client-side search ranks
    name matches highest.
    """

    def build(self, registry: DocRegistry) -> dict[str, Any]:
        """Create the Lunr.js-compatible search index data.

        Each document in the index has the shape::

            {
                "id": qualified_name,
                "name": name,
                "kind": kind,
                "brief": brief text,
                "description": first 200 chars of description,
                "url": relative HTML page URL
            }

        Args:
            registry: The populated documentation registry.

        Returns:
            A dictionary with ``"documents"`` list and ``"fields"`` config.
        """
        documents: list[dict[str, str]] = []
        for qname, entity in registry.all_entities.items():
            url = f"{entity.kind.value}_{entity.name}.html"
            description = entity.description[:_DESCRIPTION_MAX_CHARS]
            documents.append(
                {
                    "id": qname,
                    "name": entity.name,
                    "kind": entity.kind.value,
                    "brief": entity.brief,
                    "description": description,
                    "url": url,
                }
            )

        return {
            "fields": [
                {"name": "name", "boost": 10},
                {"name": "brief", "boost": 5},
                {"name": "description", "boost": 1},
            ],
            "documents": documents,
        }

    def write(self, index: dict[str, Any], output_dir: Path) -> Path:
        """Write the index to ``search_index.json``.

        Args:
            index: The index data from :meth:`build`.
            output_dir: Directory to write the JSON file into.

        Returns:
            Path of the written file.
        """
        output_path = output_dir / "search_index.json"
        output_path.write_text(json.dumps(index, indent=2), encoding="utf-8")
        doc_count = len(index["documents"])
        _log.debug("Search index written to %s (%d documents)", output_path, doc_count)
        return output_path
