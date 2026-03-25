"""Pinout diagram generator using Graphviz HTML-like labels.

Generates professional pinout diagrams for SystemVerilog modules and
interfaces with color-coded ports, bus width annotations, and port
grouping by direction or interface.
"""

from __future__ import annotations

import html
import logging
from pathlib import Path
from typing import TYPE_CHECKING

from veriscribe.config import PinoutConfig

if TYPE_CHECKING:
    from veriscribe.model.module import ModuleDoc, PortDoc

_log = logging.getLogger("veriscribe.diagrams.pinout")

# Header background color (dark slate)
_HEADER_BG = "#37474F"
_HEADER_FG = "white"
_PARAM_FG = "#B0BEC5"

# Table styling constants
_TABLE_BORDER = "2"
_CELL_PADDING = "6"


class PinoutGenerator:
    """Generates Graphviz pinout diagrams for modules and interfaces.

    Creates a visual representation of a module's port interface with:
    - Color-coded ports by direction (input/output/inout)
    - Special highlighting for clock and reset ports
    - Bus width annotations
    - Port grouping by interface (when configured)
    - Parameter summary in module header

    Args:
        config: Pinout diagram configuration.
    """

    def __init__(self, config: PinoutConfig) -> None:
        self.config = config
        self.style = config.style

    def generate(self, module: ModuleDoc) -> str:
        """Generate DOT source for a module pinout diagram.

        Args:
            module: The module documentation to generate a pinout for.

        Returns:
            DOT source string for the pinout diagram.
        """
        return self.generate_dot(module)

    def generate_dot(self, module: ModuleDoc) -> str:
        """Generate raw DOT source string.

        Args:
            module: The module documentation to generate a pinout for.

        Returns:
            DOT source string.
        """
        label = self._build_html_label(module)
        rankdir = self.style.rankdir
        font = self.style.font

        lines = [
            "digraph pinout {",
            f"    rankdir={rankdir};",
            f'    node [shape=plaintext, fontname="{font}"];',
            "",
            f"    module [label=<{label}>];",
            "}",
        ]
        return "\n".join(lines)

    def render_to_file(self, module: ModuleDoc, output_path: Path, fmt: str = "svg") -> Path:
        """Render pinout to file (SVG or PNG).

        Uses the graphviz Python package to render. Falls back gracefully
        if graphviz is not installed.

        Args:
            module: The module to render.
            output_path: Destination file path (without extension).
            fmt: Output format (``"svg"`` or ``"png"``).

        Returns:
            Path to the rendered file.

        Raises:
            RuntimeError: If graphviz is not available and rendering fails.
        """
        try:
            import graphviz  # type: ignore[import-untyped]
        except ImportError:
            _log.warning(
                "graphviz Python package not installed; cannot render pinout to file for %s",
                module.name,
            )
            # Write DOT source as fallback
            dot_path = output_path.with_suffix(".dot")
            dot_path.write_text(self.generate_dot(module), encoding="utf-8")
            return dot_path

        dot_source = self.generate_dot(module)
        graph = graphviz.Source(dot_source)
        rendered = graph.render(
            filename=str(output_path.with_suffix("")),
            format=fmt,
            cleanup=True,
        )
        return Path(rendered)

    def render_to_string(self, module: ModuleDoc) -> str:
        """Render pinout to inline SVG string.

        Args:
            module: The module to render.

        Returns:
            SVG markup string. Returns empty string if rendering fails.
        """
        try:
            import graphviz
        except ImportError:
            _log.warning(
                "graphviz Python package not installed; cannot render pinout SVG for %s",
                module.name,
            )
            return ""

        dot_source = self.generate_dot(module)
        try:
            graph = graphviz.Source(dot_source)
            svg_bytes: str = graph.pipe(format="svg").decode("utf-8")
            # Strip XML declaration and DOCTYPE for inline embedding
            lines = svg_bytes.split("\n")
            svg_lines = [
                ln for ln in lines if not ln.startswith("<?xml") and not ln.startswith("<!DOCTYPE")
            ]
            return "\n".join(svg_lines)
        except Exception:
            _log.warning("Failed to render pinout SVG for %s", module.name, exc_info=True)
            return ""

    def _build_html_label(self, module: ModuleDoc) -> str:
        """Build Graphviz HTML-like label for the module box.

        Structure using HTML TABLE:
        - Header row: module name, parameter summary
        - Body: two columns (inputs left, outputs right)
        - Footer: inout ports spanning full width

        Args:
            module: The module to build the label for.

        Returns:
            HTML TABLE label string.
        """
        groups = self._group_ports(module.ports)
        inputs = groups.get("input", [])
        outputs = groups.get("output", [])
        inouts = groups.get("inout", [])
        # Collect interface groups (keys that aren't standard direction buckets)
        interface_groups = {
            k: v for k, v in groups.items() if k not in ("input", "output", "inout")
        }

        rows: list[str] = []

        # --- Header row ---
        param_line = self._format_params_summary(module)
        header_parts = [
            f'<TR><TD COLSPAN="2" BGCOLOR="{_HEADER_BG}" ALIGN="CENTER">',
            f'<FONT COLOR="{_HEADER_FG}" POINT-SIZE="14"><B>{_esc(module.name)}</B></FONT>',
        ]
        if param_line:
            header_parts.append("<BR/>")
            header_parts.append(
                f'<FONT COLOR="{_PARAM_FG}" POINT-SIZE="10">{_esc(param_line)}</FONT>'
            )
        header_parts.append("</TD></TR>")
        rows.append("".join(header_parts))

        # --- Interface group rows ---
        for iface_name, iface_ports in interface_groups.items():
            port_labels: list[str] = []
            for port in iface_ports:
                color = self._get_port_color(port)
                text_color = _text_color_for_bg(color)
                label = self._format_port_label(port)
                port_labels.append(f'<FONT COLOR="{text_color}">{_esc(label)}</FONT>')
            ports_text = "  ".join(port_labels)
            rows.append(
                f'<TR><TD COLSPAN="2" BGCOLOR="{_HEADER_BG}" ALIGN="CENTER">'
                f'<FONT COLOR="{_HEADER_FG}" POINT-SIZE="10">'
                f"<B>{_esc(iface_name)}</B></FONT><BR/>"
                f"{ports_text}</TD></TR>"
            )

        # --- Input / Output rows ---
        max_rows = max(len(inputs), len(outputs), 1)
        for i in range(max_rows):
            left = self._port_cell(inputs[i], "LEFT") if i < len(inputs) else _empty_cell()
            right = self._port_cell(outputs[i], "RIGHT") if i < len(outputs) else _empty_cell()
            rows.append(f"<TR>{left}{right}</TR>")

        # --- Inout row ---
        if inouts:
            inout_cells: list[str] = []
            for port in inouts:
                color = self._get_port_color(port)
                text_color = _text_color_for_bg(color)
                label = self._format_port_label(port)
                inout_cells.append(f'<FONT COLOR="{text_color}">&lt;&gt; {_esc(label)}</FONT>')
            inout_text = "  ".join(inout_cells)
            rows.append(
                f'<TR><TD COLSPAN="2" BGCOLOR="{self.style.inout_color}" '
                f'ALIGN="CENTER">{inout_text}</TD></TR>'
            )

        table_attrs = (
            f'BORDER="{_TABLE_BORDER}" CELLBORDER="1" CELLSPACING="0" '
            f'CELLPADDING="{_CELL_PADDING}" BGCOLOR="white" COLOR="#333333"'
        )
        body = "\n            ".join(rows)
        return f"\n        <TABLE {table_attrs}>\n            {body}\n        </TABLE>\n    "

    def _group_ports(self, ports: list[PortDoc]) -> dict[str, list[PortDoc]]:
        """Group ports by category.

        If ``group_by_interface`` is True and ports have ``interface_name``,
        groups by interface name. Otherwise groups into: inputs, outputs, inouts.
        Within each group, clocks come first, then resets, then alphabetical.

        Args:
            ports: The ports to group.

        Returns:
            Dictionary mapping group names to lists of ports.
        """
        if self.style.group_by_interface:
            has_iface = any(p.interface_name for p in ports)
            if has_iface:
                groups: dict[str, list[PortDoc]] = {}
                for p in ports:
                    key = p.interface_name or p.direction
                    groups.setdefault(key, []).append(p)
                for key in groups:
                    groups[key] = _sort_ports(groups[key])
                return groups

        result: dict[str, list[PortDoc]] = {"input": [], "output": [], "inout": []}
        for p in ports:
            bucket = p.direction if p.direction in result else "inout"
            result[bucket].append(p)

        for key in result:
            result[key] = _sort_ports(result[key])
        return result

    def _format_port_label(self, port: PortDoc) -> str:
        """Format a single port's label text.

        Args:
            port: The port to format.

        Returns:
            Formatted label string with optional width annotations.
        """
        name = port.name
        if port.interface_name and port.modport_name:
            name = f"{port.interface_name}.{port.modport_name}"
        elif port.interface_name:
            name = port.interface_name

        if self.style.show_widths and port.dimensions:
            return f"{name} {port.dimensions}"
        if self.style.show_widths and port.width is not None and port.width > 1:
            return f"{name} [{port.width - 1}:0]"
        return name

    def _get_port_color(self, port: PortDoc) -> str:
        """Get background color for a port cell.

        Clock and reset ports override direction-based color.

        Args:
            port: The port to get the color for.

        Returns:
            Hex color string.
        """
        if port.is_clock:
            return self.style.clock_color
        if port.is_reset:
            return self.style.reset_color
        color_map = {
            "input": self.style.input_color,
            "output": self.style.output_color,
            "inout": self.style.inout_color,
        }
        return color_map.get(port.direction, self.style.inout_color)

    def _format_params_summary(self, module: ModuleDoc) -> str:
        """Format parameters as ``'#(.WIDTH(32), .DEPTH(16))'``.

        Args:
            module: The module whose parameters to summarize.

        Returns:
            Parameter summary string, or empty string if no parameters.
        """
        params = [p for p in module.parameters if not p.is_local]
        if not params:
            return ""
        parts: list[str] = []
        for p in params:
            val = p.default_value if p.default_value else "?"
            parts.append(f".{p.name}({val})")
        return f"#({', '.join(parts)})"

    def _port_cell(self, port: PortDoc, align: str) -> str:
        """Build a single port TD cell.

        Args:
            port: The port to render.
            align: Cell alignment (``"LEFT"`` or ``"RIGHT"``).

        Returns:
            HTML TD element string.
        """
        color = self._get_port_color(port)
        text_color = _text_color_for_bg(color)
        label = self._format_port_label(port)
        is_bold = self.style.bus_style == "bold" and (
            (port.width is not None and port.width > 1) or port.dimensions
        )

        text = f"&#9658; {_esc(label)}" if align == "LEFT" else f"{_esc(label)} &#9658;"

        font_text = f'<FONT COLOR="{text_color}">{text}</FONT>'
        if is_bold:
            font_text = f'<FONT COLOR="{text_color}"><B>{text}</B></FONT>'

        port_attr = f' PORT="{_esc(port.name)}"' if port.name else ""
        return f'<TD BGCOLOR="{color}" ALIGN="{align}"{port_attr}>{font_text}</TD>'


