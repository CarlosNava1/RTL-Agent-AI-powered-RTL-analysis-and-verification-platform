
from src.hdl.models import (
    RTLDesign,
    RTLModule,
    RTLPort,
    RTLSignal,
    RTLProcess,
    RTLInstance,
)

from src.analyzers.generic import (
    DesignFeatureExtractor,
    GenericAnalyzer,
)


def make_design() -> RTLDesign:
    counter = RTLModule(
        name="counter",
        language="systemverilog",
        ports=[
            RTLPort(name="clk", direction="input", width=1),
            RTLPort(name="rst_n", direction="input", width=1),
            RTLPort(name="enable", direction="input", width=1),
            RTLPort(name="count", direction="output", width=4),
        ],
        signals=[
            RTLSignal(
                name="count_reg",
                kind="variable",
                width=4,
            )
        ],
        processes=[
            RTLProcess(
                name="counter_register",
                kind="sequential",
                sensitivity_list=["posedge clk"],
                reads=["rst_n", "enable", "count_reg"],
                writes=["count_reg"],
            )
        ],
    )

    comparator = RTLModule(
        name="comparator",
        language="systemverilog",
        ports=[
            RTLPort(name="value", direction="input", width=4),
            RTLPort(name="threshold", direction="input", width=4),
            RTLPort(name="reached", direction="output", width=1),
        ],
        processes=[
            RTLProcess(
                name="compare",
                kind="combinational",
                sensitivity_list=["value", "threshold"],
                reads=["value", "threshold"],
                writes=["reached"],
            )
        ],
    )

    top = RTLModule(
        name="system_top",
        language="systemverilog",
        ports=[
            RTLPort(name="clk", direction="input", width=1),
            RTLPort(name="rst_n", direction="input", width=1),
            RTLPort(name="enable", direction="input", width=1),
            RTLPort(name="threshold", direction="input", width=4),
            RTLPort(name="count", direction="output", width=4),
            RTLPort(name="reached", direction="output", width=1),
        ],
        instances=[
            RTLInstance(
                instance_name="u_counter",
                module_type="counter",
                port_connections={
                    "clk": "clk",
                    "rst_n": "rst_n",
                    "enable": "enable",
                    "count": "count",
                },
            ),
            RTLInstance(
                instance_name="u_comparator",
                module_type="comparator",
                port_connections={
                    "value": "count",
                    "threshold": "threshold",
                    "reached": "reached",
                },
            ),
        ],
    )

    return RTLDesign(
        hdl="systemverilog",
        top_module="system_top",
        modules=[top, counter, comparator],
    )


def test_feature_extractor_counts_modules_and_processes():
    report = DesignFeatureExtractor().extract(make_design())

    assert report.status == "completed"
    assert report.top_module == "system_top"
    assert report.top_module_found is True

    assert report.features["module_count"] == 3
    assert report.features["instance_count"] == 2
    assert report.features["process_count"] == 2


def test_feature_extractor_identifies_process_kinds():
    report = DesignFeatureExtractor().extract(make_design())

    counts = report.features["process_kind_counts"]

    assert counts["sequential"] == 1
    assert counts["combinational"] == 1


def test_feature_extractor_extracts_top_level_ports():
    report = DesignFeatureExtractor().extract(make_design())

    ports = report.features["top_level_ports"]
    names = {port["name"] for port in ports}

    assert names == {
        "clk",
        "rst_n",
        "enable",
        "threshold",
        "count",
        "reached",
    }


def test_feature_extractor_reports_edge_candidates():
    report = DesignFeatureExtractor().extract(make_design())

    candidates = report.features[
        "edge_sensitive_signal_candidates"
    ]

    assert len(candidates) == 1
    assert candidates[0]["signal"] == "clk"
    assert candidates[0]["edge"] == "posedge"
    assert candidates[0]["module"] == "counter"


def test_feature_extractor_does_not_claim_reset_semantics():
    report = DesignFeatureExtractor().extract(make_design())

    reset_info = report.features["reset_semantics"]

    assert reset_info["confirmed"] is False
    assert reset_info["status"] == "not_represented_in_ir"


def test_feature_extractor_reports_hierarchy_connections():
    report = DesignFeatureExtractor().extract(make_design())

    hierarchy = report.features["hierarchy"]

    assert len(hierarchy) == 2

    comparator = next(
        item
        for item in hierarchy
        if item["instance_name"] == "u_comparator"
    )

    assert comparator["module_type"] == "comparator"
    assert comparator["port_connections"]["value"] == "count"


def test_generic_analyzer_includes_feature_extraction():
    report = GenericAnalyzer().analyze(make_design())

    assert report.status == "completed"
    assert report.inventory["module_count"] == 3

    assert (
        report.feature_extraction["features"]["instance_count"]
        == 2
    )


def test_missing_top_module_is_reported():
    design = make_design()
    design.top_module = "missing_top"

    report = DesignFeatureExtractor().extract(design)

    assert report.status == "insufficient"
    assert report.top_module_found is False
    assert any(
        "missing_top" in item
        for item in report.uncertainties
    )


def test_empty_design_is_insufficient():
    design = RTLDesign(
        hdl="unknown",
        top_module=None,
        modules=[],
    )

    report = DesignFeatureExtractor().extract(design)

    assert report.status == "insufficient"
    assert report.features["module_count"] == 0
