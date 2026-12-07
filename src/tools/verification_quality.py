
def evaluate_verification_quality(state: dict) -> dict:
    """
    Evaluate the quality of the latest automatically repaired testbench.

    This gate is independent of RTL linting and simulation.
    It does not claim formal verification or prove coverage.
    """

    history = state.get("repair_analysis_history", [])

    if not history:
        return {
            "quality_status": "passed",
            "quality_review": (
                "No automatic repairs were performed. "
                "No repair-related quality warnings were recorded."
            ),
            "quality_errors": [],
            "quality_warnings": [],
        }

    # Evaluate the final repair, not obsolete intermediate repairs.
    latest = history[-1]
    validation = latest.get("validation", {})

    errors = validation.get("errors", [])
    warnings = validation.get("warnings", [])

    if errors:
        status = "failed"
    elif warnings:
        status = "warning"
    else:
        status = "passed"

    if status == "failed":
        review = (
            "The latest testbench repair has structural validation "
            "errors. Simulation results must not be treated as "
            "sufficient evidence of verification quality."
        )
    elif status == "warning":
        review = (
            "Simulation may have passed, but the latest testbench "
            "repair triggered quality warnings. Review the changes "
            "before accepting the verification result."
        )
    else:
        review = (
            "The latest testbench repair passed the available "
            "structural and heuristic quality checks."
        )

    return {
        "quality_status": status,
        "quality_review": review,
        "quality_errors": errors,
        "quality_warnings": warnings,
    }
