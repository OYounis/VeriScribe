"""Plugin hook registry using the observer pattern."""

from __future__ import annotations

import logging
from collections import defaultdict
from pathlib import Path
from typing import Any, Protocol

_log = logging.getLogger("veriscribe.plugins.hooks")

# Hook point names.
HOOK_CONFIG_LOADED = "on_config_loaded"
HOOK_FILES_DISCOVERED = "on_files_discovered"
HOOK_ENTITY_DISCOVERED = "on_entity_discovered"
HOOK_MODEL_BUILT = "on_model_built"
HOOK_PRE_RENDER = "on_pre_render"
HOOK_POST_RENDER = "on_post_render"
HOOK_BUILD_COMPLETE = "on_build_complete"

ALL_HOOKS: list[str] = [
    HOOK_CONFIG_LOADED,
    HOOK_FILES_DISCOVERED,
    HOOK_ENTITY_DISCOVERED,
    HOOK_MODEL_BUILT,
    HOOK_PRE_RENDER,
    HOOK_POST_RENDER,
    HOOK_BUILD_COMPLETE,
]


class VeriScribePlugin(Protocol):
    """Protocol that plugins may implement.

    Plugins do not need to implement every hook; only the methods they
    define will be called.
    """

    name: str

    def on_config_loaded(self, config: Any) -> None: ...  # noqa: E704

    def on_files_discovered(self, files: list[Path]) -> None: ...  # noqa: E704

    def on_entity_discovered(self, entity: Any) -> None: ...  # noqa: E704

    def on_model_built(self, registry: Any) -> None: ...  # noqa: E704

    def on_pre_render(self, fmt: str, registry: Any) -> None: ...  # noqa: E704

    def on_post_render(self, fmt: str, result: Any) -> None: ...  # noqa: E704

    def on_build_complete(self, result: Any) -> None: ...  # noqa: E704


class PluginHooks:
    """Registry of plugin hook points.

    Plugins register themselves via ``register()``.  The engine calls
    ``fire()`` at each hook point to notify all interested plugins.
    """

    def __init__(self) -> None:
        """Initialise an empty hook registry."""
        self._listeners: dict[str, list[Any]] = defaultdict(list)

    def register(self, plugin: Any) -> None:
        """Register a plugin instance for all hooks it supports.

        Args:
            plugin: An object that implements one or more hook methods.
        """
        plugin_name = getattr(plugin, "name", type(plugin).__name__)
        registered = 0
        for hook in ALL_HOOKS:
            if callable(getattr(plugin, hook, None)):
                self._listeners[hook].append(plugin)
                registered += 1
        _log.info("Registered plugin %r (%d hooks).", plugin_name, registered)

    def fire(self, hook: str, *args: Any, **kwargs: Any) -> None:
        """Fire a hook, calling all registered listeners.

        Exceptions raised by individual plugins are logged but do not
        prevent other plugins from being called.

        Args:
            hook: The hook name (one of ``ALL_HOOKS``).
            *args: Positional arguments forwarded to the hook method.
            **kwargs: Keyword arguments forwarded to the hook method.
        """
        for listener in self._listeners.get(hook, []):
            try:
                method = getattr(listener, hook)
                method(*args, **kwargs)
            except Exception:  # noqa: BLE001
                _log.exception(
                    "Plugin %r raised an error on hook %r.",
                    getattr(listener, "name", type(listener).__name__),
                    hook,
                )
