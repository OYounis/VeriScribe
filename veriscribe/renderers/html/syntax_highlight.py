"""Pygments-based SystemVerilog syntax highlighting for HTML output.

Provides ``SVHighlighter`` which wraps the Pygments ``SystemVerilogLexer``
to produce highlighted HTML fragments and full source blocks, plus the
CSS for the chosen colour theme.
"""

from __future__ import annotations

import logging

from pygments import highlight as _pygments_highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import SystemVerilogLexer

_log = logging.getLogger("veriscribe.renderers.html.syntax_highlight")


class SVHighlighter:
    """SystemVerilog syntax highlighter using Pygments.

    Args:
        theme: Pygments style name (e.g. ``"monokai"``, ``"default"``).
    """

    def __init__(self, theme: str = "monokai") -> None:
        self.theme = theme
        self.lexer = SystemVerilogLexer()
        self.formatter = HtmlFormatter(
            style=theme,
            nowrap=False,
            cssclass="highlight",
        )
        self._inline_formatter = HtmlFormatter(
            style=theme,
            nowrap=True,
        )

    def highlight(self, source: str) -> str:
        """Highlight a full SystemVerilog source block and return HTML.

        Args:
            source: The SystemVerilog source text.

        Returns:
            An HTML string with syntax-highlighted markup.
        """
        if not source:
            return ""
        result: str = _pygments_highlight(source, self.lexer, self.formatter)
        return result

    def highlight_inline(self, fragment: str) -> str:
        """Highlight a single-line SystemVerilog fragment and return HTML.

        Unlike :meth:`highlight`, this returns unwrapped inline HTML
        suitable for embedding within a paragraph or table cell.

        Args:
            fragment: A short SystemVerilog code fragment.

        Returns:
            Inline highlighted HTML string.
        """
        if not fragment:
            return ""
        result: str = _pygments_highlight(fragment, self.lexer, self._inline_formatter)
        return result.strip()

    def get_css(self) -> str:
        """Get the CSS rules for the current Pygments theme.

        Returns:
            A CSS string for the ``"highlight"`` class.
        """
        css: str = self.formatter.get_style_defs(".highlight")
        return css
