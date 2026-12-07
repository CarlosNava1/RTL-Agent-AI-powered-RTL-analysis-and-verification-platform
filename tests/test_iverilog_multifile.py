
import shutil

import pytest

from src.tools.iverilog_multifile import run_iverilog_files


pytestmark = pytest.mark.skipif(
    not shutil.which("iverilog") or not shutil.which("vvp"),
    reason="Icarus Verilog is not installed",
)


def test_multifile_hierarchical_benchmark():
    result = run_iverilog_files(
        source_files=[
            "examples/benchmark_hierarchy/counter.sv",
            "examples/benchmark_hierarchy/comparator.sv",
            "examples/benchmark_hierarchy/system_top.sv",
        ],
        testbench="""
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
        // Keep reset active through the first rising edge.
        #12;
        rst_n = 1;
        enable = 1;

        // Wait for five counter increments.
        repeat (5) @(posedge clk);
        #1;

        if (count !== 4'd5)
            $fatal(
                1,
                "FAIL: Expected count=5, got %0d",
                count
            );

        if (reached !== 1'b1)
            $fatal(
                1,
                "FAIL: Comparator did not trigger at threshold=5"
            );

        $display("PASS: Multi-file hierarchy verified");
        $display("Final count=%0d reached=%0b", count, reached);

        $finish;
    end

endmodule
""",
    )

    assert result["compile_success"] is True, result["output"]
    assert result["execution_success"] is True, result["output"]
    assert result["verification_passed"] is True, result["output"]
    assert result["status"] == "passed"
