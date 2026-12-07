from abc import ABC, abstractmethod
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from src.models.design_spec import DesignSpec


class ScenarioCoverage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    name: str

    covered: bool

    evidence: str

    method: Literal[
        "static_heuristic",
        "simulation",
        "formal",
        "unknown",
    ] = "unknown"


class AnalysisResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    design_type: str

    status: Literal[
        "complete",
        "partial",
        "insufficient",
        "not_supported",
        "error",
    ]

    coverage_type: Literal[
        "static_heuristic",
        "simulation",
        "formal",
        "mixed",
        "unknown",
    ] = "unknown"

    score: float | None = Field(
        default=None,
        ge=0.0,
        le=100.0,
    )

    covered_scenarios: int = Field(
        default=0,
        ge=0,
    )

    total_scenarios: int = Field(
        default=0,
        ge=0,
    )

    scenarios: list[ScenarioCoverage] = Field(
        default_factory=list
    )

    summary: str

    limitations: list[str] = Field(
        default_factory=list
    )


class BaseAnalyzer(ABC):
    """
    Common interface for all circuit-specific analyzers.
    """

    name: str = "base"
    supported_design_types: tuple[str, ...] = ()

    @abstractmethod
    def supports(self, design: DesignSpec) -> bool:
        """
        Determine whether this analyzer can analyze the design.
        """

    @abstractmethod
    def analyze(
        self,
        design: DesignSpec,
        rtl_code: str,
        testbench: str,
    ) -> AnalysisResult:
        """
        Perform design-specific verification analysis.
        """
