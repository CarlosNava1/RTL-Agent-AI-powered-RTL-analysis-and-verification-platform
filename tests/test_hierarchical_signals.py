
import pytest

from src.hdl.analysis import HierarchicalSignalAnalyzer
from src.hdl.models import (
    RTLDesign,
    RTLInstance,
    RTLModule,
    RTLPort,
    RTLProcess,
    RTLSignal,
)


@pytest.fixture
def analyzer():
    return HierarchicalSignalAnalyzer()


def make_design(top_module, modules):
    return RTLDesign(
        hdl="systemverilog",
        top_module=top_module,
        modules=modules,
    )


def test_connects_parent_signal_to_child_input(analyzer):
    top = RTLModule(
        name="top",
        ports=[
            RTLPort(name="clk", direction="input"),
        ],
        instances=[
            RTLInstance(
                instance_name="u_counter",
                module_type="counter",
                port_connections={
                    "clk": "clk",
                },
            ),
        ],
    )

    counter = RTLModule(
        name="counter",
        ports=[
            RTLPort(name="clk", direction="input"),
        ],
    )

    report = analyzer.analyze(
        make_design("top", [top, counter])
    )

    assert any(
        edge.source == "top.clk"
        and edge.target == "top.u_counter.clk"
        and edge.relation == "port_connection"
        for edge in report.edges
    )

    assert report.port_connection_count == 1


def test_connects_child_output_to_parent_signal(analyzer):
    top = RTLModule(
        name="top",
        signals=[
            RTLSignal(name="result", kind="net"),
        ],
        instances=[
            RTLInstance(
                instance_name="u_alu",
                module_type="alu",
                port_connections={
                    "result": "result",
                },
            ),
        ],
    )

    alu = RTLModule(
        name="alu",
        ports=[
            RTLPort(name="result", direction="output"),
        ],
    )

    report = analyzer.analyze(
        make_design("top", [top, alu])
    )

    assert any(
        edge.source == "top.u_alu.result"
        and edge.target == "top.result"
        and edge.relation == "port_connection"
        for edge in report.edges
    )


def test_inout_creates_bidirectional_connections(analyzer):
    top = RTLModule(
        name="top",
        signals=[
            RTLSignal(name="data", kind="net"),
        ],
        instances=[
            RTLInstance(
                instance_name="u_device",
                module_type="device",
                port_connections={
                    "data": "data",
                },
            ),
        ],
    )

    device = RTLModule(
        name="device",
        ports=[
            RTLPort(name="data", direction="inout"),
        ],
    )

    report = analyzer.analyze(
        make_design("top", [top, device])
    )

    connections = [
        edge
        for edge in report.edges
        if edge.relation == "port_connection"
    ]

    assert len(connections) == 2

    assert {
        (edge.source, edge.target)
        for edge in connections
    } == {
        ("top.data", "top.u_device.data"),
        ("top.u_device.data", "top.data"),
    }


def test_builds_nested_hierarchy_paths(analyzer):
    top = RTLModule(
        name="top",
        ports=[
            RTLPort(name="clk", direction="input"),
        ],
        instances=[
            RTLInstance(
                instance_name="u_mid",
                module_type="mid",
                port_connections={
                    "clk": "clk",
                },
            ),
        ],
    )

    mid = RTLModule(
        name="mid",
        ports=[
            RTLPort(name="clk", direction="input"),
        ],
        instances=[
            RTLInstance(
                instance_name="u_leaf",
                module_type="leaf",
                port_connections={
                    "clk": "clk",
                },
            ),
        ],
    )

    leaf = RTLModule(
        name="leaf",
        ports=[
            RTLPort(name="clk", direction="input"),
        ],
    )

    report = analyzer.analyze(
        make_design("top", [top, mid, leaf])
    )

    assert report.module_occurrence_count == 3

    assert report.get_node(
        "top.u_mid.clk"
    ) is not None

    assert report.get_node(
        "top.u_mid.u_leaf.clk"
    ) is not None

    connections = {
        (edge.source, edge.target)
        for edge in report.edges
        if edge.relation == "port_connection"
    }

    assert (
        "top.clk",
        "top.u_mid.clk",
    ) in connections

    assert (
        "top.u_mid.clk",
        "top.u_mid.u_leaf.clk",
    ) in connections


