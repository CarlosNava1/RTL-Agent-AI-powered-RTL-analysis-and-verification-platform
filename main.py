
from datetime import datetime, timezone
from uuid import uuid4

from src.graph.workflow import build_graph


def main():

    print("=" * 60)
    print("RTL-AGENT - AUTONOMOUS RTL VERIFICATION SYSTEM")
    print("=" * 60)

    rtl_code = """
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

    # Unique execution metadata
    run_id = (
        datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        + "_"
        + uuid4().hex[:8]
    )

    started_at = datetime.now(timezone.utc).isoformat()

    # Initial LangGraph state
    initial_state = {
        # Execution metadata
        "run_id": run_id,
        "started_at": started_at,
        "report_json_path": "",
        "report_markdown_path": "",

        # Original RTL
        "rtl_code": rtl_code,

        # RTL analysis
        "analysis": "",

        # Verification planning
        "verification_plan": {},
        "verification_plan_status": "not_evaluated",
        "verification_plan_summary": "",

        # Verilator
        "lint_output": "",
        "lint_success": False,

        # Testbench
        "testbench": "",
        "testbench_history": [],

        # Simulation
        "simulation_compile_success": False,
        "simulation_success": False,
        "simulation_output": "",
        "simulation_history": [],

        # Automatic debugging
        "retry_count": 0,
        "max_debug_attempts": 3,
        "debug_history": [],
        "repair_analysis_history": [],
        "inject_testbench_error": False,

        # Verification coverage
        "coverage_status": "not_evaluated",
        "coverage_score": 0.0,
        "coverage_summary": "",
        "coverage_scenarios": [],
        "coverage_details": {},

        # Verification traceability
        "traceability_status": "not_evaluated",
        "traceability_summary": "",
        "traceability_scenarios": [],
        "traceability_details": {},

        # Verification quality gate
        "quality_status": "not_evaluated",
        "quality_review": "",
        "quality_errors": [],
        "quality_warnings": [],

        # Final review
        "review": "",
        "status": "initialized",
    }

    print(f"\n[Main] Run ID: {run_id}")
    print("[Main] Building LangGraph workflow...")

    graph = build_graph()

    print("[Main] Starting RTL verification...\n")

    result = graph.invoke(initial_state)

    # Display results
    print("\n" + "=" * 60)
    print("RTL-AGENT RESULTS")
    print("=" * 60)

    print("\nANALYSIS:")
    print(result.get("analysis", "No analysis available."))

    print("\nVERIFICATION PLAN:")
    print(
        result.get(
            "verification_plan_summary",
            "No verification plan available."
        )
    )

    verification_plan = result.get("verification_plan", {})
    planned_scenarios = verification_plan.get("scenarios", [])

    print(f"Planned scenarios: {len(planned_scenarios)}")

    print("\nVERILATOR:")
    print(result.get("lint_output", "No lint output."))

    print("\nSIMULATION:")
    print(
        "Compilation:",
        result.get("simulation_compile_success", False)
    )
    print(
        "Execution:",
        result.get("simulation_success", False)
    )

    print("\nSIMULATION OUTPUT:")
    print(result.get("simulation_output", ""))

    # Verification quality
    print("\n" + "=" * 60)
    print("VERIFICATION QUALITY")
    print("=" * 60)

    print("Status:", result.get("quality_status", "not_evaluated"))
    print(result.get("quality_review", ""))

    quality_errors = result.get("quality_errors", [])
    quality_warnings = result.get("quality_warnings", [])

    if quality_errors:
        print("\nQuality errors:")
        for error in quality_errors:
            print(f"- {error}")

    if quality_warnings:
        print("\nQuality warnings:")
        for warning in quality_warnings:
            print(f"- {warning}")

    # Verification coverage
    print("\n" + "=" * 60)
    print("VERIFICATION COVERAGE")
    print("=" * 60)

    print("Status:", result.get("coverage_status", "not_evaluated"))
    print("Score:", result.get("coverage_score", 0.0))
    print(result.get("coverage_summary", ""))

    # Verification traceability
    print("\n" + "=" * 60)
    print("VERIFICATION TRACEABILITY")
    print("=" * 60)

    print(
        "Status:",
        result.get("traceability_status", "not_evaluated")
    )
    print(result.get("traceability_summary", ""))

    traceability_details = result.get("traceability_details", {})

    print(
        "Traceable scenarios:",
        f"{traceability_details.get('traceable_scenarios', 0)}/"
        f"{traceability_details.get('planned_scenarios', 0)}"
    )

    print(
        "Incomplete scenarios:",
        traceability_details.get("incomplete_scenarios", 0)
    )

    print(
        "Missing scenarios:",
        traceability_details.get("missing_scenarios", 0)
    )

    for scenario in result.get("traceability_scenarios", []):
        print(
            f"- {scenario.get('id', 'N/A')}: "
            f"{scenario.get('name', 'Unnamed')} "
            f"[{scenario.get('status', 'unknown')}]"
        )

    # Debug information
    print("\n" + "=" * 60)
    print("DEBUG INFORMATION")
    print("=" * 60)

    print("\nREPAIR ATTEMPTS:")
    print(
        f"{result.get('retry_count', 0)}/"
        f"{result.get('max_debug_attempts', 3)}"
    )

    print("\nDEBUG HISTORY:")

    debug_history = result.get("debug_history", [])

    if debug_history:
        for entry in debug_history:
            print(f"- {entry}")
    else:
        print("No repairs were necessary.")

    # Final review
    print("\n" + "=" * 60)
    print("FINAL REVIEW")
    print("=" * 60)

    print(result.get("review", "No review available."))

    print("\nFINAL STATUS:")
    print(result.get("status", "unknown"))

    # Generated reports
    print("\n" + "=" * 60)
    print("GENERATED REPORTS")
    print("=" * 60)

    print(
        "JSON:",
        result.get("report_json_path", "Not generated")
    )
    print(
        "Markdown:",
        result.get("report_markdown_path", "Not generated")
    )

    print("\n" + "=" * 60)


if __name__ == "__main__":
    main()
