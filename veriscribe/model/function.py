"""Function and task entity models for VeriScribe.

Covers ``function`` and ``task`` constructs, along with the shared
``ArgumentDoc`` for function/task arguments.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from veriscribe.model.base import DocumentedEntity, EntityKind, Visibility


@dataclass
class ArgumentDoc(DocumentedEntity):
    """Documentation for a function or task argument.

    Attributes:
        direction: Port direction (``"input"``, ``"output"``, ``"inout"``, ``"ref"``).
        type_str: Full type string (e.g. ``"logic [7:0]"``).
        default_value: Default value expression, if any.
    """

    direction: str = "input"
    type_str: str = ""
    default_value: str | None = None

    def __post_init__(self) -> None:
        """Ensure kind is set correctly."""
        if self.kind != EntityKind.ARGUMENT:
            object.__setattr__(self, "kind", EntityKind.ARGUMENT)


@dataclass
class FunctionDoc(DocumentedEntity):
    """Documentation for a SystemVerilog function.

    Attributes:
        arguments: The function arguments.
        return_type: Return type string, or None for void.
        is_virtual: Whether declared virtual.
        is_static: Whether declared static.
        is_pure: Whether declared pure virtual.
        is_extern: Whether declared extern.
        is_dpi: Whether this is a DPI-C import/export.
        visibility: Access visibility in a class context.
        lifetime: ``"automatic"`` or ``"static"``.
    """

    arguments: list[ArgumentDoc] = field(default_factory=list)
    return_type: str | None = None
    is_virtual: bool = False
    is_static: bool = False
    is_pure: bool = False
    is_extern: bool = False
    is_dpi: bool = False
    visibility: Visibility = Visibility.PUBLIC
    lifetime: str = "automatic"

    def __post_init__(self) -> None:
        """Ensure kind is set correctly."""
        if self.kind != EntityKind.FUNCTION:
            object.__setattr__(self, "kind", EntityKind.FUNCTION)


@dataclass
class TaskDoc(DocumentedEntity):
    """Documentation for a SystemVerilog task.

    Attributes:
        arguments: The task arguments.
        is_virtual: Whether declared virtual.
        is_static: Whether declared static.
        is_extern: Whether declared extern.
        visibility: Access visibility in a class context.
        lifetime: ``"automatic"`` or ``"static"``.
    """

    arguments: list[ArgumentDoc] = field(default_factory=list)
    is_virtual: bool = False
    is_static: bool = False
    is_extern: bool = False
    visibility: Visibility = Visibility.PUBLIC
    lifetime: str = "automatic"

    def __post_init__(self) -> None:
        """Ensure kind is set correctly."""
        if self.kind != EntityKind.TASK:
            object.__setattr__(self, "kind", EntityKind.TASK)
