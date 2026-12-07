
from src.tools.verification_traceability import (
    analyze_verification_traceability,
)


def make_plan():
    return {
        "scenarios": [
            {
                "id": "TC001",
                "name": "Synchronous reset",
                "priority": "high",
            },
            {
                "id": "TC002",
                "name": "Counter increment",
                "priority": "high",
            },
        ]
    }


def test_complete_traceability():
    testbench = """
    // SCENARIO: TC001
    @(negedge clk);
    rst = 1'b1;
    @(posedge clk);
    check_now(4'b0000, "Reset");
    // END_SCENARIO: TC001

    // SCENARIO: TC002
    rst = 1'b0;
    @(posedge clk);
    check_now(4'b0001, "Increment");
    // END_SCENARIO: TC002
    """

    result = analyze_verification_traceability(
        make_plan(),
        testbench,
    )

    assert result["traceability_status"] == "complete"
    assert result["traceability_details"]["traceable_scenarios"] == 2


def test_missing_scenario_marker():
    testbench = """
    // SCENARIO: TC001
    @(posedge clk);
    check_now(4'b0000, "Reset");
    // END_SCENARIO: TC001
    """

    result = analyze_verification_traceability(
        make_plan(),
        testbench,
    )

    assert result["traceability_status"] == "partial"

    assert result["traceability_scenarios"][1]["status"] == "missing"


def test_scenario_without_check():
    testbench = """
    // SCENARIO: TC001
    rst = 1'b1;
    @(posedge clk);
    // END_SCENARIO: TC001

    // SCENARIO: TC002
    rst = 1'b0;
    @(posedge clk);
    check_now(4'b0001, "Increment");
    // END_SCENARIO: TC002
    """

    result = analyze_verification_traceability(
        make_plan(),
        testbench,
    )

    assert result["traceability_status"] == "partial"
    assert result["traceability_scenarios"][0]["status"] == "incomplete"
    assert result["traceability_scenarios"][0]["has_check"] is False


def test_empty_plan():
    result = analyze_verification_traceability(
        {"scenarios": []},
        "module tb; endmodule",
    )

    assert result["traceability_status"] == "not_evaluated"


def test_empty_testbench():
    result = analyze_verification_traceability(
        make_plan(),
        "",
    )

    assert result["traceability_status"] == "insufficient"
    assert result["traceability_details"]["missing_scenarios"] == 2
