
from collections import Counter
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from src.hdl.models.design import RTLDesign
from src.analyzers.generic.feature_extractor import (
    DesignFeatureExtractor,
)


class GenericAnalysisReport(BaseModel):
    """Language-independent structural inventory of an RTL design."""

    model_config = ConfigDict(extra="forbid")

    analyzer: Literal["generic_rtl_analyzer"] = "generic_rtl_analyzer"

    status: Literal["completed", "insufficient"]

    hdl: str
    top_module: str | None = None
    source_file: str | None = None
    top_module_found: bool | None = None

    inventory: dict[str, int] = Field(default_factory=dict)
    process_kinds: dict[str, int] = Field(default_factory=dict)

    modules: list[dict[str, Any]] = Field(default_factory=list)
    evidence: list[dict[str, Any]] = Field(default_factory=list)
    uncertainties: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)

    feature_extraction: dict[str, Any] = Field(default_factory=dict)

    summary: str


class GenericAnalyzer:
    """
    Generic structural analyzer operating directly on RTLDesign.

    It inventories facts already extracted by the HDL frontend.
    It does not classify circuit functionality or claim verification
    coverage.
    """

    name = "generic_rtl_analyzer"

    PROCESS_KINDS = (
        "sequential",
        "combinational",
        "continuous",
        "initial",
        "unknown",
    )

    PORT_DIRECTIONS = (
        "input",
        "output",
        "inout",
        "unknown",
    )

    LIMITATIONS = [
        (
            "The analyzer reports information present in RTLDesign; "
            "it does not independently parse or prove RTL semantics."
        ),
        (
            "Process read/write sets may be incomplete and must not "
            "be interpreted as complete behavioral dataflow."
        ),
        (
            "Sensitivity lists are structural evidence, not proof "
            "of complete timing or clock-domain behavior."
        ),
        (
            "Declaration counts are aggregated across modules; "
            "they are not flattened hierarchy occurrence counts."
        ),
        (
            "No circuit functionality, functional coverage, "
            "simulation coverage, or correctness is inferred."
        ),
    ]

    def analyze(self, design: RTLDesign) -> GenericAnalysisReport:
        if not isinstance(design, RTLDesign):
            raise TypeError(
                "GenericAnalyzer requires an RTLDesign instance."
            )

        modules = design.modules

        all_ports = [
            port
            for module in modules
            for port in module.ports
        ]

        all_signals = [
            signal
            for module in modules
            for signal in module.signals
        ]

        all_parameters = [
            parameter
            for module in modules
            for parameter in module.parameters
        ]

        all_instances = [
            instance
            for module in modules
            for instance in module.instances
        ]

        all_processes = [
            process
            for module in modules
            for process in module.processes
        ]

        port_directions = Counter(
            port.direction for port in all_ports
        )

        process_kinds = Counter(
            process.kind for process in all_processes
        )

        inventory = {
            "module_count": len(modules),
            "port_count": len(all_ports),
            "input_port_count": port_directions["input"],
            "output_port_count": port_directions["output"],
            "inout_port_count": port_directions["inout"],
            "unknown_direction_port_count": (
                port_directions["unknown"]
            ),
            "signal_count": len(all_signals),
            "parameter_count": len(all_parameters),
            "instance_count": len(all_instances),
            "process_count": len(all_processes),
        }

        normalized_process_kinds = {
            kind: process_kinds[kind]
            for kind in self.PROCESS_KINDS
        }

        top_module_found = None

        if design.top_module is not None:
            top_module_found = (
                design.get_top_module() is not None
            )

        uncertainties = list(design.uncertainties)

        if design.top_module is None:
            uncertainties.append(
                "The top module was not specified by the frontend."
            )
        elif not top_module_found:
            uncertainties.append(
                f"Top module '{design.top_module}' was not found "
                "among the extracted modules."
            )

        if not modules:
            status = "insufficient"
            summary = (
                "No RTL modules were available for generic "
                "structural analysis."
            )
        else:
            status = "completed"
            summary = (
                f"Generic structural inventory completed for "
                f"{len(modules)} module(s): "
                f"{len(all_ports)} port(s), "
                f"{len(all_signals)} signal declaration(s), "
                f"{len(all_instances)} instance(s), and "
                f"{len(all_processes)} process(es)."
            )

        feature_report = DesignFeatureExtractor().extract(design)

        return GenericAnalysisReport(
            status=status,
            hdl=design.hdl,
            top_module=design.top_module,
            source_file=design.source_file,
            top_module_found=top_module_found,
            inventory=inventory,
            process_kinds=normalized_process_kinds,
            modules=[
                module.model_dump(mode="json")
                for module in modules
            ],
            evidence=[
                item.model_dump(mode="json")
                for item in design.evidence
            ],
            uncertainties=list(dict.fromkeys(
                uncertainties + feature_report.uncertainties
            )),
            limitations=list(dict.fromkeys(
                self.LIMITATIONS + feature_report.limitations
            )),
            feature_extraction=feature_report.model_dump(
                mode="json"
            ),
            summary=summary,
        )
