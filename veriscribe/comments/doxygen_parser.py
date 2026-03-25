"""Doxygen-style comment parser for SystemVerilog documentation.

Parses raw comment text into structured DocComment objects, handling the full
Doxygen tag vocabulary adapted for SystemVerilog plus VeriScribe-specific
extensions such as @wavedrom and @mermaid blocks.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from veriscribe.config import CommentsConfig


@dataclass
class ParamDoc:
    """Documentation for a function/task parameter or module port.

    Attributes:
        name: Parameter name.
        direction: One of ``"in"``, ``"out"``, ``"inout"``, or ``None``.
        description: Free-text description.
    """

    name: str
    direction: str | None = None
    description: str = ""


@dataclass
class PortTagDoc:
    """Documentation for a port via @port tag.

    Attributes:
        name: Port name.
        direction: Port direction (may be empty).
        description: Free-text description.
    """

    name: str
    direction: str = ""
    description: str = ""


@dataclass
class SignalTagDoc:
    """Documentation for a signal via @signal tag.

    Attributes:
        name: Signal name.
        description: Free-text description.
    """

    name: str
    description: str = ""


@dataclass
class ReturnDoc:
    """Documentation for return value.

    Attributes:
        type_hint: Optional type hint parsed from ``{type}`` syntax.
        description: Free-text description.
    """

    type_hint: str | None = None
    description: str = ""


@dataclass
class DeprecatedInfo:
    """Deprecation information.

    Attributes:
        message: Deprecation message.
        since: Version string when deprecation occurred.
        replacement: Suggested replacement symbol.
    """

    message: str = ""
    since: str | None = None
    replacement: str | None = None


@dataclass
class WavedromBlock:
    """A parsed WaveDrom timing diagram block.

    Attributes:
        json_data: Validated WaveDrom JSON as a dictionary.
        source_line: Line number within the comment.
        raw_source: Original JSON text.
        warnings: Validation warnings (empty means valid).
    """

    json_data: dict[str, object]
    source_line: int = 0
    raw_source: str = ""
    warnings: list[str] = field(default_factory=list)


@dataclass
class MermaidBlock:
    """A parsed Mermaid diagram block.

    Attributes:
        source: Raw Mermaid diagram text.
        diagram_type: Detected type such as ``flowchart``, ``classDiagram``, etc.
        source_line: Line number within the comment.
    """

    source: str
    diagram_type: str = ""
    source_line: int = 0


@dataclass
class CodeBlock:
    """An @code/@endcode block.

    Attributes:
        language: Language hint (``sv``, ``python``, etc.).
        content: Code content between the tags.
    """

    language: str = ""
    content: str = ""


@dataclass
class DocComment:
    """Fully parsed documentation comment.

    Contains all structured information extracted from a Doxygen-style comment,
    including tags, embedded diagrams, and custom tags.
    """

    brief: str = ""
    description: str = ""
    params: list[ParamDoc] = field(default_factory=list)
    returns: ReturnDoc | None = None
    ports: list[PortTagDoc] = field(default_factory=list)
    signals: list[SignalTagDoc] = field(default_factory=list)
    see_also: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    examples: list[str] = field(default_factory=list)
    todos: list[str] = field(default_factory=list)
    deprecated: DeprecatedInfo | None = None
    since: str | None = None
    author: str | None = None
    version: str | None = None
    file_doc: str | None = None
    group: str | None = None
    constraints: list[str] = field(default_factory=list)
    coverage: list[str] = field(default_factory=list)
    wavedrom_blocks: list[WavedromBlock] = field(default_factory=list)
    mermaid_blocks: list[MermaidBlock] = field(default_factory=list)
    code_blocks: list[CodeBlock] = field(default_factory=list)
    custom_tags: dict[str, list[str]] = field(default_factory=dict)
    raw_text: str = ""


# Known tags that take specific processing (not custom).
_KNOWN_TAGS: frozenset[str] = frozenset(
    {
        "brief",
        "param",
        "port",
        "signal",
        "return",
        "returns",
        "see",
        "note",
        "warning",
        "deprecated",
        "since",
        "author",
        "version",
        "todo",
        "example",
        "file",
        "group",
        "endgroup",
        "constraint",
        "coverage",
        "wavedrom",
        "mermaid",
        "endmermaid",
        "code",
        "endcode",
        "verbatim",
        "endverbatim",
        "details",
    }
)


class DoxygenParser:
    """Parses Doxygen-formatted SystemVerilog documentation comments.

    Supports both ``@`` and ``\\`` tag prefixes. Handles multi-line continuation,
    embedded diagram blocks, and custom user-defined tags.

    Args:
        config: The comments configuration controlling tag prefix, auto-brief,
            and custom tag definitions.
    """

    def __init__(self, config: CommentsConfig) -> None:
        self.tag_prefix: str = config.tag_prefix
        self.auto_brief: bool = config.auto_brief
        self.custom_tag_names: set[str] = {t.name for t in config.custom_tags}
        self._tag_pattern: re.Pattern[str] = self._build_tag_pattern()

    def parse(self, raw_comment: str) -> DocComment:
        """Parse a raw comment string into a structured DocComment.

        Processing pipeline:
            1. Normalize line endings and strip comment markers.
            2. Extract @wavedrom blocks (JSON with brace matching).
            3. Extract @mermaid/@endmermaid blocks.
            4. Extract @code/@endcode blocks.
            5. Extract @verbatim/@endverbatim blocks.
            6. Split remaining text into tag sections.
            7. Parse each tag and its content.
            8. If auto_brief and no @brief: extract first sentence.
            9. Everything between brief and first tag becomes description.

        Args:
            raw_comment: Comment text with markers already stripped.

        Returns:
            Fully parsed DocComment.
        """
        from veriscribe.comments.mermaid_extractor import MermaidExtractor
        from veriscribe.comments.wavedrom_extractor import WavedromExtractor

        doc = DocComment(raw_text=raw_comment)
        text = self._normalize(raw_comment)

        # Extract embedded blocks before tag parsing
        text, doc.wavedrom_blocks = WavedromExtractor(self.tag_prefix).extract(text)
        text, doc.mermaid_blocks = MermaidExtractor(self.tag_prefix).extract(text)
        text, doc.code_blocks = self._extract_code_blocks(text)
        text = self._extract_verbatim_blocks(text)

        # Split into tag sections
        sections = self._split_into_tag_sections(text)

        # Collect pre-tag text (description body before any tags)
        pre_tag_text: list[str] = []
        tag_sections: list[tuple[str, str, str]] = []
        for tag_name, tag_arg, tag_body in sections:
            if tag_name == "":
                pre_tag_text.append(tag_body)
            else:
                tag_sections.append((tag_name, tag_arg, tag_body))

        # Process tags
        for tag_name, tag_arg, tag_body in tag_sections:
            self._process_tag(doc, tag_name, tag_arg, tag_body)

        # Handle brief and description from pre-tag text
        full_pre = "\n".join(pre_tag_text).strip()
        if full_pre:
            if doc.brief:
                # @brief was set explicitly; pre-tag text is description
                doc.description = (
                    (doc.description + "\n\n" + full_pre).strip() if doc.description else full_pre
                )
            else:
                # Extract brief from pre-tag text
                brief, remaining = self._extract_brief(full_pre)
                doc.brief = brief
                if remaining.strip():
                    doc.description = (
                        (doc.description + "\n\n" + remaining.strip()).strip()
                        if doc.description
                        else remaining.strip()
                    )

        return doc

    def _normalize(self, raw: str) -> str:
        """Normalize line endings and strip comment markers.

        Args:
            raw: Raw comment text.

        Returns:
            Cleaned text with markers removed.
        """
        # Normalize line endings
        text = raw.replace("\r\n", "\n").replace("\r", "\n")
        lines = text.split("\n")
        cleaned: list[str] = []

        for line in lines:
            stripped = line.strip()
            # Strip /// or //!
            if stripped.startswith("///"):
                cleaned.append(stripped[3:].lstrip(" ") if len(stripped) > 3 else "")
            elif stripped.startswith("//!<"):
                cleaned.append(stripped[4:].lstrip(" ") if len(stripped) > 4 else "")
            elif stripped.startswith("//!"):
                cleaned.append(stripped[3:].lstrip(" ") if len(stripped) > 3 else "")
            elif stripped.startswith("/**") and stripped.endswith("*/"):
                # Single-line block comment
                inner = stripped[3:-2].strip()
                # Strip leading * if present
                if inner.startswith("*"):
                    inner = inner[1:].lstrip(" ")
                cleaned.append(inner)
            elif stripped.startswith("/**"):
                inner = stripped[3:].strip()
                if inner.startswith("*"):
                    inner = inner[1:].lstrip(" ")
                cleaned.append(inner)
            elif stripped.endswith("*/"):
                inner = stripped[:-2].strip()
                if inner.startswith("*"):
                    inner = inner[1:].lstrip(" ")
                if inner:
                    cleaned.append(inner)
            elif stripped.startswith("*"):
                cleaned.append(stripped[1:].lstrip(" ") if len(stripped) > 1 else "")
            else:
                cleaned.append(line.rstrip())

        return "\n".join(cleaned)

    def _build_tag_pattern(self) -> re.Pattern[str]:
        """Build regex matching any known tag.

        Returns:
            Compiled regex pattern for tag detection.
        """
        prefix = re.escape(self.tag_prefix)
        all_tags = sorted(_KNOWN_TAGS | self.custom_tag_names, key=len, reverse=True)
        tag_alts = "|".join(re.escape(t) for t in all_tags)
        # Match tag with optional bracket argument (like @param[in])
        pattern = rf"(?:^|\s){prefix}({tag_alts})(\[[^\]]*\])?"
        return re.compile(pattern, re.MULTILINE)

    def _extract_code_blocks(self, text: str) -> tuple[str, list[CodeBlock]]:
        """Extract @code{.lang} ... @endcode blocks.

        Args:
            text: Input text.

        Returns:
            Tuple of (modified text with blocks removed, list of CodeBlock).
        """
        prefix = re.escape(self.tag_prefix)
        pattern = re.compile(
            rf"{prefix}code(?:\{{\.(\w+)\}})?\s*\n(.*?){prefix}endcode",
            re.DOTALL,
        )
        blocks: list[CodeBlock] = []
        for match in pattern.finditer(text):
            lang = match.group(1) or ""
            content = match.group(2).rstrip("\n")
            blocks.append(CodeBlock(language=lang, content=content))
        text = pattern.sub("", text)
        return text, blocks

    def _extract_verbatim_blocks(self, text: str) -> str:
        """Extract @verbatim ... @endverbatim and preserve content literally.

        Args:
            text: Input text.

        Returns:
            Text with verbatim markers stripped but content preserved.
        """
        prefix = re.escape(self.tag_prefix)
        pattern = re.compile(
            rf"{prefix}verbatim\s*\n(.*?){prefix}endverbatim",
            re.DOTALL,
        )
        text = pattern.sub(r"\1", text)
        return text

    def _extract_brief(self, text: str) -> tuple[str, str]:
        """Extract brief description from text.

        If auto_brief is enabled and no explicit @brief tag is found, the first
        sentence (up to first period followed by whitespace, newline, or end of
        text) is used as brief.

        Args:
            text: Input text (already tag-free).

        Returns:
            Tuple of (brief, remaining_text).
        """
        if not self.auto_brief:
            return "", text

        # Find first sentence: period followed by whitespace or end
        # But skip periods inside backtick spans or URLs
        in_backtick = False
        for i, ch in enumerate(text):
            if ch == "`":
                in_backtick = not in_backtick
            elif ch == "." and not in_backtick:
                # Check if followed by whitespace, newline, or end
                if i + 1 >= len(text):
                    return text[: i + 1].strip(), ""
                next_ch = text[i + 1]
                if next_ch in (" ", "\t", "\n"):
                    brief = text[: i + 1].strip()
                    remaining = text[i + 2 :].strip()
                    return brief, remaining
        # No period found: entire text is brief
        return text.strip(), ""

    def _split_into_tag_sections(self, text: str) -> list[tuple[str, str, str]]:
        """Split text into (tag_name, tag_arg, tag_body) tuples.

        A tag section starts at a tag marker and continues until the next tag
        or end of text. Continuation lines (indented or without a tag) are part
        of the previous tag's body.

        Text before any tag returns as tag_name="" sections.

        Args:
            text: Normalized comment text.

        Returns:
            List of (tag_name, tag_arg, tag_body) tuples.
        """
        prefix = re.escape(self.tag_prefix)
        all_tags = sorted(_KNOWN_TAGS | self.custom_tag_names, key=len, reverse=True)
        tag_alts = "|".join(re.escape(t) for t in all_tags)
        # Match tag at start of line or after whitespace
        tag_re = re.compile(
            rf"^{prefix}({tag_alts})(\[[^\]]*\])?\s*(.*)",
            re.MULTILINE,
        )

        sections: list[tuple[str, str, str]] = []

        matches = list(tag_re.finditer(text))
        if not matches:
            # No tags at all
            return [("", "", text)]

        # Text before first tag
        before_first = text[: matches[0].start()].strip()
        if before_first:
            sections.append(("", "", before_first))

        for idx, match in enumerate(matches):
            tag_name = match.group(1)
            tag_bracket = match.group(2) or ""
            first_line_rest = match.group(3)

            # Find body: everything from after this match to next tag or end
            body_start = match.end()
            body_end = matches[idx + 1].start() if idx + 1 < len(matches) else len(text)

            continuation = text[body_start:body_end].rstrip()

            # Build full body
            if first_line_rest and continuation:
                full_body = first_line_rest + "\n" + continuation
            elif first_line_rest:
                full_body = first_line_rest
            else:
                full_body = continuation.lstrip("\n")

            full_body = full_body.rstrip()

            # Parse arg from first_line_rest for tags that take names
            tag_arg = ""
            if tag_name in ("param", "port", "signal"):
                # Arg is bracket + first word of body
                parts = full_body.split(None, 1)
                if parts:
                    tag_arg = tag_bracket + parts[0] if tag_bracket else parts[0]
                    full_body = parts[1] if len(parts) > 1 else ""
                elif tag_bracket:
                    tag_arg = tag_bracket
            elif tag_bracket:
                tag_arg = tag_bracket

            sections.append((tag_name, tag_arg, full_body.strip()))

        return sections

    def _process_tag(self, doc: DocComment, tag_name: str, tag_arg: str, tag_body: str) -> None:
        """Process a single parsed tag and update the DocComment.

        Args:
            doc: DocComment being built.
            tag_name: Tag name (e.g. ``"param"``, ``"brief"``).
            tag_arg: Tag argument (e.g. parameter name with optional brackets).
            tag_body: Tag body text.
        """
        if tag_name == "brief":
            # Split brief body: first paragraph is brief, rest is description
            parts = re.split(r"\n\s*\n", tag_body, maxsplit=1)
            brief_text = parts[0].strip()
            if doc.brief:
                doc.brief += " " + brief_text
            else:
                doc.brief = brief_text
            if len(parts) > 1 and parts[1].strip():
                extra_desc = parts[1].strip()
                if doc.description:
                    doc.description += "\n\n" + extra_desc
                else:
                    doc.description = extra_desc

        elif tag_name == "details":
            if doc.description:
                doc.description += "\n\n" + tag_body
            else:
                doc.description = tag_body

        elif tag_name == "param":
            doc.params.append(self._parse_param_tag(tag_arg, tag_body))

        elif tag_name == "port":
            doc.ports.append(self._parse_port_tag(tag_arg, tag_body))

        elif tag_name == "signal":
            doc.signals.append(SignalTagDoc(name=tag_arg, description=tag_body))

        elif tag_name in ("return", "returns"):
            doc.returns = self._parse_return_tag(tag_body)

        elif tag_name == "see":
            ref = (tag_arg + " " + tag_body).strip() if tag_arg else tag_body.strip()
            if ref:
                doc.see_also.append(ref)

        elif tag_name == "note":
            doc.notes.append(tag_body)

        elif tag_name == "warning":
            doc.warnings.append(tag_body)

        elif tag_name == "deprecated":
            doc.deprecated = self._parse_deprecated_tag(tag_body)

        elif tag_name == "since":
            doc.since = tag_body.strip()

        elif tag_name == "author":
            doc.author = tag_body.strip()

        elif tag_name == "version":
            doc.version = tag_body.strip()

        elif tag_name == "todo":
            doc.todos.append(tag_body)

        elif tag_name == "example":
            doc.examples.append(tag_body)

        elif tag_name == "file":
            doc.file_doc = tag_body.strip() if tag_body.strip() else ""

        elif tag_name == "group":
            doc.group = tag_body.strip()

        elif tag_name == "endgroup":
            pass  # Handled by associator

        elif tag_name == "constraint":
            doc.constraints.append(tag_body)

        elif tag_name == "coverage":
            doc.coverage.append(tag_body)

        elif tag_name in (
            "wavedrom",
            "mermaid",
            "endmermaid",
            "code",
            "endcode",
            "verbatim",
            "endverbatim",
        ):
            pass  # Already extracted

        elif tag_name in self.custom_tag_names:
            doc.custom_tags.setdefault(tag_name, []).append(tag_body)

    def _parse_param_tag(self, arg: str, body: str) -> ParamDoc:
        """Parse @param[direction] name description.

        Args:
            arg: The argument string, e.g. ``"[in] clk"`` or ``"data"``.
            body: The description body.

        Returns:
            Parsed ParamDoc.
        """
        direction: str | None = None
        name = arg

        # Check for direction bracket
        bracket_match = re.match(r"\[(in|out|inout)\]\s*(.*)", arg)
        if bracket_match:
            direction = bracket_match.group(1)
            name = bracket_match.group(2)

        return ParamDoc(name=name.strip(), direction=direction, description=body.strip())

    def _parse_port_tag(self, arg: str, body: str) -> PortTagDoc:
        """Parse @port name description.

        Args:
            arg: Port name.
            body: Port description.

        Returns:
            Parsed PortTagDoc.
        """
        return PortTagDoc(name=arg.strip(), description=body.strip())

    def _parse_return_tag(self, body: str) -> ReturnDoc:
        """Parse @return {type} description.

        Args:
            body: The return tag body.

        Returns:
            Parsed ReturnDoc.
        """
        type_hint: str | None = None
        desc = body.strip()

        # Check for {type} at start
        type_match = re.match(r"\{(\w+)\}\s*(.*)", desc, re.DOTALL)
        if type_match:
            type_hint = type_match.group(1)
            desc = type_match.group(2).strip()

        return ReturnDoc(type_hint=type_hint, description=desc)

    def _parse_deprecated_tag(self, body: str) -> DeprecatedInfo:
        """Parse @deprecated message.

        Args:
            body: The deprecated tag body.

        Returns:
            Parsed DeprecatedInfo.
        """
        info = DeprecatedInfo(message=body.strip())

        # Try to extract "since X.Y" pattern
        since_match = re.search(r"\bsince\s+([\d.]+\S*)", body, re.IGNORECASE)
        if since_match:
            info.since = since_match.group(1)

        # Try to extract "use X instead" pattern
        repl_match = re.search(r"\buse\s+(\S+)\s+instead\b", body, re.IGNORECASE)
        if repl_match:
            info.replacement = repl_match.group(1)

        return info
