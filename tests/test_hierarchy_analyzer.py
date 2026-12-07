
import pytest

from src.hdl.analysis import HierarchyAnalyzer
from src.hdl.models import (
    RTLDesign,
    RTLInstance,
    RTLModule,
)


def make_module(name, instances=None):
    return RTLModule(
        name=name,
        language="systemverilog",
        instances=instances or [],
    )


def make_instance(name, module_type):
    return RTLInstance(
        instance_name=name,
        module_type=module_type,
    )


def make_design(top, modules):
    return RTLDesign(
        hdl="systemverilog",
        top_module=top,
        modules=modules,
    )


@pytest.fixture
def analyzer():
    return HierarchyAnalyzer()


def test_simple_hierarchy(analyzer):
    design = make_design(
        "top",
        [
            make_module(
                "top",
                [make_instance("u_counter", "counter")],
            ),
            make_module("counter"),
        ],
    )

    report = analyzer.analyze(design)

    assert report.is_valid
    assert report.root.module_name == "top"
    assert len(report.root.children) == 1

    child = report.root.children[0]

    assert child.module_name == "counter"
    assert child.instance_name == "u_counter"
    assert child.path == "top.u_counter"


def test_nested_hierarchy_paths(analyzer):
    design = make_design(
        "top",
        [
            make_module(
                "top",
                [make_instance("u_controller", "controller")],
            ),
            make_module(
                "controller",
                [make_instance("u_fsm", "fsm")],
            ),
            make_module("fsm"),
        ],
    )

    report = analyzer.analyze(design)

    controller = report.root.children[0]
    fsm = controller.children[0]

    assert controller.path == "top.u_controller"
    assert fsm.path == "top.u_controller.u_fsm"
    assert report.instance_count == 2


def test_multiple_instances_of_same_module_are_valid(analyzer):
    design = make_design(
        "top",
        [
            make_module(
                "top",
                [
                    make_instance("u_counter_a", "counter"),
                    make_instance("u_counter_b", "counter"),
                ],
            ),
            make_module("counter"),
        ],
    )

    report = analyzer.analyze(design)

    assert report.is_valid
    assert report.instance_count == 2
    assert len(report.root.children) == 2


def test_detects_undefined_module(analyzer):
    design = make_design(
        "top",
        [
            make_module(
                "top",
                [make_instance("u_ip", "external_ip")],
            ),
        ],
    )

    report = analyzer.analyze(design)

    assert report.is_valid
    assert report.has_warnings

    issue = report.get_issues("warning")[0]

    assert issue.code == "undefined_module"
    assert issue.path == "top.u_ip"

    child = report.root.children[0]

    assert child.unresolved is True


def test_detects_recursive_instantiation(analyzer):
    design = make_design(
        "top",
        [
            make_module(
                "top",
                [make_instance("u_a", "module_a")],
            ),
            make_module(
                "module_a",
                [make_instance("u_b", "module_b")],
            ),
            make_module(
                "module_b",
                [make_instance("u_a", "module_a")],
            ),
        ],
    )

    report = analyzer.analyze(design)

    assert not report.is_valid

    issues = report.get_issues("error")

    assert any(
        issue.code == "recursive_instantiation"
        for issue in issues
    )


def test_detects_duplicate_module_definitions(analyzer):
    design = make_design(
        "top",
        [
            make_module("top"),
            make_module("counter"),
            make_module("counter"),
        ],
    )

    report = analyzer.analyze(design)

    assert not report.is_valid

    assert any(
        issue.code == "duplicate_module_definition"
        for issue in report.issues
    )


def test_detects_duplicate_instance_names(analyzer):
    design = make_design(
        "top",
        [
            make_module(
                "top",
                [
                    make_instance("u_counter", "counter"),
                    make_instance("u_counter", "counter"),
                ],
            ),
            make_module("counter"),
        ],
    )

    report = analyzer.analyze(design)

    assert not report.is_valid

    assert any(
        issue.code == "duplicate_instance_name"
        for issue in report.issues
    )


def test_detects_unreachable_modules(analyzer):
    design = make_design(
        "top",
        [
            make_module("top"),
            make_module("counter"),
            make_module("unused_module"),
        ],
    )

    report = analyzer.analyze(design)

    assert report.is_valid
    assert report.unreachable_modules == [
        "counter",
        "unused_module",
    ]


def test_missing_top_module(analyzer):
    design = make_design(
        "missing_top",
        [make_module("counter")],
    )

    report = analyzer.analyze(design)

    assert not report.is_valid

    assert report.get_issues("error")[0].code == (
        "undefined_top_module"
    )


def test_design_without_top_module(analyzer):
    design = RTLDesign(
        hdl="systemverilog",
        modules=[make_module("counter")],
    )

    report = analyzer.analyze(design)

    assert not report.is_valid

    assert report.get_issues("error")[0].code == (
        "missing_top_module"
    )


def test_reachable_modules(analyzer):
    design = make_design(
        "top",
        [
            make_module(
                "top",
                [make_instance("u_counter", "counter")],
            ),
            make_module("counter"),
            make_module("unused"),
        ],
    )

    report = analyzer.analyze(design)

    assert report.reachable_modules == [
        "counter",
        "top",
    ]

    assert report.unreachable_modules == ["unused"]


def test_report_serialization(analyzer):
    design = make_design(
        "top",
        [
            make_module(
                "top",
                [make_instance("u_counter", "counter")],
            ),
            make_module("counter"),
        ],
    )

    report = analyzer.analyze(design)

    serialized = report.model_dump(mode="json")

    assert serialized["top_module"] == "top"
    assert serialized["root"]["module_name"] == "top"
    assert serialized["instance_count"] == 1
