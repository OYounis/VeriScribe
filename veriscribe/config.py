"""Pydantic v2 configuration models and YAML loader for VeriScribe."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ConfigDict, field_validator

_log = logging.getLogger("veriscribe.config")

# ---------------------------------------------------------------------------
# Sub-models
# ---------------------------------------------------------------------------


class ProjectConfig(BaseModel):
    """Project-level metadata such as name, version, and author."""

    model_config = ConfigDict(strict=True)

    name: str = "My Project"
    version: str = "0.0.0"
    description: str = ""
    author: str = ""
    logo: str | None = None

    @field_validator("logo")
    @classmethod
    def _validate_logo(cls, v: str | None) -> str | None:
        if v is not None and not Path(v).exists():
            _log.warning("Logo file does not exist: %s", v)
        return v


class InputConfig(BaseModel):
    """Configuration for source-file discovery."""

    model_config = ConfigDict(strict=True)

    sources: list[str] = ["**/*.sv", "**/*.svh"]
    exclude: list[str] = []
    include_paths: list[str] = []
    defines: dict[str, str | int | bool] = {}
    top_modules: list[str] = []
    file_encoding: str = "utf-8"


class OutputConfig(BaseModel):
    """Configuration for output directory and formats."""

    model_config = ConfigDict(strict=True)

    directory: str = "./docs/generated"
    formats: list[str] = ["html"]
    clean_before_build: bool = True

    @field_validator("formats")
    @classmethod
    def _validate_formats(cls, v: list[str]) -> list[str]:
        allowed = {"html", "pdf", "markdown"}
        for fmt in v:
            if fmt not in allowed:
                msg = f"Invalid output format {fmt!r}. Must be one of {sorted(allowed)}."
                raise ValueError(msg)
        return v


class HtmlConfig(BaseModel):
    """HTML renderer settings."""

    model_config = ConfigDict(strict=True)

    theme: str = "default"
    syntax_theme: str = "monokai"
    search: bool = True
    toc_depth: int = 3
    show_source_links: bool = True
    source_base_url: str | None = None
    custom_css: str | None = None
    custom_js: str | None = None
    favicon: str | None = None
    nav_order: list[str] = [
        "packages",
        "modules",
        "interfaces",
        "classes",
        "functions",
    ]
    show_undocumented: bool = False
    show_private: bool = False
    collapse_empty_sections: bool = True

    @field_validator("toc_depth")
    @classmethod
    def _validate_toc_depth(cls, v: int) -> int:
        if not 1 <= v <= 6:
            msg = f"toc_depth must be between 1 and 6, got {v}."
            raise ValueError(msg)
        return v


class PdfConfig(BaseModel):
    """PDF renderer settings."""

    model_config = ConfigDict(strict=True)

    paper_size: str = "A4"
    margin: str = "2cm"
    cover_page: bool = True
    header: str = "{project_name} -- {page_title}"
    footer: str = "Page {page_number} of {page_count}"
    toc: bool = True
    font_family: str = "Noto Sans"

    @field_validator("paper_size")
    @classmethod
    def _validate_paper_size(cls, v: str) -> str:
        allowed = {"A4", "letter"}
        if v not in allowed:
            msg = f"paper_size must be one of {sorted(allowed)}, got {v!r}."
            raise ValueError(msg)
        return v


class MarkdownConfig(BaseModel):
    """Markdown renderer settings."""

    model_config = ConfigDict(strict=True)

    flavor: str = "github"
    embed_diagrams: bool = True
    link_style: str = "relative"
    front_matter: bool = True

    @field_validator("flavor")
    @classmethod
    def _validate_flavor(cls, v: str) -> str:
        allowed = {"github", "gitlab", "standard"}
        if v not in allowed:
            msg = f"flavor must be one of {sorted(allowed)}, got {v!r}."
            raise ValueError(msg)
        return v

    @field_validator("link_style")
    @classmethod
    def _validate_link_style(cls, v: str) -> str:
        allowed = {"relative", "absolute"}
        if v not in allowed:
            msg = f"link_style must be one of {sorted(allowed)}, got {v!r}."
            raise ValueError(msg)
        return v


# -- Diagram sub-models -----------------------------------------------------


class PinoutStyleConfig(BaseModel):
    """Visual style for pinout diagrams."""

    model_config = ConfigDict(strict=True)

    input_color: str = "#4CAF50"
    output_color: str = "#F44336"
    inout_color: str = "#FF9800"
    clock_color: str = "#2196F3"
    reset_color: str = "#9C27B0"
    bus_style: str = "bold"
    show_widths: bool = True
    orientation: str = "LR"
    group_by_interface: bool = True
    font: str = "Courier New"
    rankdir: str = "LR"

    @field_validator("orientation", "rankdir")
    @classmethod
    def _validate_direction(cls, v: str) -> str:
        allowed = {"LR", "TB"}
        if v not in allowed:
            msg = f"Direction must be one of {sorted(allowed)}, got {v!r}."
            raise ValueError(msg)
        return v


class PinoutConfig(BaseModel):
    """Pinout diagram configuration."""

    model_config = ConfigDict(strict=True)

    enabled: bool = True
    engine: str = "graphviz"
    style: PinoutStyleConfig = PinoutStyleConfig()


class UmlConfig(BaseModel):
    """UML class-diagram configuration."""

    model_config = ConfigDict(strict=True)

    enabled: bool = True
    engine: str = "mermaid"
    show_methods: bool = True
    show_properties: bool = True
    show_constraints: bool = True
    show_covergroups: bool = False
    max_inheritance_depth: int = 10
    relationship_types: list[str] = ["inheritance", "composition", "dependency"]

    @field_validator("engine")
    @classmethod
    def _validate_engine(cls, v: str) -> str:
        allowed = {"mermaid", "graphviz"}
        if v not in allowed:
            msg = f"UML engine must be one of {sorted(allowed)}, got {v!r}."
            raise ValueError(msg)
        return v


class WavedromConfig(BaseModel):
    """WaveDrom timing-diagram configuration."""

    model_config = ConfigDict(strict=True)

    enabled: bool = True
    skin: str = "default"
    scale: float = 1.0


class MermaidConfig(BaseModel):
    """Mermaid diagram configuration."""

    model_config = ConfigDict(strict=True)

    enabled: bool = True
    theme: str = "default"


class DiagramsConfig(BaseModel):
    """Top-level container for all diagram settings."""

    model_config = ConfigDict(strict=True)

    pinout: PinoutConfig = PinoutConfig()
    uml: UmlConfig = UmlConfig()
    wavedrom: WavedromConfig = WavedromConfig()
    mermaid: MermaidConfig = MermaidConfig()


# -- Comment / Plugin / Logging sub-models ----------------------------------


class CustomTagConfig(BaseModel):
    """A user-defined documentation tag."""

    model_config = ConfigDict(strict=True)

    name: str
    display: str


class CommentsConfig(BaseModel):
    """Documentation-comment parsing settings."""

    model_config = ConfigDict(strict=True)

    style: str = "doxygen"
    tag_prefix: str = "@"
    auto_brief: bool = True
    warn_undocumented: bool = True
    warn_missing_param: bool = True
    custom_tags: list[CustomTagConfig] = []

    @field_validator("tag_prefix")
    @classmethod
    def _validate_tag_prefix(cls, v: str) -> str:
        allowed = {"@", "\\"}
        if v not in allowed:
            msg = f"tag_prefix must be one of {allowed!r}, got {v!r}."
            raise ValueError(msg)
        return v


class PluginsConfig(BaseModel):
    """Plugin loading configuration."""

    model_config = ConfigDict(strict=True)

    paths: list[str] = []
    enabled: list[str] = []


class LoggingConfig(BaseModel):
    """Logging configuration."""

    model_config = ConfigDict(strict=True)

    level: str = "info"
    file: str | None = None

    @field_validator("level")
    @classmethod
    def _validate_level(cls, v: str) -> str:
        allowed = {"debug", "info", "warning", "error"}
        if v.lower() not in allowed:
            msg = f"Logging level must be one of {sorted(allowed)}, got {v!r}."
            raise ValueError(msg)
        return v.lower()


# ---------------------------------------------------------------------------
# Root model
# ---------------------------------------------------------------------------


class VeriScribeConfig(BaseModel):
    """Root configuration model for VeriScribe.

    All fields carry sensible defaults so that a zero-config build is possible.
    """

    model_config = ConfigDict(strict=True)

    project: ProjectConfig = ProjectConfig()
    input: InputConfig = InputConfig()
    output: OutputConfig = OutputConfig()
    html: HtmlConfig = HtmlConfig()
    pdf: PdfConfig = PdfConfig()
    markdown: MarkdownConfig = MarkdownConfig()
    diagrams: DiagramsConfig = DiagramsConfig()
    comments: CommentsConfig = CommentsConfig()
    plugins: PluginsConfig = PluginsConfig()
    logging: LoggingConfig = LoggingConfig()


# ---------------------------------------------------------------------------
# Loader / Merge helpers
# ---------------------------------------------------------------------------


def load_config(path: Path) -> VeriScribeConfig:
    """Load a VeriScribe YAML configuration file.

    If the file does not exist a warning is logged and a default
    ``VeriScribeConfig`` is returned.

    Args:
        path: Path to the YAML configuration file.

    Returns:
        A validated ``VeriScribeConfig`` instance.

    Raises:
        yaml.YAMLError: If the YAML is malformed.
        pydantic.ValidationError: If the YAML content fails schema validation.
    """
    if not path.exists():
        _log.warning(
            "Configuration file %s not found. Using defaults.",
            path,
        )
        return VeriScribeConfig()

    raw_text = path.read_text(encoding="utf-8")
    data: dict[str, Any] = yaml.safe_load(raw_text) or {}
    return VeriScribeConfig.model_validate(data)


def merge_cli_overrides(config: VeriScribeConfig, **kwargs: Any) -> VeriScribeConfig:
    """Apply CLI flag overrides onto an existing configuration.

    Supported keyword arguments:
        output: Override ``config.output.directory``.
        formats: Override ``config.output.formats`` (comma-separated string).
        verbose: If truthy, set ``config.logging.level`` to ``"debug"``.
        jobs: Store on config as a transient attribute (used by the engine).

    Args:
        config: The base configuration.
        **kwargs: CLI flags to merge.

    Returns:
        A new ``VeriScribeConfig`` with overrides applied.
    """
    data = config.model_dump()

    if "output" in kwargs and kwargs["output"] is not None:
        data["output"]["directory"] = str(kwargs["output"])

    if "formats" in kwargs and kwargs["formats"] is not None:
        fmt_str: str = kwargs["formats"]
        data["output"]["formats"] = [f.strip() for f in fmt_str.split(",")]

    if kwargs.get("verbose"):
        data["logging"]["level"] = "debug"

    return VeriScribeConfig.model_validate(data)
