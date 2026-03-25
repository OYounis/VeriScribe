"""Rich-powered logging configuration for VeriScribe."""

from __future__ import annotations

import logging
from pathlib import Path

from rich.logging import RichHandler


def setup_logging(level: str = "info", log_file: str | None = None) -> None:
    """Configure Python logging with a Rich console handler and optional file handler.

    Args:
        level: Logging level as a lowercase string (debug, info, warning, error).
        log_file: Optional path to a log file. When provided, a ``FileHandler``
            is added that writes log records to disk.

    Raises:
        ValueError: If *level* is not one of the recognised level names.
    """
    valid_levels = {"debug", "info", "warning", "error"}
    normalised = level.lower()
    if normalised not in valid_levels:
        msg = f"Invalid log level {level!r}. Must be one of {sorted(valid_levels)}."
        raise ValueError(msg)

    numeric_level = getattr(logging, normalised.upper())

    root_logger = logging.getLogger("veriscribe")
    root_logger.setLevel(numeric_level)

    # Remove existing handlers to avoid duplicates when called more than once.
    root_logger.handlers.clear()

    console_handler = RichHandler(
        level=numeric_level,
        show_time=True,
        show_path=True,
        markup=True,
        rich_tracebacks=True,
    )
    console_handler.setFormatter(logging.Formatter("%(message)s"))
    root_logger.addHandler(console_handler)

    if log_file is not None:
        file_path = Path(log_file)
        file_path.parent.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(str(file_path), encoding="utf-8")
        file_handler.setLevel(numeric_level)
        file_handler.setFormatter(
            logging.Formatter("%(asctime)s | %(name)s | %(levelname)s | %(message)s")
        )
        root_logger.addHandler(file_handler)


def get_logger(name: str) -> logging.Logger:
    """Return a child logger within the ``veriscribe`` namespace.

    Args:
        name: Logger name, typically ``__name__`` of the calling module.

    Returns:
        A configured ``logging.Logger`` instance.
    """
    return logging.getLogger(f"veriscribe.{name}")
