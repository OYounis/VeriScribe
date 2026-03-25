"""File-system utility functions used across VeriScribe."""

from __future__ import annotations

import shutil
from pathlib import Path

from veriscribe.utils.logger import get_logger

_log = get_logger(__name__)


def ensure_dir(path: Path) -> Path:
    """Create a directory tree if it does not already exist.

    Args:
        path: The directory path to create.

    Returns:
        The same *path* for convenient chaining.
    """
    path.mkdir(parents=True, exist_ok=True)
    return path


def clean_dir(path: Path) -> Path:
    """Remove a directory tree and recreate it empty.

    Args:
        path: The directory to clean.

    Returns:
        The freshly-created empty directory path.
    """
    if path.exists():
        shutil.rmtree(path)
        _log.debug("Removed directory: %s", path)
    path.mkdir(parents=True, exist_ok=True)
    return path


def copy_static_assets(src: Path, dst: Path) -> None:
    """Recursively copy static files from *src* into *dst*.

    Existing files in *dst* are overwritten.

    Args:
        src: Source directory containing static assets.
        dst: Destination directory.

    Raises:
        FileNotFoundError: If *src* does not exist.
    """
    if not src.exists():
        msg = f"Static asset source directory does not exist: {src}"
        raise FileNotFoundError(msg)
    shutil.copytree(src, dst, dirs_exist_ok=True)
    _log.debug("Copied static assets %s -> %s", src, dst)


def relative_path(from_path: Path, to_path: Path) -> str:
    """Compute a relative link between two output files.

    Both paths are resolved before computing the relative link so that
    symlinks and ``..`` segments are normalised.

    Args:
        from_path: The file whose page will contain the link.
        to_path: The file being linked to.

    Returns:
        A POSIX-style relative path string (forward slashes).
    """
    from_dir = from_path.resolve().parent
    target = to_path.resolve()
    try:
        rel = target.relative_to(from_dir)
    except ValueError:
        # Fall back to os-level relative path computation.
        import os

        rel = Path(os.path.relpath(target, from_dir))
    return rel.as_posix()


def read_text_file(path: Path, encoding: str = "utf-8") -> str:
    """Read a text file with user-friendly error handling.

    Args:
        path: Path to the file.
        encoding: Character encoding to use.

    Returns:
        The file contents as a string.

    Raises:
        FileNotFoundError: If the file does not exist, with a helpful message.
        UnicodeDecodeError: If the file cannot be decoded with the given encoding.
    """
    if not path.exists():
        msg = f"File not found: {path}. Check that the path is correct."
        raise FileNotFoundError(msg)
    return path.read_text(encoding=encoding)