def test_multiple_instances_have_distinct_signal_paths(analyzer):
    top = RTLModule(
        name="top",
        signals=[
            RTLSignal(name="clk", kind="net"),
        ],
        instances=[
            RTLInstance(
                instance_name="u_a",
                module_type="worker",
                port_connections={
                    "clk": "clk",
                },
            ),
            RTLInstance(
                instance_name="u_b",
                module_type="worker",
                port_connections={
                    "clk": "clk",
                },
            ),
        ],
    )

    worker = RTLModule(
        name="worker",
        ports=[
            RTLPort(name="clk", direction="input"),
        ],
        signals=[
            RTLSignal(name="state", kind="variable"),
        ],
    )

    report = analyzer.analyze(
        make_design("top", [top, worker])
    )

    assert report.module_occurrence_count == 3

    assert report.get_node(
        "top.u_a.state"
    ) is not None

    assert report.get_node(
        "top.u_b.state"
    ) is not None

    assert report.get_node(
        "worker.state"
    ) is None


def test_replicates_local_dependencies_for_each_instance(analyzer):
    top = RTLModule(
        name="top",
        instances=[
            RTLInstance(
                instance_name="u_a",
                module_type="worker",
            ),
            RTLInstance(
                instance_name="u_b",
                module_type="worker",
            ),
        ],
    )

    worker = RTLModule(
        name="worker",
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

    report = analyzer.analyze(
        make_design("top", [top, worker])
    )

    dependencies = {
        (edge.source, edge.target)
        for edge in report.edges
        if edge.relation == "process_dependency"
    }

    assert (
        "top.u_a.a",
        "top.u_a.b",
    ) in dependencies

    assert (
        "top.u_b.a",
        "top.u_b.b",
    ) in dependencies


def test_reports_unsupported_port_expression(analyzer):
    top = RTLModule(
        name="top",
        signals=[
            RTLSignal(name="bus", kind="net"),
        ],
        instances=[
            RTLInstance(
                instance_name="u_device",
                module_type="device",
                port_connections={
                    "data": "bus[3:0]",
                },
            ),
        ],
    )

    device = RTLModule(
        name="device",
        ports=[
            RTLPort(name="data", direction="input"),
        ],
    )

    report = analyzer.analyze(
        make_design("top", [top, device])
    )

    assert any(
        issue.code == "unsupported_port_expression"
        for issue in report.issues
    )

    assert report.port_connection_count == 0


def test_reports_unconnected_child_port(analyzer):
    top = RTLModule(
        name="top",
        instances=[
            RTLInstance(
                instance_name="u_device",
                module_type="device",
                port_connections={},
            ),
        ],
    )

    device = RTLModule(
        name="device",
        ports=[
            RTLPort(name="clk", direction="input"),
        ],
    )

    report = analyzer.analyze(
        make_design("top", [top, device])
    )

    assert any(
        issue.code == "unconnected_child_port"
        and issue.signal_name == "clk"
        for issue in report.issues
    )


def test_reports_undeclared_parent_signal(analyzer):
    top = RTLModule(
        name="top",
        instances=[
            RTLInstance(
                instance_name="u_device",
                module_type="device",
                port_connections={
                    "clk": "missing_clk",
                },
            ),
        ],
    )

    device = RTLModule(
        name="device",
        ports=[
            RTLPort(name="clk", direction="input"),
        ],
    )

    report = analyzer.analyze(
        make_design("top", [top, device])
    )

    assert any(
        issue.code == "unresolved_parent_signal"
        and issue.signal_name == "missing_clk"
        for issue in report.issues
    )


def test_preserves_unresolved_hierarchy_warning(analyzer):
    top = RTLModule(
        name="top",
        instances=[
            RTLInstance(
                instance_name="u_external",
                module_type="external_ip",
            ),
        ],
    )

    report = analyzer.analyze(
        make_design("top", [top])
    )

    assert any(
        issue.code == "hierarchy_undefined_module"
        for issue in report.issues
    )

    assert report.hierarchy_valid


def test_report_serialization(analyzer):
    top = RTLModule(
        name="top",
        ports=[
            RTLPort(name="clk", direction="input"),
        ],
    )

    report = analyzer.analyze(
        make_design("top", [top])
    )

    data = report.model_dump(mode="json")

    assert data["top_module"] == "top"
    assert data["module_occurrence_count"] == 1
    assert data["signal_count"] == 1
    assert data["nodes"][0]["qualified_name"] == "top.clk"


def test_empty_design(analyzer):
    design = RTLDesign(
        hdl="systemverilog",
        top_module=None,
        modules=[],
    )

    report = analyzer.analyze(design)

    assert report.nodes == []
    assert report.edges == []
    assert report.module_occurrence_count == 0
    assert report.hierarchy_valid is False
