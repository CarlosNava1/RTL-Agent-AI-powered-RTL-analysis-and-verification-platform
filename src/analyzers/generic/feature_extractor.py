
from __future__ import annotations

import re
from collections import Counter
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from src.hdl.models.design import RTLDesign, RTLModule, RTLProcess


class DesignFeatureReport(BaseModel):
    """Deterministic, language-independent features extracted from RTLDesign."""

    model_config = ConfigDict(extra="forbid")

    status: str
    hdl: str
    top_module: str | None = None
    top_module_found: bool | None = None

    features: dict[str, Any] = Field(default_factory=dict)
    modules: list[dict[str, Any]] = Field(default_factory=list)

    evidence: list[dict[str, Any]] = Field(default_factory=list)
    uncertainties: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)

    summary: str


class DesignFeatureExtractor:
    """
    Extracts structural and behavioral indicators from the canonical RTL IR.

    This component does not infer complete functional semantics.
    In particular, it does not claim that an event-sensitive signal
    is necessarily a clock or that a signal is necessarily a reset.
    """

    name = "design_feature_extractor"

    LIMITATIONS = [
        (
            "Features are extracted only from information represented "
            "in RTLDesign."
        ),
        (
            "Process read/write sets may be incomplete and do not "
            "represent complete behavioral semantics."
        ),
        (
            "Sensitivity-list entries are reported as event controls. "
            "They are not automatically classified as confirmed clocks."
        ),
        (
            "The current RTLProcess model does not represent conditional "
            "branches or reset assignments. Reset polarity, priority, "
            "and synchronous/asynchronous semantics cannot be proven "
            "from this model alone."
        ),
        (
            "No circuit function, protocol behavior, functional coverage, "
            "or correctness is inferred."
        ),
        (
            "Hierarchy information describes extracted module instances. "
            "It is not a fully elaborated parameter-specialized hierarchy."
        ),
    ]

    EDGE_PATTERNS = (
        (
            "posedge",
            re.compile(
                r"\bposedge\s+([A-Za-z_][A-Za-z0-9_$]*)",
                re.IGNORECASE,
            ),
        ),
        (
            "negedge",
            re.compile(
                r"\bnegedge\s+([A-Za-z_][A-Za-z0-9_$]*)",
                re.IGNORECASE,
            ),
        ),
        (
            "rising_edge",
            re.compile(
                r"\brising_edge\s*\(\s*([A-Za-z_][A-Za-z0-9_$]*)\s*\)",
                re.IGNORECASE,
            ),
        ),
        (
            "falling_edge",
            re.compile(
                r"\bfalling_edge\s*\(\s*([A-Za-z_][A-Za-z0-9_$]*)\s*\)",
                re.IGNORECASE,
            ),
        ),
    )

    def extract(self, design: RTLDesign) -> DesignFeatureReport:
        if not isinstance(design, RTLDesign):
            raise TypeError(
                "DesignFeatureExtractor requires an RTLDesign instance."
            )

        top = design.get_top_module()

        module_reports = [
            self._extract_module_features(module)
            for module in design.modules
        ]

        all_processes = [
            process
            for module in design.modules
            for process in module.processes
        ]

        process_counts = Counter(
            str(process.kind)
            for process in all_processes
        )

        all_instances = [
            instance
            for module in design.modules
            for instance in module.instances
        ]

        event_candidates = self._collect_edge_candidates(
            design.modules
        )

        top_ports = []

        if top is not None:
            top_ports = [
                {
                    "name": port.name,
                    "direction": port.direction,
                    "width": port.width,
                    "width_expression": port.width_expression,
                    "signed": port.signed,
                    "data_type": port.data_type,
                    "location": self._location_dict(port.location),
                }
                for port in top.ports
            ]

        features = {
            "module_count": len(design.modules),
            "instance_count": len(all_instances),
            "process_count": len(all_processes),
            "process_kind_counts": {
                "sequential": process_counts["sequential"],
                "combinational": process_counts["combinational"],
                "continuous": process_counts["continuous"],
                "initial": process_counts["initial"],
                "unknown": process_counts["unknown"],
            },
            "has_sequential_processes": (
                process_counts["sequential"] > 0
            ),
            "has_combinational_processes": (
                process_counts["combinational"] > 0
            ),
            "top_level_ports": top_ports,
            "edge_sensitive_signal_candidates": event_candidates,
            "reset_semantics": {
                "status": "not_represented_in_ir",
                "confirmed": False,
                "reason": (
                    "RTLProcess does not currently preserve conditional "
                    "branch expressions or reset assignment semantics."
                ),
            },
            "hierarchy": [
                {
                    "parent_module": module.name,
                    "instance_name": instance.instance_name,
                    "module_type": instance.module_type,
                    "port_connections": dict(
                        instance.port_connections
                    ),
                    "parameter_overrides": dict(
                        instance.parameter_overrides
                    ),
                    "location": self._location_dict(
                        instance.location
                    ),
                }
                for module in design.modules
                for instance in module.instances
            ],
        }

        uncertainties = list(design.uncertainties)

        if design.top_module is None:
            uncertainties.append(
                "The top module was not specified in RTLDesign."
            )
        elif top is None:
            uncertainties.append(
                f"Configured top module '{design.top_module}' "
                "was not found in RTLDesign."
            )

        if not design.modules:
            status = "insufficient"
            summary = (
                "Feature extraction could not proceed because "
                "RTLDesign contains no modules."
            )
        elif design.top_module is not None and top is None:
            status = "insufficient"
            summary = (
                "Features were extracted from available modules, "
                "but the configured top module was not found."
            )
        else:
            status = "completed"
            summary = (
                f"Extracted structural features from "
                f"{len(design.modules)} module(s), "
                f"{len(all_processes)} process(es), and "
                f"{len(all_instances)} instance(s)."
            )

        evidence = [
            item.model_dump(mode="json")
            for item in design.evidence
        ]

        evidence.extend(
            self._build_process_evidence(module, process)
            for module in design.modules
            for process in module.processes
        )

        return DesignFeatureReport(
            status=status,
            hdl=design.hdl,
            top_module=design.top_module,
            top_module_found=(
                None if design.top_module is None else top is not None
            ),
            features=features,
            modules=module_reports,
            evidence=evidence,
            uncertainties=list(dict.fromkeys(uncertainties)),
            limitations=list(self.LIMITATIONS),
            summary=summary,
        )

    def _extract_module_features(
        self,
        module: RTLModule,
    ) -> dict[str, Any]:
        process_counts = Counter(
            str(process.kind)
            for process in module.processes
        )

        return {
            "name": module.name,
            "language": module.language,
            "location": self._location_dict(module.location),
            "ports": [
                {
                    "name": port.name,
                    "direction": port.direction,
                    "width": port.width,
                    "width_expression": port.width_expression,
                    "signed": port.signed,
                    "data_type": port.data_type,
                    "location": self._location_dict(port.location),
                }
                for port in module.ports
            ],
            "signals": [
                {
                    "name": signal.name,
                    "kind": signal.kind,
                    "width": signal.width,
                    "width_expression": signal.width_expression,
                    "signed": signal.signed,
                    "data_type": signal.data_type,
                    "location": self._location_dict(signal.location),
                }
                for signal in module.signals
            ],
            "parameters": [
                {
                    "name": parameter.name,
                    "value_expression": parameter.value_expression,
                    "data_type": parameter.data_type,
                    "location": self._location_dict(parameter.location),
                }
                for parameter in module.parameters
            ],
            "instances": [
                {
                    "instance_name": instance.instance_name,
                    "module_type": instance.module_type,
                    "port_connections": dict(
                        instance.port_connections
                    ),
                    "parameter_overrides": dict(
                        instance.parameter_overrides
                    ),
                    "location": self._location_dict(
                        instance.location
                    ),
                }
                for instance in module.instances
            ],
            "process_summary": {
                "total": len(module.processes),
                "sequential": process_counts["sequential"],
                "combinational": process_counts["combinational"],
                "continuous": process_counts["continuous"],
                "initial": process_counts["initial"],
                "unknown": process_counts["unknown"],
            },
            "processes": [
                self._extract_process(process)
                for process in module.processes
            ],
        }

    def _extract_process(
        self,
        process: RTLProcess,
    ) -> dict[str, Any]:
        edge_events = []

        for sensitivity_item in process.sensitivity_list:
            for edge_name, pattern in self.EDGE_PATTERNS:
                match = pattern.search(sensitivity_item)

                if match:
                    edge_events.append({
                        "edge": edge_name,
                        "signal": match.group(1),
                        "raw_entry": sensitivity_item,
                    })

        return {
            "name": process.name,
            "kind": process.kind,
            "sensitivity_list": list(process.sensitivity_list),
            "reads": list(process.reads),
            "writes": list(process.writes),
            "edge_events": edge_events,
            "location": self._location_dict(process.location),
        }

    def _collect_edge_candidates(
        self,
        modules: list[RTLModule],
    ) -> list[dict[str, str]]:
        candidates = []

        for module in modules:
            for process in module.processes:
                for sensitivity_item in process.sensitivity_list:
                    for edge_name, pattern in self.EDGE_PATTERNS:
                        match = pattern.search(sensitivity_item)

                        if match:
                            candidate = {
                                "module": module.name,
                                "process": process.name or "unnamed",
                                "signal": match.group(1),
                                "edge": edge_name,
                                "raw_entry": sensitivity_item,
                            }

                            if candidate not in candidates:
                                candidates.append(candidate)

        return candidates

    def _build_process_evidence(
        self,
        module: RTLModule,
        process: RTLProcess,
    ) -> dict[str, Any]:
        location = self._location_dict(process.location)

        return {
            "subject": (
                f"{module.name}.{process.name or 'unnamed_process'}"
            ),
            "description": (
                f"Extracted process of kind '{process.kind}' with "
                f"{len(process.sensitivity_list)} sensitivity-list "
                f"entry/entries."
            ),
            "method": "static_analysis",
            "confidence": None,
            "location": location,
        }

    @staticmethod
    def _location_dict(location: Any) -> dict | None:
        if location is None:
            return None

        return location.model_dump(mode="json")
