import shutil

import pytest

from src.tools.iverilog import (
    get_module_name,
    run_iverilog,
)


pytestmark = pytest.mark.skipif(
    not shutil.which("iverilog") or not shutil.which("vvp"),
    reason="Icarus Verilog is not installed",
)


RTL = """
module inverter (
    input logic a,
    output logic y
);

    assign y = ~a;

endmodule
"""


PASS_TESTBENCH = """
module tb_inverter;

    logic a;
    wire y;

    inverter dut (
        .a(a),
        .y(y)
    );

    initial begin

        a = 0;
        #1;

        if (y !== 1'b1)
            $fatal(1, "FAIL: Expected y=1");

        a = 1;
        #1;

        if (y !== 1'b0)
            $fatal(1, "FAIL: Expected y=0");

        $display("PASS: All tests passed");
        $finish;

    end

endmodule
"""


def test_get_module_name():
    code = """
    // module fake_module;

    /* module another_fake_module; */

    module real_module (
        input logic clk
    );

    endmodule
    """

    assert get_module_name(code) == "real_module"


def test_successful_compilation_and_simulation():
    result = run_iverilog(
        rtl_code=RTL,
        testbench=PASS_TESTBENCH,
    )

    assert result["compile_success"] is True
    assert result["simulation_success"] is True
    assert result["execution_success"] is True
    assert result["verification_passed"] is True

    assert result["status"] == "passed"
    assert result["pass_marker_found"] is True
    assert result["failure_marker_found"] is False

    assert result["compile_returncode"] == 0
    assert result["simulation_returncode"] == 0

    assert "PASS: All tests passed" in result["output"]


def test_successful_simulation_with_alternative_pass_marker():
    testbench = PASS_TESTBENCH.replace(
        "PASS: All tests passed",
        "TEST PASSED",
    )

    result = run_iverilog(
        rtl_code=RTL,
        testbench=testbench,
    )

    assert result["compile_success"] is True
    assert result["simulation_success"] is True
    assert result["verification_passed"] is True
    assert result["pass_marker_found"] is True


def test_compilation_failure():
    invalid_rtl = """
    module inverter (
        input logic a,
        output logic y
    );

        assign y = ;

    endmodule
    """

    result = run_iverilog(
        rtl_code=invalid_rtl,
        testbench=PASS_TESTBENCH,
    )

    assert result["compile_success"] is False
    assert result["simulation_success"] is False
    assert result["verification_passed"] is False

    assert result["status"] == "compilation_failed"
    assert result["compile_returncode"] != 0


def test_simulation_failure_marker():
    testbench = """
    module tb_inverter;

        logic a;
        wire y;

        inverter dut (
            .a(a),
            .y(y)
        );

        initial begin
            a = 0;
            #1;

            $display("FAIL: Intentional test failure");
            $finish;
        end

    endmodule
    """

    result = run_iverilog(
        rtl_code=RTL,
        testbench=testbench,
    )

    assert result["compile_success"] is True
    assert result["execution_success"] is True

    assert result["simulation_success"] is False
    assert result["verification_passed"] is False

    assert result["failure_marker_found"] is True
    assert result["status"] == "simulation_failed"


def test_clean_finish_without_pass_marker():
    testbench = """
    module tb_inverter;

        initial begin
            $display("Simulation completed");
            $finish;
        end

    endmodule
    """

    result = run_iverilog(
        rtl_code=RTL,
        testbench=testbench,
    )

    assert result["compile_success"] is True
    assert result["execution_success"] is True

    assert result["simulation_success"] is False
    assert result["verification_passed"] is False

    assert result["pass_marker_found"] is False
    assert result["status"] == "completed_without_pass_marker"


def test_simulation_timeout():
    testbench = """
    module tb_inverter;

        initial begin
            $display("Simulation started");

            forever begin
                #1;
            end
        end

    endmodule
    """

    result = run_iverilog(
        rtl_code=RTL,
        testbench=testbench,
        timeout=1,
    )

    assert result["compile_success"] is True
    assert result["simulation_success"] is False
    assert result["verification_passed"] is False

    assert result["timed_out"] is True
    assert result["timeout_phase"] == "simulation"
    assert result["status"] == "simulation_timeout"


def test_empty_rtl():
    result = run_iverilog(
        rtl_code="",
        testbench=PASS_TESTBENCH,
    )

    assert result["compile_success"] is False
    assert result["status"] == "invalid_rtl"


def test_empty_testbench():
    result = run_iverilog(
        rtl_code=RTL,
        testbench="",
    )

    assert result["compile_success"] is False
    assert result["status"] == "invalid_testbench"


def test_invalid_timeout():
    result = run_iverilog(
        rtl_code=RTL,
        testbench=PASS_TESTBENCH,
        timeout=0,
    )

    assert result["status"] == "invalid_timeout"


def test_missing_testbench_module():
    testbench = """
    initial begin
        $finish;
    end
    """

    result = run_iverilog(
        rtl_code=RTL,
        testbench=testbench,
    )

    assert result["compile_success"] is False
    assert result["status"] == "testbench_module_not_found"


def test_result_contains_execution_metadata():
    result = run_iverilog(
        rtl_code=RTL,
        testbench=PASS_TESTBENCH,
    )

    required_keys = {
        "compile_success",
        "simulation_success",
        "execution_success",
        "verification_passed",
        "status",
        "output",
        "compile_stdout",
        "compile_stderr",
        "simulation_stdout",
        "simulation_stderr",
        "compile_returncode",
        "simulation_returncode",
        "compile_duration_seconds",
        "simulation_duration_seconds",
        "timed_out",
        "timeout_phase",
        "pass_marker_found",
        "failure_marker_found",
    }

    assert required_keys.issubset(result.keys())

    assert result["compile_duration_seconds"] >= 0
    assert result["simulation_duration_seconds"] >= 0
