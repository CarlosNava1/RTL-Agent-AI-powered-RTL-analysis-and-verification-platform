from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


HDL = Literal[
    "systemverilog",
    "verilog",
    "vhdl",
    "unknown",
]

PortDirection = Literal[
    "input",
    "output",
    "inout",
    "unknown",
]

ClockEdge = Literal[
    "posedge",
    "negedge",
    "unknown",
]

ResetPolarity = Literal[
    "active_high",
    "active_low",
    "unknown",
]

ResetType = Literal[
    "synchronous",
    "asynchronous",
    "unknown",
]


class DesignElement(BaseModel):
    model_config = ConfigDict(extra="forbid")


class PortSpec(DesignElement):
    name: str
    direction: PortDirection = "unknown"

    width: int | None = Field(default=None, ge=1)
    width_expression: str | None = None

    data_type: str | None = None
    signed: bool | None = None


class SignalSpec(DesignElement):
    name: str

    width: int | None = Field(default=None, ge=1)
    width_expression: str | None = None

    data_type: str | None = None
    signed: bool | None = None

    is_register: bool | None = None


class ParameterSpec(DesignElement):
    name: str
    value: str | None = None
    data_type: str | None = None


class ClockDomainSpec(DesignElement):
    name: str
    clock_signal: str

    edge: ClockEdge = "unknown"

    frequency_hz: float | None = Field(
        default=None,
        gt=0,
    )


class ResetSpec(DesignElement):
    signal: str

    reset_type: ResetType = "unknown"
    polarity: ResetPolarity = "unknown"

    associated_clock: str | None = None


class RTLBlockSpec(DesignElement):
    name: str | None = None

    kind: Literal[
        "sequential",
        "combinational",
        "continuous",
        "unknown",
    ] = "unknown"

    sensitivity_list: list[str] = Field(
        default_factory=list
    )

    reads: list[str] = Field(
        default_factory=list
    )

    writes: list[str] = Field(
        default_factory=list
    )


class DesignSpec(DesignElement):
    """
    Language-independent representation of an RTL design.

    This model describes what has been identified from the RTL.
    It must not contain assumptions that are not supported
    by the source or analysis evidence.
    """

    schema_version: str = "1.0"

    top_module: str
    hdl: HDL = "unknown"

    modules: list[str] = Field(
        default_factory=list
    )

    ports: list[PortSpec] = Field(
        default_factory=list
    )

    internal_signals: list[SignalSpec] = Field(
        default_factory=list
    )

    parameters: list[ParameterSpec] = Field(
        default_factory=list
    )

    clock_domains: list[ClockDomainSpec] = Field(
        default_factory=list
    )

    resets: list[ResetSpec] = Field(
        default_factory=list
    )

    blocks: list[RTLBlockSpec] = Field(
        default_factory=list
    )

    # Classification
    design_type: str = "unknown"

    features: list[str] = Field(
        default_factory=list
    )

    # Analysis confidence and missing information
    confidence: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
    )

    uncertainties: list[str] = Field(
        default_factory=list
    )

    # Additional extensible metadata
    metadata: dict[str, Any] = Field(
        default_factory=dict
    )

    def to_dict(self) -> dict:
        return self.model_dump(mode="json")

    @classmethod
    def from_dict(cls, data: dict) -> "DesignSpec":
        return cls.model_validate(data)
