import shutil

import pytest

from src.simulators.manager import SimulationManager


SOURCE_FILES = [
    "examples/benchmark_hierarchy/counter.sv",
    "examples/benchmark_hierarchy/comparator.sv",
    "examples/benchmark_hierarchy/system_top.sv",
]

TESTBENCH = """
module tb_system_top;

    logic clk = 0;
    logic rst_n = 0;
    logic enable = 0;
    logic [3:0] threshold = 4'd5;

    wire [3:0] count;
    wire reached;

    system_top dut (
        .clk(clk),
        .rst_n(rst_n),
        .enable(enable),
        .threshold(threshold),
        .count(count),
        .reached(reached)
    );

    always #5 clk = ~clk;

    initial begin
        #12;
        rst_n = 1;
        enable = 1;

        repeat (5) @(posedge clk);
        #1;

        if (count !== 4'd5)
            $fatal(1, "FAIL: Expected count=5");

        if (reached !== 1'b1)
            $fatal(1, "FAIL: Comparator did not trigger");

        $display("PASS: Manager multi-file integration verified");
        $finish;
    end

endmodule
"""


@pytest.mark.skipif(
    not shutil.which("iverilog"),
    reason="Icarus is not installed",
)
def test_manager_auto_multifile_uses_icarus():
    manager = SimulationManager()

    result = manager.run_files(
        source_files=SOURCE_FILES,
        testbench=TESTBENCH,
        simulator="auto",
    )

    assert result["simulator"] == "icarus"
    assert result["hdl_language"] == "systemverilog"
    assert result["compile_success"] is True
    assert result["execution_success"] is True
    assert result["verification_passed"] is True
    assert result["status"] == "passed"
    assert len(result["source_files"]) == 3


@pytest.mark.skipif(
    not shutil.which("verilator"),
    reason="Verilator is not installed",
)
def test_manager_explicit_verilator_multifile():
    manager = SimulationManager()

    result = manager.run_files(
        source_files=SOURCE_FILES,
        testbench=TESTBENCH,
        simulator="verilator",
    )

    assert result["simulator"] == "verilator"
    assert result["compile_success"] is True
    assert result["execution_success"] is True
    assert result["verification_passed"] is True
    assert result["status"] == "passed"


def test_manager_rejects_empty_source_list():
    manager = SimulationManager()

    result = manager.run_files(
        source_files=[],
        testbench=TESTBENCH,
    )

    assert result["status"] == "invalid_source_files"


def test_manager_rejects_empty_testbench():
    manager = SimulationManager()

    result = manager.run_files(
        source_files=SOURCE_FILES,
        testbench="",
    )

    assert result["status"] == "invalid_testbench"


def test_manager_reports_missing_source():
    manager = SimulationManager()

    result = manager.run_files(
        source_files=["missing_source.sv"],
        testbench=TESTBENCH,
    )

    assert result["status"] == "source_read_failed"

