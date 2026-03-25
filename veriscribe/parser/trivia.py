"""Trivia (comment) extraction from pyslang syntax nodes.

Trivia tokens in slang are whitespace, comments, and preprocessor
directives attached to the leading edge of each real token.  This
module extracts documentation comments and normalises them for
downstream processing.
"""

from __future__ import annotations

import textwrap
from typing import Any

from veriscribe.parser._types import TriviaInfo


class TriviaExtractor:
    """Extracts documentation comments from slang syntax trivia tokens.

    Args:
        source_manager: The pyslang ``SourceManager`` used to resolve
            line/column numbers from ``SourceLocation`` objects.
    """

    def __init__(self, source_manager: Any) -> None:
        self._sm: Any = source_manager

    # ------------------------------------------------------------------
    # Public helpers
    # ------------------------------------------------------------------

    def extract_leading_trivia(self, syntax_node: Any) -> list[TriviaInfo]:
        """Get comments immediately before a syntax node.

        Walk backward through trivia tokens from the first token.
        Collect consecutive comment tokens (``///``, ``/** */``, ``//!``).
        Stop at the first non-whitespace, non-comment trivia.

        Args:
            syntax_node: A pyslang ``SyntaxNode``.

        Returns:
            A list of ``TriviaInfo`` for leading comments.
        """
        if syntax_node is None:
            return []

        try:
            first_token = syntax_node.getFirstToken()
        except Exception:
            return []

        if first_token is None:
            return []

        result: list[TriviaInfo] = []
        try:
            trivias = first_token.trivia
        except Exception:
            return []

        for trivia in trivias:
            kind_str = str(trivia.kind)
            raw = trivia.getRawText()
            if "LineComment" in kind_str or "BlockComment" in kind_str:
                trivia_kind = "line_comment" if "LineComment" in kind_str else "block_comment"
                line = self._trivia_line(trivia, first_token)
                col = self._trivia_column(trivia, first_token)
                result.append(TriviaInfo(kind=trivia_kind, text=raw, line=line, column=col))

        return result

    def extract_trailing_trivia(self, syntax_node: Any) -> list[TriviaInfo]:
        """Get trailing comments on the same line.

        Check the last token's trailing trivia and the next token's leading
        trivia for ``//!<`` or ``/**<`` style doc comments.

        Args:
            syntax_node: A pyslang ``SyntaxNode``.

        Returns:
            A list of ``TriviaInfo`` for trailing doc comments.
        """
        if syntax_node is None:
            return []

        result: list[TriviaInfo] = []

        # In pyslang, trailing comments typically appear as leading trivia
        # on the *next* token (the comma, semicolon, close-paren, etc.).
        # We look at the last token's trivia, plus the next sibling token.
        try:
            last_token = syntax_node.getLastToken()
        except Exception:
            return []

        if last_token is None:
            return []

        # Check the last token's own trivia first.
        self._collect_trailing_comments(last_token, result)

        return result

    def extract_trailing_trivia_from_next_token(
        self,
        next_token: Any,
    ) -> list[TriviaInfo]:
        """Extract trailing doc comments from a token following the declaration.

        In ANSI port lists the ``//!<`` comment lives on the comma or
        close-paren token *after* the port declarator.

        Args:
            next_token: The token immediately following a declaration.

        Returns:
            A list of ``TriviaInfo`` for trailing doc comments found.
        """
        if next_token is None:
            return []
        result: list[TriviaInfo] = []
        self._collect_trailing_comments(next_token, result)
        return result

    # ------------------------------------------------------------------
    # Doc-comment classification
    # ------------------------------------------------------------------

    @staticmethod
    def is_doc_comment(text: str) -> bool:
        """Return ``True`` if *text* looks like a documentation comment.

        Doc comment markers: ``///``, ``/**`` (not plain ``/*``),
        ``//!``, ``//!<``, ``/**<``.

        Args:
            text: The raw comment text.

        Returns:
            ``True`` when the text is a documentation comment.
        """
        stripped = text.lstrip()
        if stripped.startswith("///"):
            return True
        if stripped.startswith("//!"):
            return True
        return bool(stripped.startswith("/**"))

    @staticmethod
    def strip_comment_markers(text: str) -> str:
        """Remove comment delimiters and normalise whitespace.

        * Removes leading ``///``, ``//!``, ``//!<``
        * Removes ``/* ... */`` delimiters
        * Removes leading ``*`` on each line of block comments
        * Preserves internal whitespace structure
        * Dedents to minimum indentation

        Args:
            text: Raw comment text.

        Returns:
            The cleaned comment body.
        """
        stripped = text.strip()

        # Line-comment styles: ///, //!, //!<
        for prefix in ("///", "//!<", "//!"):
            if stripped.startswith(prefix):
                body = stripped[len(prefix) :]
                # Remove at most one leading space.
                if body.startswith(" "):
                    body = body[1:]
                return body

        # Block-comment styles: /** ... */ or /**< ... */
        if stripped.startswith("/**") and stripped.endswith("*/"):
            inner = stripped[3:-2]
            # Strip leading < for /**< style.
            if inner.startswith("<"):
                inner = inner[1:]
            lines = inner.split("\n")
            cleaned: list[str] = []
            for line in lines:
                line = line.strip()
                if line.startswith("*"):
                    line = line[1:]
                    if line.startswith(" "):
                        line = line[1:]
                cleaned.append(line)
            result = "\n".join(cleaned).strip()
            return textwrap.dedent(result)

        # Plain /* ... */ (not a doc comment, but handle gracefully).
        if stripped.startswith("/*") and stripped.endswith("*/"):
            return stripped[2:-2].strip()

        return stripped

    def merge_consecutive_line_comments(
        self,
        trivias: list[TriviaInfo],
    ) -> list[TriviaInfo]:
        """Merge consecutive ``///`` lines into a single ``TriviaInfo``.

        Three consecutive ``///`` lines should produce one ``TriviaInfo``
        with the text joined by newlines (after stripping markers).

        Args:
            trivias: A list of individual trivia tokens.

        Returns:
            A new list with consecutive line-comments merged.
        """
        if not trivias:
            return []

        merged: list[TriviaInfo] = []
        acc: list[TriviaInfo] = []

        for t in trivias:
            is_doc_line = t.kind == "line_comment" and self.is_doc_comment(t.text)
            if is_doc_line:
                acc.append(t)
            else:
                if acc:
                    merged.append(self._merge_group(acc))
                    acc = []
                # Keep non-doc line comments and block comments as-is.
                if t.kind in ("line_comment", "block_comment"):
                    merged.append(t)

        if acc:
            merged.append(self._merge_group(acc))

        return merged

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _merge_group(self, group: list[TriviaInfo]) -> TriviaInfo:
        """Merge a group of consecutive line-comment trivias."""
        texts = [self.strip_comment_markers(t.text) for t in group]
        combined = "\n".join(texts)
        return TriviaInfo(
            kind="line_comment",
            text=combined,
            line=group[0].line,
            column=group[0].column,
        )

    def _collect_trailing_comments(
        self,
        token: Any,
        result: list[TriviaInfo],
    ) -> None:
        """Collect trailing doc comments from a token's trivia list."""
        try:
            trivias = token.trivia
        except Exception:
            return

        for trivia in trivias:
            kind_str = str(trivia.kind)
            raw = trivia.getRawText()
            if "LineComment" in kind_str or "BlockComment" in kind_str:
                # Only include explicit trailing-doc markers.
                stripped = raw.lstrip()
                if stripped.startswith("//!<") or stripped.startswith("/**<"):
                    trivia_kind = "line_comment" if "LineComment" in kind_str else "block_comment"
                    line = self._trivia_line(trivia, token)
                    col = self._trivia_column(trivia, token)
                    result.append(TriviaInfo(kind=trivia_kind, text=raw, line=line, column=col))

    def _trivia_line(self, trivia: Any, fallback_token: Any) -> int:
        """Resolve line number for a trivia token."""
        try:
            loc = trivia.getExplicitLocation()
            if loc is not None:
                return int(self._sm.getLineNumber(loc))
        except Exception:
            pass
        try:
            return int(self._sm.getLineNumber(fallback_token.location))
        except Exception:
            return 0

    def _trivia_column(self, trivia: Any, fallback_token: Any) -> int:
        """Resolve column number for a trivia token."""
        try:
            loc = trivia.getExplicitLocation()
            if loc is not None:
                return int(self._sm.getColumnNumber(loc))
        except Exception:
            pass
        try:
            return int(self._sm.getColumnNumber(fallback_token.location))
        except Exception:
            return 0
