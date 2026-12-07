
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from src.hdl.models.source import Evidence, SourceLocation


HDLLanguage = Literal[
    "verilog",
    "systemverilog",
    "vhdl",
    "unknown",
]

PortDirection = Literal[
    "input",
    "output",
    "inout",
    "unknown",
]

SignalKind = Literal[
    "net",
    "variable",
    "constant",
    "unknown",
]

ProcessKind = Literal[
    "sequential",
    "combinational",
    "continuous",
    "initial",
    "unknown",
]


class RTLNode(BaseModel):
    model_config = ConfigDict(extra="forbid")


class RTLPort(RTLNode):
    name: str
    direction: PortDirection = "unknown"

    data_type: str | None = None

    width: int | None = Field(default=None, ge=1)
    width_expression: str | None = None

    signed: bool | None = None

    location: SourceLocation | None = None


class RTLSignal(RTLNode):
    name: str

    kind: SignalKind = "unknown"
    data_type: str | None = None

    width: int | None = Field(default=None, ge=1)
    width_expression: str | None = None

    signed: bool | None = None

    location: SourceLocation | None = None


class RTLParameter(RTLNode):
    name: str
    value_expression: str | None = None
    data_type: str | None = None

    location: SourceLocation | None = None


class RTLInstance(RTLNode):
    """
    An instance of another module or design unit.
    """

    instance_name: str
    module_type: str

    parameter_overrides: dict[str, str] = Field(
        default_factory=dict
    )

    port_connections: dict[str, str] = Field(
        default_factory=dict
    )

    location: SourceLocation | None = None


class RTLProcess(RTLNode):
    """
    A process, always block, or equivalent HDL construct.
    """

    name: str | None = None

    kind: ProcessKind = "unknown"

    sensitivity_list: list[str] = Field(
        default_factory=list
    )

    reads: list[str] = Field(
        default_factory=list
    )

    writes: list[str] = Field(
        default_factory=list
    )

    location: SourceLocation | None = None


class RTLModule(RTLNode):
    """
    Language-independent representation of a module,
    entity, architecture, or equivalent design unit.
    """

    name: str

    language: HDLLanguage = "unknown"

    ports: list[RTLPort] = Field(
        default_factory=list
    )

    signals: list[RTLSignal] = Field(
        default_factory=list
    )

    parameters: list[RTLParameter] = Field(
        default_factory=list
    )

    instances: list[RTLInstance] = Field(
        default_factory=list
    )

    processes: list[RTLProcess] = Field(
        default_factory=list
    )

    location: SourceLocation | None = None


class RTLDesign(RTLNode):
    """
    Unified intermediate representation of an RTL design.

    The model stores structural facts and source evidence.
    It does not assume a particular circuit function.
    """

    schema_version: str = "1.0"

    hdl: HDLLanguage = "unknown"

    top_module: str | None = None

    source_file: str | None = None

    modules: list[RTLModule] = Field(
        default_factory=list
    )

    evidence: list[Evidence] = Field(
        default_factory=list
    )

    uncertainties: list[str] = Field(
        default_factory=list
    )

    metadata: dict[str, Any] = Field(
        default_factory=dict
    )

    def to_dict(self) -> dict[str, Any]:
        return self.model_dump(mode="json")

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "RTLDesign":
        return cls.model_validate(data)

    def get_module(self, name: str) -> RTLModule | None:
        for module in self.modules:
            if module.name == name:
                return module

        return None

    def get_top_module(self) -> RTLModule | None:
        if self.top_module is None:
            return None

        return self.get_module(self.top_module)
