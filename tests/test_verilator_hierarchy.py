
import pytest

from src.hdl.parser.verilator.frontend import (
    VerilatorFrontend,
    VerilatorFrontendError,
)


RTL_HIERARCHY = """
module counter #(
    parameter WIDTH = 8
)(
    input  logic clk,
    input  logic enable,
    output logic [WIDTH-1:0] count
);

    logic [WIDTH-1:0] count_reg;

    always_ff @(posedge clk) begin
        if (enable)
            count_reg <= count_reg + 1'b1;
    end

    assign count = count_reg;

endmodule


module system_top (
    input  logic clk,
    input  logic enable,
    output logic [7:0] count
);

    counter #(
        .WIDTH(8)
    ) u_counter (
        .clk(clk),
        .enable(enable),
        .count(count)
    );

endmodule
"""


@pytest.fixture
def hierarchical_design():
    frontend = VerilatorFrontend()

    if not frontend.is_available():
        pytest.skip("Verilator is not installed.")

    return frontend.parse(
        rtl_code=RTL_HIERARCHY,
        top_module="system_top",
        source_file="hierarchy_test.sv",
        language="systemverilog",
    )


def test_extracts_all_modules(hierarchical_design):
    module_names = {
        module.name
        for module in hierarchical_design.modules
    }

    assert "system_top" in module_names
    assert "counter" in module_names


def test_identifies_top_module(hierarchical_design):
    assert hierarchical_design.top_module == "system_top"


def test_extracts_module_instance(hierarchical_design):
    top = hierarchical_design.get_module("system_top")

    assert top is not None
    assert len(top.instances) == 1

    instance = top.instances[0]

    assert instance.instance_name == "u_counter"
    assert instance.module_type == "counter"


def test_extracts_instance_port_connections(hierarchical_design):
    top = hierarchical_design.get_module("system_top")

    assert top is not None

    instance = top.instances[0]

    assert instance.port_connections == {
        "clk": "clk",
        "enable": "enable",
        "count": "count",
    }


def test_instance_has_source_location(hierarchical_design):
    top = hierarchical_design.get_module("system_top")

    assert top is not None

    instance = top.instances[0]

    assert instance.location is not None
    assert instance.location.line is not None
    assert instance.location.line > 0


def test_counter_module_has_no_child_instances(hierarchical_design):
    counter = hierarchical_design.get_module("counter")

    assert counter is not None
    assert counter.instances == []


def test_hierarchy_metadata(hierarchical_design):
    assert hierarchical_design.metadata["module_count"] == 2
    assert hierarchical_design.metadata["instance_count"] == 1
    assert hierarchical_design.metadata["hierarchy_extracted"] is True


def test_instance_evidence_is_generated(hierarchical_design):
    evidence = [
        item
        for item in hierarchical_design.evidence
        if item.subject == "system_top.u_counter"
    ]

    assert len(evidence) == 1
    assert evidence[0].method == "parser"
    assert evidence[0].confidence == 1.0


def test_parameter_overrides_are_not_invented(hierarchical_design):
    top = hierarchical_design.get_module("system_top")

    assert top is not None

    instance = top.instances[0]

    # The observed Verilator XML does not expose this override
    # inside the instance node.
    assert instance.parameter_overrides == {}
