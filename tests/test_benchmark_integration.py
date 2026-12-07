
import shutil
from pathlib import Path

import pytest

from src.hdl.parser.verilator.frontend import VerilatorFrontend
from src.hdl.analysis.hierarchical_signals import (
    HierarchicalSignalAnalyzer,
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]
BENCHMARK_DIR = PROJECT_ROOT / "examples" / "benchmark_hierarchy"

SOURCE_FILES = [
    "counter.sv",
    "comparator.sv",
    "system_top.sv",
]


@pytest.fixture(scope="module")
def analyzed_design():
    if shutil.which("verilator") is None:
        pytest.skip("Verilator is not installed")

    rtl_sources = []

    for filename in SOURCE_FILES:
        path = BENCHMARK_DIR / filename
        rtl_sources.append(path.read_text(encoding="utf-8"))

    rtl_code = "\n\n".join(rtl_sources)

    frontend = VerilatorFrontend()

    design = frontend.parse(
        rtl_code=rtl_code,
        top_module="system_top",
        source_file="benchmark_hierarchy.sv",
        language="systemverilog",
    )

    analyzer = HierarchicalSignalAnalyzer()
    report = analyzer.analyze(design)

    return design, report


def test_benchmark_extracts_all_modules(analyzed_design):
    design, _ = analyzed_design

    module_names = {module.name for module in design.modules}

    assert module_names == {
        "system_top",
        "counter",
        "comparator",
    }


def test_benchmark_extracts_instances(analyzed_design):
    design, _ = analyzed_design

    top = design.get_module("system_top")

    assert top is not None
    assert len(top.instances) == 2

    instances = {
        instance.instance_name: instance.module_type
        for instance in top.instances
    }

    assert instances == {
        "u_counter": "counter",
        "u_comparator": "comparator",
    }


def test_benchmark_reconstructs_hierarchy(analyzed_design):
    _, report = analyzed_design

    assert report.hierarchy_valid is True
    assert report.module_occurrence_count == 3


def test_counter_output_connection(analyzed_design):
    _, report = analyzed_design

    assert any(
        edge.source == "system_top.u_counter.count"
        and edge.target == "system_top.count"
        and edge.relation == "port_connection"
        for edge in report.edges
    )


def test_comparator_input_connection(analyzed_design):
    _, report = analyzed_design

    assert any(
        edge.source == "system_top.count"
        and edge.target == "system_top.u_comparator.value"
        and edge.relation == "port_connection"
        for edge in report.edges
    )


def test_counter_internal_dependency(analyzed_design):
    _, report = analyzed_design

    assert any(
        edge.source == "system_top.u_counter.count"
        and edge.target == "system_top.u_counter.count"
        and edge.relation == "process_dependency"
        for edge in report.edges
    )


def test_comparator_dependencies(analyzed_design):
    _, report = analyzed_design

    dependencies = {
        (edge.source, edge.target)
        for edge in report.edges
        if edge.relation == "process_dependency"
    }

    assert (
        "system_top.u_comparator.value",
        "system_top.u_comparator.reached",
    ) in dependencies

    assert (
        "system_top.u_comparator.threshold",
        "system_top.u_comparator.reached",
    ) in dependencies


def test_benchmark_has_no_hierarchical_issues(analyzed_design):
    _, report = analyzed_design

    assert report.hierarchy_valid
    assert not report.has_errors
    assert not report.issues
