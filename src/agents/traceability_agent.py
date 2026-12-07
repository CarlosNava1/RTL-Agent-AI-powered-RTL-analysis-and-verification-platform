
from src.graph.state import RTLAgentState
from src.tools.verification_traceability import (
    analyze_verification_traceability,
)


def analyze_traceability(state: RTLAgentState) -> dict:
    """
    Analyze traceability between the verification plan
    and the final testbench.

    This node runs after simulation and therefore analyzes
    the latest testbench, including any automatic repairs.
    """

    print("[Traceability Agent] Analyzing testbench traceability...")

    verification_plan = state.get("verification_plan") or {}
    testbench = state.get("testbench", "")

    result = analyze_verification_traceability(
        verification_plan,
        testbench,
    )

    status = result["traceability_status"]
    details = result["traceability_details"]

    print(
        f"[Traceability Agent] Status: {status}"
    )

    print(
        "[Traceability Agent] "
        f"Traceable: {details['traceable_scenarios']}/"
        f"{details['planned_scenarios']}"
    )

    print(
        "[Traceability Agent] "
        f"Incomplete: {details['incomplete_scenarios']}, "
        f"Missing: {details['missing_scenarios']}"
    )

    return result
