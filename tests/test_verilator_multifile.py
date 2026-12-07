
import shutil

import pytest

from src.tools.verilator_multifile import run_verilator_files


pytestmark = pytest.mark.skipif(
    not shutil.which("verilator"),
    reason="Verilator is not installed",
)


def test_multifile_hierarchical_benchmark():
    result = run_verilator_files(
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
        #12;
        rst_n = 1;
        enable = 1;

        repeat (5) @(posedge clk);
        #1;

        if (count !== 4'd5)
            $fatal(1, "FAIL: Expected count=5, got %0d", count);

        if (reached !== 1'b1)
            $fatal(1, "FAIL: Comparator did not trigger");

        $display("PASS: Verilator multi-file hierarchy verified");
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


def test_rejects_empty_source_files():
    with pytest.raises(ValueError):
        run_verilator_files(
            source_files=[],
            testbench="module tb; endmodule",
        )


def test_rejects_empty_testbench():
    with pytest.raises(ValueError):
        run_verilator_files(
            source_files=[
                "examples/benchmark_hierarchy/counter.sv"
            ],
            testbench="",
        )


def test_rejects_invalid_timeout():
    with pytest.raises(ValueError):
        run_verilator_files(
            source_files=[
                "examples/benchmark_hierarchy/counter.sv"
            ],
            testbench="module tb; endmodule",
            timeout=0,
        )


def test_rejects_missing_source():
    with pytest.raises(FileNotFoundError):
        run_verilator_files(
            source_files=["missing_file.sv"],
            testbench="module tb; endmodule",
        )


def test_rejects_missing_testbench_module():
    with pytest.raises(ValueError):
        run_verilator_files(
            source_files=[
                "examples/benchmark_hierarchy/counter.sv"
            ],
            testbench="initial $finish;",
        )
