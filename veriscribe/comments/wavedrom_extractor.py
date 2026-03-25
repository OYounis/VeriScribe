"""WaveDrom timing diagram extraction and validation.

Extracts WaveDrom JSON blocks from documentation comments using brace-depth
counting (not regex) and validates the resulting JSON against the WaveDrom
schema requirements.
"""

from __future__ import annotations

import json
import re

from veriscribe.comments.doxygen_parser import WavedromBlock


class WavedromExtractor:
    """Extracts and validates WaveDrom timing diagram definitions from comments.

    Uses brace-depth counting to correctly handle nested JSON objects and
    strings containing brace characters.

    Args:
        tag_prefix: The tag prefix character (``"@"`` or ``"\\"``).
    """

    def __init__(self, tag_prefix: str = "@") -> None:
        self.tag_prefix = tag_prefix

    def extract(self, text: str) -> tuple[str, list[WavedromBlock]]:
        """Find all @wavedrom blocks in text and parse them.

        A WaveDrom block starts with the wavedrom tag and is followed by a JSON
        object. The JSON object starts at the first ``{`` after the tag and ends
        at the matching closing ``}``. Uses brace-depth counting to handle
        nested objects correctly.

        Args:
            text: Normalized comment text.

        Returns:
            Tuple of (text with wavedrom blocks removed, list of WavedromBlock).
        """
        prefix = re.escape(self.tag_prefix)
        tag_re = re.compile(rf"{prefix}wavedrom\b", re.MULTILINE)

        blocks: list[WavedromBlock] = []
        # Collect ranges to remove (start, end)
        remove_ranges: list[tuple[int, int]] = []

        for match in tag_re.finditer(text):
            tag_start = match.start()
            after_tag = match.end()

            # Find the first { after the tag
            brace_start = -1
            for i in range(after_tag, len(text)):
                if text[i] == "{":
                    brace_start = i
                    break
                if text[i] not in (" ", "\t", "\n", "\r"):
                    break

            if brace_start == -1:
                continue

            brace_end = self._find_matching_brace(text, brace_start)
            if brace_end == -1:
                continue

            raw_json = text[brace_start : brace_end + 1]
            source_line = text[:tag_start].count("\n")

            try:
                data: dict[str, object] = json.loads(raw_json)
            except json.JSONDecodeError:
                continue

            if not isinstance(data, dict):
                continue

            warnings = self.validate_wavedrom(data)
            blocks.append(
                WavedromBlock(
                    json_data=data,
                    source_line=source_line,
                    raw_source=raw_json,
                    warnings=warnings,
                )
            )
            remove_ranges.append((tag_start, brace_end + 1))

        # Remove blocks from text in reverse order
        result = text
        for start, end in reversed(remove_ranges):
            result = result[:start] + result[end:]

        return result, blocks

    def validate_wavedrom(self, data: dict[str, object]) -> list[str]:
        """Validate WaveDrom JSON structure.

        Valid WaveDrom must have at least one of:
        - ``"signal"``: array of signal objects
        - ``"reg"``: register definition
        - ``"assign"``: assignment notation

        Signal objects must have ``"name"`` and ``"wave"`` fields.
        Wave characters must be from: ``01xzudpnhl=2345.|``

        Args:
            data: Parsed JSON dictionary.

        Returns:
            List of warning strings (empty means valid).
        """
        warnings: list[str] = []

        has_signal = "signal" in data
        has_reg = "reg" in data
        has_assign = "assign" in data

        if not (has_signal or has_reg or has_assign):
            warnings.append("WaveDrom JSON must contain 'signal', 'reg', or 'assign' key.")
            return warnings

        if has_signal:
            signals = data["signal"]
            if not isinstance(signals, list):
                warnings.append("'signal' must be an array.")
                return warnings

            self._validate_signal_list(signals, warnings)

        return warnings

    def _validate_signal_list(self, signals: list[object], warnings: list[str]) -> None:
        """Recursively validate a signal list (may contain signal groups).

        Args:
            signals: List of signal objects or nested signal group arrays.
            warnings: Accumulator for warning messages.
        """
        valid_wave_chars = set("01xzudpnhl=2345.|")
        for item in signals:
            if isinstance(item, list):
                # Signal group: first element may be a label string
                sub = item[1:] if item and isinstance(item[0], str) else item
                self._validate_signal_list(sub, warnings)
            elif isinstance(item, dict):
                if not item:
                    # Empty dict is a spacer, valid
                    continue
                if "name" in item and "wave" in item:
                    wave = str(item["wave"])
                    invalid = set(wave) - valid_wave_chars
                    if invalid:
                        warnings.append(
                            f"Signal '{item['name']}' has invalid wave chars: {sorted(invalid)}"
                        )

    def _find_matching_brace(self, text: str, start: int) -> int:
        """Find the position of the closing brace matching the opening at start.

        Handles nested braces and ignores braces inside JSON strings (including
        escaped quotes).

        Args:
            text: Full text to scan.
            start: Index of the opening ``{``.

        Returns:
            Index of the matching ``}``, or ``-1`` if unmatched.
        """
        if start >= len(text) or text[start] != "{":
            return -1

        depth = 0
        in_string = False
        i = start

        while i < len(text):
            ch = text[i]

            if in_string:
                if ch == "\\" and i + 1 < len(text):
                    i += 2  # Skip escaped character
                    continue
                if ch == '"':
                    in_string = False
            else:
                if ch == '"':
                    in_string = True
                elif ch == "{":
                    depth += 1
                elif ch == "}":
                    depth -= 1
                    if depth == 0:
                        return i

            i += 1

        return -1
