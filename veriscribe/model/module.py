"""Module-related entity models for VeriScribe.

Covers ``module``, ``port``, ``parameter``, ``instance``, ``signal``,
``always_block``, ``generate_block``, and ``clocking_block`` constructs.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from veriscribe.model.assertion import AssertionDoc
from veriscribe.model.base import DocumentedEntity, EntityKind
from veriscribe.model.function import FunctionDoc, TaskDoc
from veriscribe.model.typedef import EnumDoc, TypedefDoc

# Clock/reset name patterns for heuristic detection
_CLOCK_PATTERN = re.compile(r"(?i)(^clk|clock|_clk$|_clock$)")
_RESET_PATTERN = re.compile(r"(?i)(^rst|reset|_rst$|_reset$|_rst_n$)")


@dataclass
class PortDoc(DocumentedEntity):
    """Documentation for a module or interface port.

    Attributes:
        direction: Port direction (``"input"``, ``"output"``, ``"inout"``, ``"ref"``).
        type_str: Full type string (e.g. ``"logic [31:0]"``).
        width: Bit width if determinable, else None.
        is_array: Whether the port is an array.
        dimensions: Dimension string (e.g. ``"[3:0][7:0]"``).
        is_interface_port: Whether this is an interface port.
        interface_name: Name of the interface type, if applicable.
        modport_name: Name of the modport, if applicable.
        is_clock: Heuristic flag: name matches clock patterns.
        is_reset: Heuristic flag: name matches reset patterns.
    """

    direction: str = ""
    type_str: str = ""
    width: int | None = None
    is_array: bool = False
    dimensions: str = ""
    is_interface_port: bool = False
    interface_name: str | None = None
    modport_name: str | None = None
    is_clock: bool = False
    is_reset: bool = False

    def __post_init__(self) -> None:
        """Ensure kind is PORT and apply clock/reset heuristics."""
        if self.kind != EntityKind.PORT:
            object.__setattr__(self, "kind", EntityKind.PORT)
        detect_clock_reset(self)


@dataclass
class ParameterDoc(DocumentedEntity):
    """Documentation for a parameter or localparam.

    Attributes:
        type_str: The parameter type.
        default_value: Default value expression.
        is_local: Whether this is a localparam.
        is_type_param: Whether this is a type parameter.
    """

    type_str: str = ""
    default_value: str | None = None
    is_local: bool = False
    is_type_param: bool = False

    def __post_init__(self) -> None:
        """Ensure kind is set correctly."""
        if self.kind != EntityKind.PARAMETER:
            object.__setattr__(self, "kind", EntityKind.PARAMETER)


@dataclass
class InstanceDoc(DocumentedEntity):
    """Documentation for a module or interface instantiation.

    Attributes:
        module_name: Name of the instantiated module/interface.
        connections: Port connection mappings.
        parameter_overrides: Parameter override mappings.
    """

    module_name: str = ""
    connections: list[dict[str, Any]] = field(default_factory=list)
    parameter_overrides: list[dict[str, Any]] = field(default_factory=list)

    def __post_init__(self) -> None:
        """Ensure kind is set correctly."""
        if self.kind != EntityKind.INSTANCE:
            object.__setattr__(self, "kind", EntityKind.INSTANCE)


@dataclass
class SignalDoc(DocumentedEntity):
    """Documentation for a net or variable declaration.

    Attributes:
        type_str: The signal type string.
        width: Bit width if determinable, else None.
        dimensions: Dimension string.
        net_type: Net type keyword (``"wire"``, ``"reg"``, ``"logic"``, etc.).
        is_const: Whether declared as const.
    """

    type_str: str = ""
    width: int | None = None
    dimensions: str = ""
    net_type: str | None = None
    is_const: bool = False


@dataclass
class AlwaysBlockDoc(DocumentedEntity):
    """Documentation for an always block.

    Attributes:
        always_type: The always keyword variant.
        sensitivity: Sensitivity list expression.
    """

    always_type: str = ""
    sensitivity: str | None = None

    def __post_init__(self) -> None:
        """Ensure kind is set correctly."""
        if self.kind != EntityKind.ALWAYS_BLOCK:
            object.__setattr__(self, "kind", EntityKind.ALWAYS_BLOCK)


@dataclass
class GenerateBlockDoc(DocumentedEntity):
    """Documentation for a generate block.

    Attributes:
        generate_type: The generate construct type (``"for"``, ``"if"``, ``"case"``).
        condition: The generate condition expression.
    """

    generate_type: str = ""
    condition: str = ""

    def __post_init__(self) -> None:
        """Ensure kind is set correctly."""
        if self.kind != EntityKind.GENERATE_BLOCK:
            object.__setattr__(self, "kind", EntityKind.GENERATE_BLOCK)


@dataclass
class ClockingBlockDoc(DocumentedEntity):
    """Documentation for a clocking block.

    Attributes:
        clock_event: The clock event expression.
    """

    clock_event: str = ""

    def __post_init__(self) -> None:
        """Ensure kind is set correctly."""
        if self.kind != EntityKind.CLOCKING_BLOCK:
            object.__setattr__(self, "kind", EntityKind.CLOCKING_BLOCK)


@dataclass
class ModuleDoc(DocumentedEntity):
    """Complete documentation for a SystemVerilog module.

    Aggregates all child entities: ports, parameters, instances, signals,
    always blocks, generate blocks, functions, tasks, typedefs, enums,
    assertions, and clocking blocks.

    Attributes:
        ports: Port declarations.
        parameters: Parameter declarations.
        localparams: Local parameter declarations.
        instances: Module/interface instantiations.
        nets: Net declarations.
        variables: Variable declarations.
        typedefs: Typedef declarations.
        enums: Enum type declarations.
        functions: Function declarations.
        tasks: Task declarations.
        always_blocks: Always block declarations.
        generate_blocks: Generate block declarations.
        assertions: Assertion declarations.
        clocking_blocks: Clocking block declarations.
        pinout_svg: Generated pinout diagram SVG, if any.
    """

    ports: list[PortDoc] = field(default_factory=list)
    parameters: list[ParameterDoc] = field(default_factory=list)
    localparams: list[ParameterDoc] = field(default_factory=list)
    instances: list[InstanceDoc] = field(default_factory=list)
    nets: list[SignalDoc] = field(default_factory=list)
    variables: list[SignalDoc] = field(default_factory=list)
    typedefs: list[TypedefDoc] = field(default_factory=list)
    enums: list[EnumDoc] = field(default_factory=list)
    functions: list[FunctionDoc] = field(default_factory=list)
    tasks: list[TaskDoc] = field(default_factory=list)
    always_blocks: list[AlwaysBlockDoc] = field(default_factory=list)
    generate_blocks: list[GenerateBlockDoc] = field(default_factory=list)
    assertions: list[AssertionDoc] = field(default_factory=list)
    clocking_blocks: list[ClockingBlockDoc] = field(default_factory=list)
    pinout_svg: str | None = field(default=None, repr=False)

    def __post_init__(self) -> None:
        """Ensure kind is set correctly."""
        if self.kind != EntityKind.MODULE:
            object.__setattr__(self, "kind", EntityKind.MODULE)


def detect_clock_reset(port: PortDoc) -> None:
    """Heuristically detect clock and reset ports by name pattern.

    Sets ``port.is_clock`` and ``port.is_reset`` based on common naming
    conventions (e.g. names containing ``clk``, ``clock``, ``rst``, ``reset``).

    Args:
        port: The port to classify.
    """
    if _CLOCK_PATTERN.search(port.name):
        port.is_clock = True
    if _RESET_PATTERN.search(port.name):
        port.is_reset = True
