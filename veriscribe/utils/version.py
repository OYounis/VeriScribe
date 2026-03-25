"""Version retrieval utilities for VeriScribe."""

from __future__ import annotations

from importlib.metadata import PackageNotFoundError, version


def get_version() -> str:
    """Read the installed package version from metadata.

    Falls back to reading from pyproject.toml when the package is not
    installed (e.g. during development without ``pip install -e``).

    Returns:
        The version string, or ``"0.0.0-dev"`` if it cannot be determined.
    """
    try:
        return version("veriscribe")
    except PackageNotFoundError:
        pass

    # Fallback: read pyproject.toml from the project root.
    try:
        from pathlib import Path

        pyproject = Path(__file__).resolve().parents[2] / "pyproject.toml"
        if pyproject.exists():
            import tomllib

            with pyproject.open("rb") as fh:
                data = tomllib.load(fh)
            return str(data.get("project", {}).get("version", "0.0.0-dev"))
    except Exception:  # noqa: BLE001
        pass

    return "0.0.0-dev"
