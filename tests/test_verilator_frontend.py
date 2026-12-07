
import shutil

import pytest

from src.hdl.parser.verilator import (
    VerilatorFrontend,
    VerilatorFrontendError,
    VerilatorXMLParser,
    VerilatorXMLParserError,
)


RTL_COUNTER = """
module rtl_agent_probe #(
    parameter WIDTH = 8
)(
    input  logic clk,
    input  logic rst,
    input  logic enable,
    output logic [WIDTH-1:0] count
);

    logic [WIDTH-1:0] count_reg;

    always_ff @(posedge clk) begin
        if (rst)
            count_reg <= '0;
        else if (enable)
            count_reg <= count_reg + 1'b1;
    end

    assign count = count_reg;

endmodule
"""


@pytest.fixture
def frontend():
    return VerilatorFrontend()


@pytest.mark.skipif(
    shutil.which("verilator") is None,
    reason="Verilator is not installed",
)
def test_verilator_frontend_is_available(frontend):
    assert frontend.is_available()


@pytest.mark.skipif(
    shutil.which("verilator") is None,
    reason="Verilator is not installed",
)
def test_frontend_extracts_counter_structure(frontend):
    design = frontend.parse(
        rtl_code=RTL_COUNTER,
        top_module="rtl_agent_probe",
        source_file="rtl_agent_probe.sv",
        language="systemverilog",
    )

    assert design.top_module == "rtl_agent_probe"
    assert design.hdl == "systemverilog"

    assert len(design.modules) == 1

    module = design.get_top_module()

    assert module is not None
    assert module.name == "rtl_agent_probe"


@pytest.mark.skipif(
    shutil.which("verilator") is None,
    reason="Verilator is not installed",
)
def test_frontend_extracts_ports(frontend):
    design = frontend.parse(
        RTL_COUNTER,
        top_module="rtl_agent_probe",
    )

    module = design.get_top_module()

    assert module is not None

    ports = {
        port.name: port
        for port in module.ports
    }

    assert set(ports) == {
        "clk",
        "rst",
        "enable",
        "count",
    }

    assert ports["clk"].direction == "input"
    assert ports["count"].direction == "output"
    assert ports["count"].width == 8


@pytest.mark.skipif(
    shutil.which("verilator") is None,
    reason="Verilator is not installed",
)
def test_frontend_extracts_parameters_and_signals(frontend):
    design = frontend.parse(
        RTL_COUNTER,
        top_module="rtl_agent_probe",
    )

    module = design.get_top_module()

    assert module is not None

    parameters = {
        parameter.name: parameter
        for parameter in module.parameters
    }

    signals = {
        signal.name: signal
        for signal in module.signals
    }

    assert "WIDTH" in parameters
    assert parameters["WIDTH"].value_expression is not None

    assert "count_reg" in signals
    assert signals["count_reg"].width == 8


@pytest.mark.skipif(
    shutil.which("verilator") is None,
    reason="Verilator is not installed",
)
def test_frontend_extracts_sequential_process(frontend):
    design = frontend.parse(
        RTL_COUNTER,
        top_module="rtl_agent_probe",
    )

    module = design.get_top_module()

    assert module is not None
    assert len(module.processes) >= 1

    process = next(
        process
        for process in module.processes
        if process.kind == "sequential"
    )

    assert "posedge clk" in process.sensitivity_list
    assert "count_reg" in process.writes
    assert "count_reg" in process.reads
    assert "rst" in process.reads
    assert "enable" in process.reads


@pytest.mark.skipif(
    shutil.which("verilator") is None,
    reason="Verilator is not installed",
)
def test_frontend_extracts_continuous_assignment(frontend):
    design = frontend.parse(
        RTL_COUNTER,
        top_module="rtl_agent_probe",
    )

    module = design.get_top_module()

    assert module is not None

    continuous = [
        process
        for process in module.processes
        if process.kind == "continuous"
    ]

    assert len(continuous) == 1
    assert "count_reg" in continuous[0].reads
    assert "count" in continuous[0].writes


def test_xml_parser_rejects_invalid_xml():
    parser = VerilatorXMLParser()

    with pytest.raises(VerilatorXMLParserError):
        parser.parse("<invalid>")


def test_frontend_rejects_empty_source(frontend):
    with pytest.raises(VerilatorFrontendError):
        frontend.parse("")


def test_frontend_rejects_unsupported_language(frontend):
    with pytest.raises(VerilatorFrontendError):
        frontend.parse(
            rtl_code=RTL_COUNTER,
            language="vhdl",
        )


def test_frontend_rejects_invalid_timeout(frontend):
    with pytest.raises(ValueError):
        frontend.parse(
            rtl_code=RTL_COUNTER,
            timeout=0,
        )
