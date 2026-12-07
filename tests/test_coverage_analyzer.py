import pytest

from src.tools.coverage_analyzer import analyze_coverage


COUNTER_RTL = """
module counter (
    input logic clk,
    input logic rst,
    output logic [3:0] count
);

    always_ff @(posedge clk) begin
        if (rst)
            count <= 0;
        else
            count <= count + 1'b1;
    end

endmodule
"""


COMPLETE_COUNTER_TB = """
module tb_counter;

    reg clk = 0;
    reg rst = 0;
    wire [3:0] count;

    counter dut (
        .clk(clk),
        .rst(rst),
        .count(count)
    );

    initial begin

        // TC1: Reset at clock edge
        rst = 1'b1;

        @(posedge clk);
        #1;

        if (count !== 4'd0)
            $fatal(1, "Reset failed");

        rst = 1'b0;

        // TC2: Normal increment
        @(posedge clk);
        #1;

        if (count !== 4'd1)
            $fatal(1, "Increment 1 failed");

        @(posedge clk);
        #1;

        if (count !== 4'd2)
            $fatal(1, "Increment 2 failed");

        @(posedge clk);
        #1;

        if (count !== 4'd3)
            $fatal(1, "Increment 3 failed");

        // Continue counting until maximum value
        repeat (12) begin
            @(posedge clk);
            #1;
        end

        // TC3: Counter wraparound
        if (count !== 4'd15)
            $fatal(1, "Maximum value check");

        @(posedge clk);
        #1;

        if (count !== 4'd0)
            $fatal(1, "Wraparound failed");

        // TC4: Reach a nonzero state
        repeat (5) begin
            @(posedge clk);
            #1;
        end

        if (count !== 4'd5)
            $fatal(1, "Nonzero state check");

        // Assert reset between clock edges
        rst = 1'b1;
        #1;

        // Synchronous reset: value must not change before clock edge
        if (count !== 4'd5)
            $fatal(1, "Counter changed before clock edge");

        @(posedge clk);
        #1;

        if (count !== 4'd0)
            $fatal(1, "Reset during counting failed");

        // TC5: Reset held for multiple cycles
        repeat (2) begin
            @(posedge clk);
            #1;

            if (count !== 4'd0)
                $fatal(1, "Reset hold failed");
        end

        rst = 1'b0;

        $display("PASS: All tests passed");
        $finish;

    end

endmodule
"""


PARTIAL_COUNTER_TB = """
module tb_counter;

    reg clk = 0;
    reg rst = 0;
    wire [3:0] count;

    counter dut (
        .clk(clk),
        .rst(rst),
        .count(count)
    );

    initial begin

        rst = 1'b1;

        @(posedge clk);
        #1;

        if (count !== 4'd0)
            $fatal(1, "Reset failed");

        $finish;

    end

endmodule
"""


UNSUPPORTED_RTL = """
module combinational_logic (
    input logic a,
    input logic b,
    output logic y
);

    assign y = a & b;

endmodule
"""


def get_scenarios(result):
    return {
        scenario["scenario_id"]: scenario
        for scenario in result["scenarios"]
    }


def test_complete_counter_coverage():
    result = analyze_coverage(
        COUNTER_RTL,
        COMPLETE_COUNTER_TB,
    )

    assert result["design_type"] == "synchronous_reset_binary_counter"

    assert result["status"] == "complete"

    assert result["total_scenarios"] == 6

    assert result["covered_scenarios"] == 6

    assert result["score"] == 100.0

    scenarios = get_scenarios(result)

    expected_scenarios = {
        "reset_at_clock_edge",
        "normal_increment",
        "wraparound",
        "reset_during_counting",
        "reset_held",
        "synchronous_reset",
    }

    assert set(scenarios.keys()) == expected_scenarios

    for scenario in scenarios.values():
        assert scenario["covered"] is True
        assert scenario["evidence"]


def test_empty_testbench():
    result = analyze_coverage(
        COUNTER_RTL,
        "",
    )

    assert result["status"] == "insufficient"
    assert result["score"] == 0.0
    assert result["covered_scenarios"] == 0
    assert result["total_scenarios"] == 6


def test_partial_testbench():
    result = analyze_coverage(
        COUNTER_RTL,
        PARTIAL_COUNTER_TB,
    )

    assert result["status"] == "partial"
    assert result["score"] < 100.0
    assert result["covered_scenarios"] >= 1


def test_unsupported_design():
    result = analyze_coverage(
        UNSUPPORTED_RTL,
        COMPLETE_COUNTER_TB,
    )

    assert result["status"] == "not_supported"
    assert result["score"] is None
    assert result["total_scenarios"] == 0


def test_comments_only_testbench():
    testbench = """
    // This is a comment
    /* Another comment */
    """

    result = analyze_coverage(
        COUNTER_RTL,
        testbench,
    )

    assert result["status"] == "insufficient"
    assert result["score"] == 0.0
    assert result["covered_scenarios"] == 0


def test_reviewer_compatibility():
    result = analyze_coverage(
        COUNTER_RTL,
        COMPLETE_COUNTER_TB,
    )

    required_keys = {
        "design_type",
        "status",
        "summary",
        "score",
        "scenarios",
        "covered_scenarios",
        "total_scenarios",
    }

    assert required_keys.issubset(result.keys())


def test_wraparound_requires_no_intervening_reset():
    testbench = """
    module tb;

        reg clk;
        reg rst;
        reg [3:0] count;

        initial begin

            if (count !== 4'd15)
                $fatal(1, "Maximum check");

            rst = 1'b1;

            @(posedge clk);
            #1;

            if (count !== 4'd0)
                $fatal(1, "Reset check");

        end

    endmodule
    """

    result = analyze_coverage(
        COUNTER_RTL,
        testbench,
    )

    scenarios = get_scenarios(result)

    assert scenarios["wraparound"]["covered"] is False
