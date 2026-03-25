"""Plugin loader -- imports plugin modules and instantiates them."""

from __future__ import annotations

import importlib
import logging
import sys
from pathlib import Path

from veriscribe.config import PluginsConfig
from veriscribe.plugins.hooks import PluginHooks

_log = logging.getLogger("veriscribe.plugins.loader")


def load_plugins(config: PluginsConfig) -> PluginHooks:
    """Import plugin modules from configured paths and register hooks.

    Each path in ``config.paths`` is added to ``sys.path`` so that plugins
    can be imported by their module name listed in ``config.enabled``.

    A plugin module must expose a ``create_plugin()`` factory that returns
    an object with one or more hook methods (see ``VeriScribePlugin``).

    Args:
        config: The ``PluginsConfig`` specifying paths and enabled plugins.

    Returns:
        A ``PluginHooks`` instance with all discovered plugins registered.
    """
    hooks = PluginHooks()

    for extra_path in config.paths:
        resolved = str(Path(extra_path).resolve())
        if resolved not in sys.path:
            sys.path.insert(0, resolved)

    for module_name in config.enabled:
        try:
            mod = importlib.import_module(module_name)
        except ImportError:
            _log.error(
                "Could not import plugin module %r. "
                "Ensure it is on sys.path or listed in plugins.paths.",
                module_name,
            )
            continue

        factory = getattr(mod, "create_plugin", None)
        if factory is None:
            _log.error(
                "Plugin module %r has no 'create_plugin()' factory function.",
                module_name,
            )
            continue

        try:
            plugin = factory()
        except Exception:  # noqa: BLE001
            _log.exception("Error instantiating plugin from %r.", module_name)
            continue

        hooks.register(plugin)

    return hooks
