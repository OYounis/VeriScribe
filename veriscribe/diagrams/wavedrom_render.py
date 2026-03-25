"""WaveDrom timing diagram renderer with multi-strategy fallback.

Renders WaveDrom JSON to SVG using three strategies tried in order:
1. ``wavedrom`` Python package
2. ``npx wavedrom-cli`` (Node.js CLI)
3. Client-side HTML fallback for browser rendering
"""

from __future__ import annotations

import json
import logging
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from veriscribe.config import WavedromConfig

_log = logging.getLogger("veriscribe.diagrams.wavedrom_render")


class WavedromRenderer:
    """Renders WaveDrom timing diagram JSON to SVG.

    Rendering strategies (tried in order):
    1. ``wavedrom`` Python package (``pip install wavedrom``)
    2. ``npx wavedrom-cli --input file.json --svg output.svg``
    3. Client-side fallback: return a ``<div>`` with WaveDrom JS data
       attribute for browser-side rendering (HTML output only)

    Args:
        config: WaveDrom rendering configuration.
    """

    def __init__(self, config: WavedromConfig) -> None:
        self.config = config
        self._renderer = self._detect_renderer()

    def _detect_renderer(self) -> str:
        """Detect available rendering method.

        Returns:
            ``"python"``, ``"cli"``, or ``"client"`` indicating the best
            available renderer.
        """
        # Try Python package
        try:
            import wavedrom  # type: ignore[import-not-found]  # noqa: F401

            return "python"
        except ImportError:
            pass

        # Try npx wavedrom-cli
        if shutil.which("npx"):
            try:
                result = subprocess.run(
                    ["npx", "--yes", "wavedrom-cli", "--help"],
                    capture_output=True,
                    timeout=30,
                    check=False,
                )
                if result.returncode == 0:
                    return "cli"
            except (subprocess.TimeoutExpired, OSError):
                pass

        _log.info("No WaveDrom renderer available; will use client-side fallback")
        return "client"

    def render_to_file(self, wavedrom_json: dict[str, Any], output_path: Path) -> Path:
        """Render WaveDrom to SVG file.

        Args:
            wavedrom_json: WaveDrom JSON data dictionary.
            output_path: Destination SVG file path.

        Returns:
            Path to the rendered SVG file.
        """
        svg_str = self.render_to_string(wavedrom_json)
        if svg_str and not svg_str.startswith("<div"):
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(svg_str, encoding="utf-8")
            return output_path

        # Fallback: write client-side HTML
        html_path = output_path.with_suffix(".html")
        html_path.parent.mkdir(parents=True, exist_ok=True)
        html_path.write_text(self.render_client_side(wavedrom_json), encoding="utf-8")
        return html_path

    def render_to_string(self, wavedrom_json: dict[str, Any]) -> str:
        """Render to inline SVG string.

        Falls back through rendering strategies. Returns client-side HTML
        as a last resort.

        Args:
            wavedrom_json: WaveDrom JSON data dictionary.

        Returns:
            SVG string, or client-side HTML fallback.
        """
        if self._renderer == "python":
            try:
                return self._render_python(wavedrom_json)
            except Exception:
                _log.warning(
                    "WaveDrom Python rendering failed; trying CLI",
                    exc_info=True,
                )

        if self._renderer in ("python", "cli"):
            try:
                return self._render_cli(wavedrom_json)
            except Exception:
                _log.warning(
                    "WaveDrom CLI rendering failed; using client-side fallback",
                    exc_info=True,
                )

        return self.render_client_side(wavedrom_json)

    def render_client_side(self, wavedrom_json: dict[str, Any]) -> str:
        """Generate HTML snippet for client-side rendering.

        Returns a ``<div>`` with embedded WaveDrom JSON that can be
        rendered in the browser using the WaveDrom JavaScript library.

        Args:
            wavedrom_json: WaveDrom JSON data dictionary.

        Returns:
            HTML snippet string.
        """
        json_str = json.dumps(wavedrom_json, indent=2)
        return (
            '<div class="wavedrom-container">\n'
            f'    <script type="WaveDrom">{json_str}</script>\n'
            "</div>"
        )

    def _render_python(self, data: dict[str, Any]) -> str:
        """Use wavedrom Python package to render SVG.

        Args:
            data: WaveDrom JSON data.

        Returns:
            SVG string.

        Raises:
            ImportError: If wavedrom package is not installed.
        """
        import wavedrom  # noqa: F811

        svg = wavedrom.render(data)
        return str(svg)

    def _render_cli(self, data: dict[str, Any]) -> str:
        """Use npx wavedrom-cli to render SVG.

        Creates temporary files for input/output and invokes the CLI.

        Args:
            data: WaveDrom JSON data.

        Returns:
            SVG string.

        Raises:
            RuntimeError: If CLI invocation fails.
        """
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False, encoding="utf-8"
        ) as inp:
            json.dump(data, inp)
            inp_path = Path(inp.name)

        out_path = inp_path.with_suffix(".svg")
        try:
            result = subprocess.run(
                [
                    "npx",
                    "--yes",
                    "wavedrom-cli",
                    "--input",
                    str(inp_path),
                    "--svg",
                    str(out_path),
                ],
                capture_output=True,
                timeout=60,
                check=True,
            )
            if result.returncode != 0:
                msg = f"wavedrom-cli failed: {result.stderr.decode()}"
                raise RuntimeError(msg)
            return out_path.read_text(encoding="utf-8")
        finally:
            inp_path.unlink(missing_ok=True)
            out_path.unlink(missing_ok=True)
