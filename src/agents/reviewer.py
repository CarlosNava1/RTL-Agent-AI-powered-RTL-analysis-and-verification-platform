
from src.graph.state import RTLAgentState
from src.tools.verification_quality import evaluate_verification_quality
from src.tools.coverage_analyzer import analyze_coverage


def review_results(state: RTLAgentState) -> dict:
    print("[Reviewer] Evaluating verification results...")

    retry_count = state.get("retry_count", 0)
    max_attempts = state.get("max_debug_attempts", 3)

    quality = evaluate_verification_quality(state)

    coverage = analyze_coverage(
        state.get("rtl_code", ""),
        state.get("testbench", ""),
    )

    quality_status = quality["quality_status"]
    quality_review = quality["quality_review"]

    coverage_status = coverage["status"]
    coverage_review = coverage["summary"]

    traceability_status = state.get(
        "traceability_status",
        "not_evaluated",
    )
    traceability_summary = state.get(
        "traceability_summary",
        "Traceability was not evaluated.",
    )

    if not state["lint_success"]:
        status = "lint_failed"
        review = (
            "RTL lint failed.\n"
            "Review Verilator diagnostics."
        )

    elif not state["simulation_compile_success"]:
        status = "compilation_failed"
        review = (
            "Testbench compilation failed.\n"
            "Review Icarus Verilog diagnostics."
        )

    elif not state["simulation_success"]:
        status = "simulation_failed"
        review = (
            "Simulation did not pass verification.\n"
            "Review the simulation output."
        )

    elif quality_status == "failed":
        status = "verification_quality_failed"
        review = (
            "RTL lint passed.\n"
            "Testbench compilation passed.\n"
            "Simulation passed, but the latest testbench repair "
            "failed structural quality validation.\n"
            f"{quality_review}"
        )

    elif (
        quality_status == "warning"
        or coverage_status in ("partial", "insufficient")
        or traceability_status in ("partial", "insufficient")
    ):
        status = "verification_passed_with_warnings"
        review = (
            "RTL lint passed.\n"
            "Testbench compilation passed.\n"
            "Simulation passed all explicit checks.\n"
            "Verification quality, coverage or traceability "
            "warnings were detected.\n"
            f"{quality_review}\n"
            f"{coverage_review}\n"
            f"{traceability_summary}"
        )

    else:
        status = "verification_passed"
        review = (
            "RTL lint passed.\n"
            "Testbench compilation passed.\n"
            "Simulation passed all explicit checks.\n"
            f"{quality_review}\n"
            f"{coverage_review}\n"
            f"{traceability_summary}"
        )

    if status not in (
        "verification_passed",
        "verification_passed_with_warnings",
    ) and retry_count >= max_attempts:
        review += (
            f"\nMaximum debug attempts reached: "
            f"{retry_count}/{max_attempts}."
        )

    review += (
        f"\nAutomatic repair attempts: "
        f"{retry_count}/{max_attempts}."
    )

    review += f"\nVerification quality: {quality_status}."
    review += f"\nCoverage analysis: {coverage_status}."
    review += f"\nTraceability analysis: {traceability_status}."

    if quality["quality_errors"]:
        review += "\nQuality errors:"
        for error in quality["quality_errors"]:
            review += f"\n- {error}"

    if quality["quality_warnings"]:
        review += "\nQuality warnings:"
        for warning in quality["quality_warnings"]:
            review += f"\n- {warning}"

    if coverage["status"] in ("partial", "insufficient"):
        review += "\nCoverage scenarios not detected:"

        for scenario in coverage["scenarios"]:
            if not scenario["covered"]:
                review += (
                    f"\n- {scenario['name']}: "
                    f"{scenario['evidence']}"
                )

    traceability_scenarios = state.get(
        "traceability_scenarios",
        [],
    )

    if traceability_status in ("partial", "insufficient"):
        review += "\nTraceability scenarios requiring attention:"

        for scenario in traceability_scenarios:
            if scenario["status"] != "traceable":
                review += (
                    f"\n- {scenario['id']} "
                    f"({scenario['name']}): "
                    f"{scenario['evidence']}"
                )

    print(f"[Reviewer] Verification quality: {quality_status}")
    print(f"[Reviewer] Coverage status: {coverage_status}")
    print(f"[Reviewer] Traceability status: {traceability_status}")

    if coverage["score"] is not None:
        print(
            f"[Reviewer] Static coverage estimate: "
            f"{coverage['score']}%"
        )

    print(f"[Reviewer] Final status: {status}")

    return {
        "review": review,
        "status": status,

        "quality_status": quality_status,
        "quality_review": quality_review,
        "quality_errors": quality["quality_errors"],
        "quality_warnings": quality["quality_warnings"],

        "coverage_status": coverage_status,
        "coverage_score": coverage["score"],
        "coverage_summary": coverage_review,
        "coverage_scenarios": coverage["scenarios"],
        "coverage_details": coverage,

        "traceability_status": traceability_status,
        "traceability_summary": traceability_summary,
        "traceability_scenarios": traceability_scenarios,
        "traceability_details": state.get(
            "traceability_details",
            {},
        ),
    }

