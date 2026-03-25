"""Mermaid diagram renderer with CLI and client-side fallback.

Renders Mermaid diagram source to SVG using two strategies:
1. ``npx -p @mermaid-js/mermaid-cli mmdc`` (server-side, preferred)
2. Client-side fallback: ``<pre class="mermaid">`` block for browser rendering
"""

from __future__ import annotations

import json
import logging
import shutil
import subprocess
import tempfile
from pathlib import Path

from veriscribe.config import MermaidConfig

_log = logging.getLogger("veriscribe.diagrams.mermaid_render")


class MermaidRenderer:
    """Renders Mermaid diagram source to SVG.

    Rendering strategies:
    1. ``npx -p @mermaid-js/mermaid-cli mmdc`` (server-side, preferred)
    2. Client-side fallback: return a ``<pre class="mermaid">`` block
       for browser-side rendering

    Args:
        config: Mermaid rendering configuration.
    """

    def __init__(self, config: MermaidConfig) -> None:
        self.config = config
        self._renderer = self._detect_renderer()

    def _detect_renderer(self) -> str:
        """Detect available rendering method.

        Returns:
            ``"cli"`` or ``"client"`` indicating the best available renderer.
        """
        if shutil.which("npx"):
            try:
                result = subprocess.run(
                    ["npx", "--yes", "-p", "@mermaid-js/mermaid-cli", "mmdc", "--help"],
                    capture_output=True,
                    timeout=30,
                    check=False,
                )
                if result.returncode == 0:
                    return "cli"
            except (subprocess.TimeoutExpired, OSError):
                pass

        _log.info("Mermaid CLI (mmdc) not available; will use client-side fallback")
        return "client"

    def render_to_file(self, mermaid_source: str, output_path: Path) -> Path:
        """Render Mermaid to SVG file.

        Args:
            mermaid_source: Mermaid diagram source text.
            output_path: Destination SVG file path.

        Returns:
            Path to the rendered file.
        """
        svg_str = self.render_to_string(mermaid_source)
        if svg_str and not svg_str.startswith("<pre"):
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(svg_str, encoding="utf-8")
            return output_path

        # Fallback: write client-side HTML
        html_path = output_path.with_suffix(".html")
        html_path.parent.mkdir(parents=True, exist_ok=True)
        html_path.write_text(self.render_client_side(mermaid_source), encoding="utf-8")
        return html_path

    def render_to_string(self, mermaid_source: str) -> str:
        """Render to inline SVG string.

        Falls back to client-side HTML if CLI is not available.

        Args:
            mermaid_source: Mermaid diagram source text.

        Returns:
            SVG string, or client-side HTML fallback.
        """
        if self._renderer == "cli":
            try:
                return self._render_cli(mermaid_source)
            except Exception:
                _log.warning(
                    "Mermaid CLI rendering failed; using client-side fallback",
                    exc_info=True,
                )

        return self.render_client_side(mermaid_source)

    def render_client_side(self, mermaid_source: str) -> str:
        """Generate HTML snippet for client-side rendering.

        Returns a ``<pre class="mermaid">`` block that the Mermaid JS
        library will render in the browser.

        Args:
            mermaid_source: Mermaid diagram source text.

        Returns:
            HTML snippet string.
        """
        return f'<pre class="mermaid">\n{mermaid_source}\n</pre>'

    def _render_cli(self, source: str) -> str:
        """Use npx mmdc with temp files to render SVG.

        Args:
            source: Mermaid diagram source text.

        Returns:
            SVG string.

        Raises:
            RuntimeError: If CLI invocation fails.
        """
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".mmd", delete=False, encoding="utf-8"
        ) as inp:
            inp.write(source)
            inp_path = Path(inp.name)

        out_path = inp_path.with_suffix(".svg")
        config_path = inp_path.with_suffix(".json")
        try:
            # Write mmdc config
            config_data = self._get_mmdc_config()
            config_path.write_text(json.dumps(config_data), encoding="utf-8")

            result = subprocess.run(
                [
                    "npx",
                    "--yes",
                    "-p",
                    "@mermaid-js/mermaid-cli",
                    "mmdc",
                    "-i",
                    str(inp_path),
                    "-o",
                    str(out_path),
                    "-c",
                    str(config_path),
                ],
                capture_output=True,
                timeout=60,
                check=True,
            )
            if result.returncode != 0:
                msg = f"mmdc failed: {result.stderr.decode()}"
                raise RuntimeError(msg)
            return out_path.read_text(encoding="utf-8")
        finally:
            inp_path.unlink(missing_ok=True)
            out_path.unlink(missing_ok=True)
            config_path.unlink(missing_ok=True)

    def _get_mmdc_config(self) -> dict[str, str]:
        """Generate mmdc configuration with theme from config.

        Returns:
            Dictionary suitable for mmdc JSON config.
        """
        return {"theme": self.config.theme}
