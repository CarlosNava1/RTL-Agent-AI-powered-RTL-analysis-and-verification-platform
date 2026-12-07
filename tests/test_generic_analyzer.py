
import pytest

from src.analyzers.generic import GenericAnalyzer
from src.hdl.models.design import (
    RTLDesign,
    RTLModule,
    RTLPort,
    RTLSignal,
    RTLParameter,
    RTLInstance,
    RTLProcess,
)
from src.hdl.models.source import Evidence, SourceLocation


def build_sample_design() -> RTLDesign:
    return RTLDesign(
        hdl="systemverilog",
        top_module="top",
        source_file="top.sv",
        modules=[
            RTLModule(
                name="top",
                language="systemverilog",
                ports=[
                    RTLPort(
                        name="clk",
                        direction="input",
                        width=1,
                    ),
                    RTLPort(
                        name="data_in",
                        direction="input",
                        width=8,
                    ),
                    RTLPort(
                        name="data_out",
                        direction="output",
                        width=8,
                    ),
                ],
                signals=[
                    RTLSignal(
                        name="internal_data",
                        kind="variable",
                        width=8,
                    )
                ],
                parameters=[
                    RTLParameter(
                        name="WIDTH",
                        value_expression="8",
                    )
                ],
                instances=[
                    RTLInstance(
                        instance_name="u_child",
                        module_type="child",
                        port_connections={
                            "data": "internal_data"
                        },
                    )
                ],
                processes=[
                    RTLProcess(
                        name="clocked_process",
                        kind="sequential",
                        sensitivity_list=["posedge clk"],
                        reads=["data_in"],
                        writes=["internal_data"],
                    ),
                    RTLProcess(
                        name="combinational_process",
                        kind="combinational",
                        reads=["internal_data"],
                        writes=["data_out"],
                    ),
                ],
            ),
            RTLModule(
                name="child",
                language="systemverilog",
                ports=[
                    RTLPort(
                        name="data",
                        direction="inout",
                        width=8,
                    )
                ],
            ),
        ],
        evidence=[
            Evidence(
                subject="top.clk",
                description="Clock input extracted by frontend.",
                method="parser",
                confidence=1.0,
                location=SourceLocation(
                    file="top.sv",
                    line=3,
                    column=10,
                ),
            )
        ],
        uncertainties=[
            "Some expression dependencies may be incomplete."
        ],
    )


def test_generic_analyzer_counts_design_elements():
    report = GenericAnalyzer().analyze(
        build_sample_design()
    )

    assert report.status == "completed"

    assert report.inventory["module_count"] == 2
    assert report.inventory["port_count"] == 4
    assert report.inventory["input_port_count"] == 2
    assert report.inventory["output_port_count"] == 1
    assert report.inventory["inout_port_count"] == 1
    assert report.inventory["signal_count"] == 1
    assert report.inventory["parameter_count"] == 1
    assert report.inventory["instance_count"] == 1
    assert report.inventory["process_count"] == 2


def test_generic_analyzer_counts_process_kinds():
    report = GenericAnalyzer().analyze(
        build_sample_design()
    )

    assert report.process_kinds["sequential"] == 1
    assert report.process_kinds["combinational"] == 1
    assert report.process_kinds["continuous"] == 0
    assert report.process_kinds["initial"] == 0
    assert report.process_kinds["unknown"] == 0


def test_generic_analyzer_preserves_module_details():
    report = GenericAnalyzer().analyze(
        build_sample_design()
    )

    top = next(
        module
        for module in report.modules
        if module["name"] == "top"
    )

    assert len(top["ports"]) == 3
    assert len(top["signals"]) == 1
    assert len(top["parameters"]) == 1
    assert len(top["instances"]) == 1
    assert len(top["processes"]) == 2


def test_generic_analyzer_preserves_evidence_and_uncertainties():
    report = GenericAnalyzer().analyze(
        build_sample_design()
    )

    assert len(report.evidence) == 1
    assert report.evidence[0]["subject"] == "top.clk"

    assert (
        "Some expression dependencies may be incomplete."
        in report.uncertainties
    )


def test_generic_analyzer_detects_missing_top_module():
    design = build_sample_design()
    design.top_module = "missing_module"

    report = GenericAnalyzer().analyze(design)

    assert report.top_module_found is False
    assert any(
        "missing_module" in item
        for item in report.uncertainties
    )


def test_generic_analyzer_handles_unspecified_top_module():
    design = build_sample_design()
    design.top_module = None

    report = GenericAnalyzer().analyze(design)

    assert report.top_module is None
    assert report.top_module_found is None
    assert any(
        "top module was not specified" in item.lower()
        for item in report.uncertainties
    )


def test_generic_analyzer_handles_empty_design():
    design = RTLDesign(
        hdl="unknown",
        modules=[],
    )

    report = GenericAnalyzer().analyze(design)

    assert report.status == "insufficient"
    assert report.inventory["module_count"] == 0
    assert report.inventory["port_count"] == 0
    assert report.inventory["process_count"] == 0


def test_generic_analyzer_does_not_claim_functional_coverage():
    report = GenericAnalyzer().analyze(
        build_sample_design()
    )

    serialized = report.model_dump(mode="json")

    assert "coverage_score" not in serialized
    assert "covered_scenarios" not in serialized
    assert any(
        "correctness is inferred" in item
        for item in report.limitations
    )


def test_generic_analyzer_rejects_non_rtl_design():
    with pytest.raises(TypeError):
        GenericAnalyzer().analyze(
            {"top_module": "counter"}
        )
