"""Output renderers for HTML, PDF, and Markdown.

Public API:
    - ``BaseRenderer`` -- abstract renderer base
    - ``RendererResult`` -- rendering outcome data class
    - ``get_renderer`` -- factory to instantiate a renderer by format name
"""

from __future__ import annotations

from veriscribe.renderers.base import BaseRenderer, RendererResult, get_renderer

__all__ = [
    "BaseRenderer",
    "RendererResult",
    "get_renderer",
]
