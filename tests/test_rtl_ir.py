
from src.hdl.models import (
    Evidence,
    RTLDesign,
    RTLInstance,
    RTLModule,
    RTLPort,
    RTLProcess,
    RTLSignal,
    SourceLocation,
)


def create_example_design():
    counter = RTLModule(
        name="counter",
        language="systemverilog",
        ports=[
            RTLPort(
                name="clk",
                direction="input",
            ),
            RTLPort(
                name="rst",
                direction="input",
            ),
            RTLPort(
                name="count",
                direction="output",
                width=8,
            ),
        ],
        signals=[
            RTLSignal(
                name="count_reg",
                kind="variable",
                data_type="logic",
                width=8,
            )
        ],
        processes=[
            RTLProcess(
                name="counter_process",
                kind="sequential",
                sensitivity_list=[
                    "posedge clk",
                    "posedge rst",
                ],
                reads=["clk", "rst", "count_reg"],
                writes=["count_reg"],
            )
        ],
        location=SourceLocation(
            file="counter.sv",
            line=1,
            column=1,
        ),
    )

    return RTLDesign(
        hdl="systemverilog",
        top_module="counter",
        source_file="counter.sv",
        modules=[counter],
        evidence=[
            Evidence(
                subject="counter",
                description="Module declaration found",
                method="parser",
                confidence=1.0,
                location=SourceLocation(
                    file="counter.sv",
                    line=1,
                ),
            )
        ],
    )


def test_rtl_design_serialization():
    design = create_example_design()

    restored = RTLDesign.from_dict(
        design.to_dict()
    )

    assert restored.top_module == "counter"
    assert restored.hdl == "systemverilog"
    assert restored.modules[0].name == "counter"
    assert restored.modules[0].ports[2].width == 8


def test_get_module():
    design = create_example_design()

    module = design.get_module("counter")

    assert module is not None
    assert module.name == "counter"


def test_get_missing_module():
    design = create_example_design()

    assert design.get_module("missing") is None


def test_get_top_module():
    design = create_example_design()

    module = design.get_top_module()

    assert module is not None
    assert module.name == "counter"


def test_instance_represents_hierarchy():
    instance = RTLInstance(
        instance_name="fifo_inst",
        module_type="fifo",
        parameter_overrides={
            "DATA_WIDTH": "32",
        },
        port_connections={
            "clk": "clk",
            "data_in": "input_data",
        },
    )

    assert instance.instance_name == "fifo_inst"
    assert instance.module_type == "fifo"
    assert instance.parameter_overrides["DATA_WIDTH"] == "32"


def test_unknown_information_is_supported():
    design = RTLDesign(
        hdl="unknown",
        top_module=None,
    )

    assert design.modules == []
    assert design.evidence == []
    assert design.top_module is None


def test_source_evidence_is_preserved():
    design = create_example_design()

    evidence = design.evidence[0]

    assert evidence.method == "parser"
    assert evidence.confidence == 1.0
    assert evidence.location.line == 1
