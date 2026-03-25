"""Comment-to-AST association engine.

Maps parsed ``DocComment`` objects to ``SymbolInfo`` nodes using position-based
and trivia-based rules, handling leading/trailing doc comments, ``@file``-level
docs, and ``@group``/``@endgroup`` scoping.
"""

from __future__ import annotations

import re
from collections.abc import Iterator

from veriscribe.comments.doxygen_parser import DocComment, DoxygenParser
from veriscribe.parser._types import SymbolInfo, TriviaInfo


class CommentAssociator:
    """Associates documentation comments with their corresponding SV constructs.

    Uses position-based and trivia-based association:
        1. Leading trivia on a symbol is parsed as doc for that symbol.
        2. Trailing trivia (``//!<``) on a symbol is parsed as doc for that symbol.
        3. ``@file`` comment (first doc comment before any declarations) becomes
           file-level documentation.
        4. ``@group``/``@endgroup`` creates logical groupings.

    Args:
        parser: The DoxygenParser used to parse raw comment text.
    """

    def __init__(self, parser: DoxygenParser) -> None:
        self.parser = parser

    def associate(
        self,
        symbols: list[SymbolInfo],
    ) -> dict[str, DocComment]:
        """Build mapping from qualified_name to DocComment.

        Algorithm:
            1. For each symbol, check trivia_before for doc comments.
            2. If found, parse with DoxygenParser and associate.
            3. Check trivia_after for trailing doc comments (``//!<``, ``/**< */``).
            4. If both leading and trailing exist, merge them.
            5. Track ``@group`` state to assign groups.
            6. Handle ``@file`` as a special case (attaches to file, not a symbol).

        Args:
            symbols: List of SymbolInfo from parser (may be nested tree).

        Returns:
            Dictionary mapping qualified_name to parsed DocComment.
        """
        result: dict[str, DocComment] = {}
        current_group: str | None = None

        for symbol in self._walk_symbols(symbols):
            leading: DocComment | None = None
            trailing: DocComment | None = None

            # Process leading trivia
            if self._has_doc_trivia(symbol.trivia_before):
                leading_text = self._extract_doc_text(symbol.trivia_before)
                if leading_text.strip():
                    leading = self.parser.parse(leading_text)

            # Process trailing trivia
            if self._has_doc_trivia(symbol.trivia_after):
                trailing_text = self._extract_doc_text(symbol.trivia_after)
                if trailing_text.strip():
                    trailing = self.parser.parse(trailing_text)

            # Determine final doc comment
            doc: DocComment | None = None
            if leading and trailing:
                doc = self._merge_comments(leading, trailing)
            elif leading:
                doc = leading
            elif trailing:
                doc = trailing

            if doc is None:
                continue

            # Handle @file as special (file-level doc)
            if self._is_file_comment(doc):
                file_key = f"__file__{symbol.file_path}"
                result[file_key] = doc
                continue

            # Track group state
            tag_prefix = re.escape(self.parser.tag_prefix)
            if doc.group is not None:
                current_group = doc.group if doc.group else None

            # Check for @endgroup in raw text
            endgroup_re = re.compile(rf"{tag_prefix}endgroup\b")
            if doc.raw_text and endgroup_re.search(doc.raw_text):
                current_group = None

            # Assign current group if not explicitly set
            if current_group and doc.group is None:
                doc.group = current_group

            result[symbol.qualified_name] = doc

        return result

    def _walk_symbols(self, symbols: list[SymbolInfo]) -> Iterator[SymbolInfo]:
        """Flatten nested SymbolInfo tree for iteration.

        Yields symbols in depth-first pre-order.

        Args:
            symbols: List of top-level SymbolInfo nodes.

        Yields:
            Each SymbolInfo in the tree.
        """
        for sym in symbols:
            yield sym
            if sym.children:
                yield from self._walk_symbols(sym.children)

    def _has_doc_trivia(self, trivias: list[TriviaInfo]) -> bool:
        """Check if any trivia in the list is a doc comment.

        Doc comments are identified by ``///``, ``//!``, ``//!<``, ``/**``,
        or ``/*!`` markers.

        Args:
            trivias: List of TriviaInfo objects.

        Returns:
            True if at least one doc comment trivia is present.
        """
        for trivia in trivias:
            text = trivia.text.strip()
            if (
                text.startswith("///")
                or text.startswith("//!")
                or text.startswith("/**")
                or text.startswith("/*!")
            ):
                return True
        return False

    def _extract_doc_text(self, trivias: list[TriviaInfo]) -> str:
        """Combine doc comment trivias into single text, stripping markers.

        Only includes trivia items that are actual doc comments. Regular
        ``//`` comments are excluded.

        Args:
            trivias: List of TriviaInfo objects.

        Returns:
            Combined raw doc comment text.
        """
        doc_lines: list[str] = []
        for trivia in trivias:
            text = trivia.text.strip()
            if (
                text.startswith("///")
                or text.startswith("//!")
                or text.startswith("/**")
                or text.startswith("/*!")
            ):
                doc_lines.append(trivia.text)
        return "\n".join(doc_lines)

    def _merge_comments(self, leading: DocComment, trailing: DocComment) -> DocComment:
        """Merge leading and trailing doc comments for the same symbol.

        The leading comment takes precedence for scalar fields (brief, author,
        etc.). List fields are concatenated. The trailing comment can supplement
        the leading one.

        Args:
            leading: DocComment from leading trivia.
            trailing: DocComment from trailing trivia.

        Returns:
            Merged DocComment.
        """
        merged = DocComment(raw_text=leading.raw_text + "\n" + trailing.raw_text)

        # Scalar fields: prefer leading, fall back to trailing
        merged.brief = leading.brief or trailing.brief
        merged.description = leading.description or trailing.description
        merged.returns = leading.returns or trailing.returns
        merged.deprecated = leading.deprecated or trailing.deprecated
        merged.since = leading.since or trailing.since
        merged.author = leading.author or trailing.author
        merged.version = leading.version or trailing.version
        merged.file_doc = leading.file_doc if leading.file_doc is not None else trailing.file_doc
        merged.group = leading.group if leading.group is not None else trailing.group

        # List fields: concatenate
        merged.params = leading.params + trailing.params
        merged.ports = leading.ports + trailing.ports
        merged.signals = leading.signals + trailing.signals
        merged.see_also = leading.see_also + trailing.see_also
        merged.notes = leading.notes + trailing.notes
        merged.warnings = leading.warnings + trailing.warnings
        merged.examples = leading.examples + trailing.examples
        merged.todos = leading.todos + trailing.todos
        merged.constraints = leading.constraints + trailing.constraints
        merged.coverage = leading.coverage + trailing.coverage
        merged.wavedrom_blocks = leading.wavedrom_blocks + trailing.wavedrom_blocks
        merged.mermaid_blocks = leading.mermaid_blocks + trailing.mermaid_blocks
        merged.code_blocks = leading.code_blocks + trailing.code_blocks

        # Custom tags: merge dicts
        merged.custom_tags = dict(leading.custom_tags)
        for key, vals in trailing.custom_tags.items():
            merged.custom_tags.setdefault(key, []).extend(vals)

        return merged

    def _is_file_comment(self, comment: DocComment) -> bool:
        """Check if this is a @file documentation comment.

        Args:
            comment: Parsed DocComment to check.

        Returns:
            True if the comment has a ``@file`` tag.
        """
        return comment.file_doc is not None