def _esc(text: str) -> str:
    """Escape text for use in Graphviz HTML labels.

    Args:
        text: The text to escape.

    Returns:
        Escaped text safe for HTML-like labels.
    """
    return html.escape(text, quote=True)


def _empty_cell() -> str:
    """Return an empty table cell.

    Returns:
        HTML TD element for an empty cell.
    """
    return '<TD BGCOLOR="white"></TD>'


def _text_color_for_bg(bg_color: str) -> str:
    """Choose black or white text color based on background luminance.

    Args:
        bg_color: Background color as hex string (e.g. ``"#4CAF50"``).

    Returns:
        ``"white"`` for dark backgrounds, ``"#333333"`` for light backgrounds.
    """
    bg = bg_color.lstrip("#")
    if len(bg) != 6:
        return "#333333"
    try:
        r, g, b = int(bg[0:2], 16), int(bg[2:4], 16), int(bg[4:6], 16)
    except ValueError:
        return "#333333"
    luminance = 0.299 * r + 0.587 * g + 0.114 * b
    return "white" if luminance < 128 else "#333333"


def _sort_ports(ports: list[PortDoc]) -> list[PortDoc]:
    """Sort ports: clocks first, resets second, then alphabetical.

    Args:
        ports: The ports to sort.

    Returns:
        Sorted list of ports.
    """

    def sort_key(p: PortDoc) -> tuple[int, str]:
        if p.is_clock:
            return (0, p.name)
        if p.is_reset:
            return (1, p.name)
        return (2, p.name)

    return sorted(ports, key=sort_key)
