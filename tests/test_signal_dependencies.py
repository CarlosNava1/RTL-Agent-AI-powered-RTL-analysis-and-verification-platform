
import pytest

from src.hdl.analysis import SignalDependencyAnalyzer
from src.hdl.models import (
    RTLDesign,
    RTLModule,
    RTLPort,
    RTLProcess,
    RTLSignal,
)


def make_design(
    signals=None,
    ports=None,
    processes=None,
    module_name="counter",
):
    module = RTLModule(
        name=module_name,
        language="systemverilog",
        ports=ports or [],
        signals=signals or [],
        processes=processes or [],
    )

    return RTLDesign(
        hdl="systemverilog",
        top_module=module_name,
        modules=[module],
    )


@pytest.fixture
def analyzer():
    return SignalDependencyAnalyzer()


def test_extracts_signal_dependencies(analyzer):
    design = make_design(
        signals=[
            RTLSignal(name="count_reg", kind="variable"),
        ],
        ports=[
            RTLPort(name="clk", direction="input"),
            RTLPort(name="count", direction="output"),
        ],
        processes=[
            RTLProcess(
                name="counter_process",
                kind="sequential",
                reads=["clk", "count_reg"],
                writes=["count_reg"],
            ),
            RTLProcess(
                name="continuous_assignment",
                kind="continuous",
                reads=["count_reg"],
                writes=["count"],
            ),
        ],
    )

    report = analyzer.analyze(design)

    assert report.module_count == 1
    assert report.signal_count == 3

    dependencies = {
        (edge.source, edge.target)
        for edge in report.edges
    }

    assert (
        "counter.clk",
        "counter.count_reg",
    ) in dependencies

    assert (
        "counter.count_reg",
        "counter.count_reg",
    ) in dependencies

    assert (
        "counter.count_reg",
        "counter.count",
    ) in dependencies


def test_extracts_process_drivers(analyzer):
    design = make_design(
        signals=[
            RTLSignal(name="count_reg", kind="variable"),
        ],
        processes=[
            RTLProcess(
                name="counter_process",
                kind="sequential",
                writes=["count_reg"],
            ),
        ],
    )

    report = analyzer.analyze(design)

    drivers = report.get_drivers("counter.count_reg")

    assert len(drivers) == 1
    assert drivers[0].process_name == "counter_process"
    assert drivers[0].process_kind == "sequential"


def test_detects_multiple_process_drivers(analyzer):
    design = make_design(
        signals=[
            RTLSignal(name="data", kind="variable"),
        ],
        processes=[
            RTLProcess(
                name="process_a",
                kind="combinational",
                writes=["data"],
            ),
            RTLProcess(
                name="process_b",
                kind="sequential",
                writes=["data"],
            ),
        ],
    )

    report = analyzer.analyze(design)

    assert report.multiple_driver_signals == [
        "counter.data"
    ]

    issue = next(
        issue
        for issue in report.issues
        if issue.code == "multiple_process_drivers"
    )

    assert set(issue.process_names) == {
        "process_a",
        "process_b",
    }


def test_detects_unused_internal_signal(analyzer):
    design = make_design(
        signals=[
            RTLSignal(name="unused_reg", kind="variable"),
        ],
    )

    report = analyzer.analyze(design)

    assert report.unused_signals == [
        "counter.unused_reg"
    ]

    assert any(
        issue.code == "unused_signal"
        for issue in report.issues
    )


def test_detects_unread_but_written_signal(analyzer):
    design = make_design(
        signals=[
            RTLSignal(name="temporary", kind="variable"),
        ],
        processes=[
            RTLProcess(
                name="writer",
                kind="combinational",
                writes=["temporary"],
            ),
        ],
    )

    report = analyzer.analyze(design)

    assert report.unread_signals == [
        "counter.temporary"
    ]

    assert report.unused_signals == []


def test_does_not_flag_used_signal_as_unused(analyzer):
    design = make_design(
        signals=[
            RTLSignal(name="data", kind="variable"),
        ],
        processes=[
            RTLProcess(
                name="producer",
                kind="combinational",
                writes=["data"],
            ),
            RTLProcess(
                name="consumer",
                kind="combinational",
                reads=["data"],
            ),
        ],
    )

    report = analyzer.analyze(design)

    assert report.unused_signals == []
    assert report.unread_signals == []


def test_ports_are_included_as_dependency_nodes(analyzer):
    design = make_design(
        ports=[
            RTLPort(name="clk", direction="input"),
            RTLPort(name="result", direction="output"),
        ],
    )

    report = analyzer.analyze(design)

    names = {
        node.qualified_name
        for node in report.nodes
    }

    assert "counter.clk" in names
    assert "counter.result" in names


def test_dependencies_are_module_scoped(analyzer):
    module_a = RTLModule(
        name="module_a",
        signals=[
            RTLSignal(name="data", kind="variable"),
        ],
        processes=[
            RTLProcess(
                name="writer",
                kind="combinational",
                writes=["data"],
            ),
        ],
    )

    module_b = RTLModule(
        name="module_b",
        signals=[
            RTLSignal(name="data", kind="variable"),
        ],
        processes=[
            RTLProcess(
                name="reader",
                kind="combinational",
                reads=["data"],
            ),
        ],
    )

    design = RTLDesign(
        hdl="systemverilog",
        top_module="module_a",
        modules=[module_a, module_b],
    )

    report = analyzer.analyze(design)

    assert report.get_drivers("module_a.data")
    assert report.get_drivers("module_b.data") == []

    assert all(
        edge.source.startswith(edge.module_name + ".")
        and edge.target.startswith(edge.module_name + ".")
        for edge in report.edges
    )


def test_get_dependencies_for_signal(analyzer):
    design = make_design(
        signals=[
            RTLSignal(name="a", kind="variable"),
            RTLSignal(name="b", kind="variable"),
        ],
        processes=[
            RTLProcess(
                name="logic",
                kind="combinational",
                reads=["a"],
                writes=["b"],
            ),
        ],
    )

    report = analyzer.analyze(design)

    dependencies = report.get_dependencies("counter.a")

    assert len(dependencies) == 1
    assert dependencies[0].target == "counter.b"


def test_empty_design(analyzer):
    design = RTLDesign(
        hdl="systemverilog",
        top_module=None,
        modules=[],
    )

    report = analyzer.analyze(design)

    assert report.nodes == []
    assert report.edges == []
    assert report.drivers == []
    assert report.signal_count == 0
    assert report.dependency_count == 0


def test_report_serialization(analyzer):
    design = make_design(
        signals=[
            RTLSignal(name="data", kind="variable"),
        ],
        processes=[
            RTLProcess(
                name="writer",
                kind="combinational",
                writes=["data"],
            ),
        ],
    )

    report = analyzer.analyze(design)
    serialized = report.model_dump(mode="json")

    assert serialized["module_count"] == 1
    assert serialized["signal_count"] == 1
    assert serialized["drivers"][0]["signal"] == "counter.data"
