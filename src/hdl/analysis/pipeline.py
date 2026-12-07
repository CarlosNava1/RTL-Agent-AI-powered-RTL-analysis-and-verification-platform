from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping, Sequence

from src.hdl.models.design import RTLDesign
from src.hdl.parser.verilator.frontend import VerilatorFrontend
from src.hdl.analysis.hierarchy import HierarchyAnalyzer
from src.hdl.analysis.signal_dependencies import SignalDependencyAnalyzer
from src.hdl.analysis.hierarchical_signals import (
    HierarchicalSignalAnalyzer,
)


class RTLAnalysisPipelineError(Exception):
    """Raised when the structural analysis pipeline cannot run."""


class RTLAnalysisPipeline:
    """
    Coordinates RTL parsing and structural analysis.

    The pipeline is independent of LLM providers and LangGraph.
    It produces deterministic structural analysis results from
    the frontend and analyzers.
    """

    SUPPORTED_LANGUAGES = {
        "verilog",
        "systemverilog",
    }

    def __init__(
        self,
        frontend: VerilatorFrontend | None = None,
        hierarchy_analyzer: HierarchyAnalyzer | None = None,
        dependency_analyzer: SignalDependencyAnalyzer | None = None,
        hierarchical_signal_analyzer: (
            HierarchicalSignalAnalyzer | None
        ) = None,
    ) -> None:
        self.frontend = frontend or VerilatorFrontend()

        self.hierarchy_analyzer = (
            hierarchy_analyzer or HierarchyAnalyzer()
        )

        self.dependency_analyzer = (
            dependency_analyzer or SignalDependencyAnalyzer()
        )

        self.hierarchical_signal_analyzer = (
            hierarchical_signal_analyzer
            or HierarchicalSignalAnalyzer()
        )

    def analyze(
        self,
        rtl_code: str | None = None,
        *,
        source_files: Sequence[str | Path] | None = None,
        top_module: str | None = None,
        source_file: str = "design.sv",
        language: str = "systemverilog",
        include_dirs: Sequence[str | Path] | None = None,
        defines: Mapping[str, str | int | None] | None = None,
        timeout: float | None = None,
    ) -> dict[str, Any]:
        """
        Parse and analyze an RTL design.

        Either rtl_code or source_files must be provided.
        """

        if source_files:
            design = self.frontend.parse_files(
                source_files=source_files,
                top_module=top_module,
                include_dirs=include_dirs,
                defines=defines,
                timeout=timeout,
            )

        else:
            if not rtl_code or not rtl_code.strip():
                raise RTLAnalysisPipelineError(
                    "No RTL source code or source files provided."
                )

            if language not in self.SUPPORTED_LANGUAGES:
                raise RTLAnalysisPipelineError(
                    f"Unsupported language for Verilator frontend: "
                    f"{language}"
                )

            design = self.frontend.parse(
                rtl_code=rtl_code,
                top_module=top_module,
                source_file=source_file,
                language=language,
                timeout=timeout,
            )

        return self.analyze_design(design)

    def analyze_design(
        self,
        design: RTLDesign,
    ) -> dict[str, Any]:
        """Run all structural analyzers on an existing RTLDesign."""

        if not isinstance(design, RTLDesign):
            raise RTLAnalysisPipelineError(
                "design must be an RTLDesign instance."
            )

        hierarchy_report = self.hierarchy_analyzer.analyze(design)

        dependency_report = self.dependency_analyzer.analyze(design)

        hierarchical_report = (
            self.hierarchical_signal_analyzer.analyze(design)
        )

        design_data = design.model_dump(mode="json")

        hierarchy_data = hierarchy_report.model_dump(mode="json")

        dependency_data = dependency_report.model_dump(mode="json")

        hierarchical_data = (
            hierarchical_report.model_dump(mode="json")
        )

        all_issues = []

        for issue in hierarchy_data.get("issues", []):
            all_issues.append({
                "analyzer": "hierarchy",
                **issue,
            })

        for issue in dependency_data.get("issues", []):
            all_issues.append({
                "analyzer": "signal_dependencies",
                **issue,
            })

        for issue in hierarchical_data.get("issues", []):
            all_issues.append({
                "analyzer": "hierarchical_signals",
                **issue,
            })

        error_count = sum(
            issue.get("severity") == "error"
            for issue in all_issues
        )

        warning_count = sum(
            issue.get("severity") == "warning"
            for issue in all_issues
        )

        if error_count:
            status = "completed_with_errors"
        elif warning_count:
            status = "completed_with_warnings"
        else:
            status = "completed"

        summary = {
            "status": status,
            "hdl": design.hdl,
            "top_module": design.top_module,
            "module_count": len(design.modules),
            "modules": [
                module.name for module in design.modules
            ],
            "hierarchy": {
                "valid": hierarchy_report.is_valid,
                "instance_count": hierarchy_report.instance_count,
                "reachable_modules": (
                    hierarchy_report.reachable_modules
                ),
                "unreachable_modules": (
                    hierarchy_report.unreachable_modules
                ),
            },
            "signal_dependencies": {
                "signal_count": dependency_report.signal_count,
                "dependency_count": (
                    dependency_report.dependency_count
                ),
                "unused_signals": (
                    dependency_report.unused_signals
                ),
                "unread_signals": (
                    dependency_report.unread_signals
                ),
                "multiple_driver_signals": (
                    dependency_report.multiple_driver_signals
                ),
            },
            "hierarchical_signals": {
                "signal_count": hierarchical_report.signal_count,
                "dependency_count": (
                    hierarchical_report.dependency_count
                ),
                "port_connection_count": (
                    hierarchical_report.port_connection_count
                ),
                "module_occurrence_count": (
                    hierarchical_report.module_occurrence_count
                ),
                "hierarchy_valid": (
                    hierarchical_report.hierarchy_valid
                ),
            },
            "issue_count": len(all_issues),
            "error_count": error_count,
            "warning_count": warning_count,
        }

        # Compact context for downstream LLM agents.
        llm_context = {
            "design": {
                "hdl": design.hdl,
                "top_module": design.top_module,
                "modules": [
                    {
                        "name": module.name,
                        "ports": [
                            {
                                "name": port.name,
                                "direction": port.direction,
                                "width": port.width,
                                "width_expression": (
                                    port.width_expression
                                ),
                            }
                            for port in module.ports
                        ],
                        "instances": [
                            {
                                "name": instance.instance_name,
                                "module_type": instance.module_type,
                                "connections": (
                                    instance.port_connections
                                ),
                            }
                            for instance in module.instances
                        ],
                    }
                    for module in design.modules
                ],
            },
            "summary": summary,
            "issues": all_issues[:100],
            "uncertainties": design.uncertainties,
        }

        return {
            "status": status,
            "design": design_data,
            "hierarchy": hierarchy_data,
            "signal_dependencies": dependency_data,
            "hierarchical_signals": hierarchical_data,
            "issues": all_issues,
            "summary": summary,
            "llm_context": llm_context,
            "metadata": {
                "frontend": design.metadata,
                "schema_version": design.schema_version,
            },
        }
