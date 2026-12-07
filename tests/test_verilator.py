
import shutil

import pytest

from src.tools.verilator import run_verilator


pytestmark = pytest.mark.skipif(
    shutil.which("verilator") is None,
    reason="Verilator is not installed",
)


COUNTER_RTL = """
module counter (
    input logic clk,
    input logic rst,
    output logic [3:0] count
);

    always_ff @(posedge clk) begin
        if (!rst)
            count <= 4'd0;
        else
            count <= count + 1'b1;
    end

endmodule
"""


PASS_TESTBENCH = """
module tb_counter;

    logic clk = 0;
    logic rst = 0;
    logic [3:0] count;

    counter dut (
        .clk(clk),
        .rst(rst),
        .count(count)
    );

    always #5 clk = ~clk;

    initial begin
        #12;
        rst = 1;

        #10;

        if (count !== 4'd1)
            $fatal(1, "FAIL: Counter did not increment");

        $display("PASS: Counter test passed");
        $finish;
    end

endmodule
"""


FAIL_TESTBENCH = """
module tb_counter;

    logic clk = 0;
    logic rst = 0;
    logic [3:0] count;

    counter dut (
        .clk(clk),
        .rst(rst),
        .count(count)
    );

    always #5 clk = ~clk;

    initial begin
        #12;
        rst = 1;

        #10;

        if (count !== 4'd5)
            $fatal(1, "FAIL: Counter output is incorrect");

        $display("PASS: Counter test passed");
        $finish;
    end

endmodule
"""


def test_lint_valid_rtl():
    result = run_verilator(
        rtl_code=COUNTER_RTL,
        top_module="counter",
    )

    assert result["compile_success"] is True
    assert result["status"] == "lint_passed"


def test_lint_invalid_rtl():
    result = run_verilator(
        rtl_code="module counter (",
        top_module="counter",
    )

    assert result["compile_success"] is False
    assert result["status"] == "lint_failed"


def test_lint_missing_top_module():
    result = run_verilator(
        rtl_code=COUNTER_RTL,
        top_module="missing_module",
    )

    assert result["compile_success"] is False


def test_simulation_passes():
    result = run_verilator(
        rtl_code=COUNTER_RTL,
        top_module="tb_counter",
        testbench=PASS_TESTBENCH,
    )

    assert result["compile_success"] is True
    assert result["simulation_success"] is True
    assert result["execution_success"] is True
    assert result["verification_passed"] is True
    assert result["status"] == "passed"
    assert result["pass_marker_found"] is True


def test_simulation_detects_fatal_failure():
    result = run_verilator(
        rtl_code=COUNTER_RTL,
        top_module="tb_counter",
        testbench=FAIL_TESTBENCH,
    )

    assert result["compile_success"] is True
    assert result["simulation_success"] is False
    assert result["verification_passed"] is False
    assert result["status"] == "simulation_failed"


def test_simulation_without_pass_marker():
    testbench = """
    module tb_counter;
        initial begin
            $display("Simulation completed");
            $finish;
        end
    endmodule
    """

    result = run_verilator(
        rtl_code=COUNTER_RTL,
        top_module="tb_counter",
        testbench=testbench,
    )

    assert result["compile_success"] is True
    assert result["execution_success"] is True
    assert result["verification_passed"] is False
    assert result["status"] == "completed_without_pass_marker"


def test_empty_rtl():
    result = run_verilator("")

    assert result["status"] == "invalid_rtl"
    assert result["success"] is False


def test_empty_testbench():
    result = run_verilator(
        rtl_code=COUNTER_RTL,
        testbench="",
    )

    assert result["status"] == "invalid_testbench"


def test_invalid_timeout():
    result = run_verilator(
        rtl_code=COUNTER_RTL,
        timeout=0,
    )

    assert result["status"] == "invalid_timeout"


def test_invalid_top_module():
    result = run_verilator(
        rtl_code=COUNTER_RTL,
        top_module="invalid module name",
    )

    assert result["status"] == "invalid_top_module"


def test_result_contains_detailed_metadata():
    result = run_verilator(
        rtl_code=COUNTER_RTL,
        top_module="tb_counter",
        testbench=PASS_TESTBENCH,
    )

    expected_keys = [
        "success",
        "returncode",
        "output",
        "status",
        "compile_success",
        "simulation_success",
        "execution_success",
        "verification_passed",
        "timed_out",
        "compile_stdout",
        "compile_stderr",
        "simulation_stdout",
        "simulation_stderr",
        "compile_duration_seconds",
        "simulation_duration_seconds",
        "pass_marker_found",
        "failure_marker_found",
    ]

    for key in expected_keys:
        assert key in result
