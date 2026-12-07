
import re

from langchain_core.messages import SystemMessage, HumanMessage

from src.graph.state import RTLAgentState
from src.agents.llm import get_llm
from src.agents.rtl_context import (
    build_rtl_context,
    build_structural_context,
)
from src.tools.testbench_analysis import analyze_repair


def clean_testbench(response: str) -> str:
    """Remove Markdown fences if the LLM returns them."""

    response = response.strip()

    match = re.search(
        r"```(?:systemverilog|verilog|sv)?\s*(.*?)```",
        response,
        re.DOTALL | re.IGNORECASE,
    )

    if match:
        response = match.group(1).strip()

    return response


def debug_testbench(state: RTLAgentState) -> dict:
    """
    Diagnose simulation failures and generate a repaired testbench.

    A repair is accepted only if the repair validator considers
    it valid and it is not identical to the previous testbench.
    """

    attempt = state.get("retry_count", 0) + 1
    max_attempts = state.get("max_debug_attempts", 3)

    print(
        f"[Debug Agent] Repair attempt "
        f"{attempt}/{max_attempts}..."
    )

    llm = get_llm()

    # --------------------------------------------------
    # Complete RTL project context
    # --------------------------------------------------

    rtl_context = build_rtl_context(state)
    structural_context = build_structural_context(state)

    # --------------------------------------------------
    # System prompt
    # --------------------------------------------------

    system_prompt = """
You are an expert RTL verification and SystemVerilog debugging engineer.

Your task is to debug and repair a SystemVerilog testbench.

You will receive:
1. The complete original RTL project.
2. Structural analysis and module hierarchy.
3. The current testbench.
4. The latest compiler or simulation diagnostics.
5. The history of previous simulation attempts.
6. Previous repair information.
7. Previous repair validation results.

Your responsibilities:

- Identify the root cause of the error.
- Correct the testbench.
- Preserve all original verification objectives.
- Ensure the DUT is instantiated correctly.
- Instantiate the configured top-level module.
- Consider all source files and hierarchical connections.
- Never assign values to DUT output signals.
- Only drive DUT input signals.
- Respect signal widths and signedness.
- Avoid race conditions around clock edges.
- Use SystemVerilog compatible with Icarus Verilog -g2012.
- Include self-checking tests.
- Print exactly "PASS: All tests passed" if all tests pass.
- Print FAIL and use $fatal(1, ...) when a test fails.

IMPORTANT:

- Do not modify the original RTL.
- Do not invent module ports.
- Do not remove tests just to make the simulation pass.
- Do not hide functional failures.
- Do not weaken assertions to obtain a passing result.
- Preserve the intended behavior being verified.
- Consider previous failed attempts to avoid repeating the same mistake.
- If a previous repair was identical to the previous testbench,
  make a meaningful correction this time.
- If a previous repair weakened the testbench, restore the
  missing verification checks.
- Do not merely change comments or whitespace to simulate a repair.
- Preserve all SCENARIO markers and their verification objectives.
- Do not remove initialization or reset sequences.
- Do not change expected values just to make tests pass.
- Do not change the original RTL source files.
- Do not replace the top-level DUT with an internal module.

Return ONLY the complete corrected SystemVerilog testbench.
Do not include explanations or Markdown code fences.
"""

    # --------------------------------------------------
    # Previous repair history
    # --------------------------------------------------

    debug_history = "\n".join(
        state.get("debug_history", [])
    )

    repair_history_text = "\n".join(
        str(entry)
        for entry in state.get("repair_analysis_history", [])
    )

    # --------------------------------------------------
    # Complete simulation history
    # --------------------------------------------------

    simulation_attempts = []

    for entry in state.get("simulation_history", []):
        simulation_attempts.append(
            f"""
Attempt: {entry.get("attempt")}
Phase: {entry.get("phase")}
Compilation successful: {entry.get("compile_success")}
Simulation successful: {entry.get("simulation_success")}

Diagnostics:
{entry.get("output", "")}
"""
        )

    simulation_history_text = (
        "\n".join(simulation_attempts)
        if simulation_attempts
        else "No previous simulation attempts."
    )

    # --------------------------------------------------
    # Verification plan
    # --------------------------------------------------

    verification_plan = state.get("verification_plan", {})

    # --------------------------------------------------
    # Human prompt
    # --------------------------------------------------

    human_prompt = f"""
COMPLETE ORIGINAL RTL PROJECT:

{rtl_context}

STRUCTURAL ANALYSIS:

{structural_context}

VERIFICATION PLAN:

{verification_plan}

CURRENT TESTBENCH:

{state.get("testbench", "")}

LATEST COMPILATION / SIMULATION DIAGNOSTICS:

{state.get("simulation_output", "")}

COMPLETE SIMULATION HISTORY:

{simulation_history_text}

PREVIOUS DEBUG HISTORY:

{debug_history if debug_history else "No previous repair attempts."}

PREVIOUS REPAIR ANALYSIS:

{repair_history_text if repair_history_text else "No previous repair analysis."}

This is repair attempt {attempt} of {max_attempts}.

Diagnose the error using the complete RTL project and return
the complete corrected testbench.

Preserve all planned scenarios and their explicit checks.
Do not modify RTL source files.
"""

    response = llm.invoke([
        SystemMessage(content=system_prompt),
        HumanMessage(content=human_prompt),
    ])

    repaired_testbench = clean_testbench(response.content)

    if not repaired_testbench:
        raise ValueError(
            "Debug Agent returned an empty testbench."
        )

    # --------------------------------------------------
    # Analyze generated repair
    # --------------------------------------------------

    previous_testbench = state.get("testbench", "")

    repair_analysis = analyze_repair(
        previous_testbench,
        repaired_testbench,
    )

    failed_attempt = state.get("retry_count", 0)

    validation = repair_analysis["validation"]

    # --------------------------------------------------
    # Record repair analysis
    # --------------------------------------------------

    repair_entry = {
        "repair_attempt": attempt,
        "triggered_by_simulation_attempt": failed_attempt,
        "unchanged": repair_analysis["unchanged"],
        "similarity": repair_analysis["similarity"],
        "added_lines": repair_analysis["added_lines"],
        "removed_lines": repair_analysis["removed_lines"],
        "previous_checks": repair_analysis["previous_checks"],
        "candidate_checks": repair_analysis["candidate_checks"],
        "previous_fatals": repair_analysis["previous_fatals"],
        "candidate_fatals": repair_analysis["candidate_fatals"],
        "validation": validation,
        "diff": repair_analysis["diff"],
    }

    repair_analysis_history = state.get(
        "repair_analysis_history", []
    ).copy()

    repair_analysis_history.append(repair_entry)

    # --------------------------------------------------
    # Record debug history
    # --------------------------------------------------

    debug_entry = (
        f"Repair {attempt}/{max_attempts}: "
        f"DeepSeek generated a testbench after simulation "
        f"attempt {failed_attempt}. "
        f"Unchanged: {repair_analysis['unchanged']}. "
        f"Similarity: {repair_analysis['similarity']}. "
        f"Validation: {validation['valid']}. "
        f"Errors: {validation['errors']}. "
        f"Warnings: {validation['warnings']}."
    )

    debug_history = state.get(
        "debug_history", []
    ).copy()

    debug_history.append(debug_entry)

    print(
        "[Debug Agent] Repair analysis: "
        f"unchanged={repair_analysis['unchanged']}, "
        f"similarity={repair_analysis['similarity']}, "
        f"valid={validation['valid']}"
    )

    for warning in validation["warnings"]:
        print(f"[Repair Validator] WARNING: {warning}")

    for error in validation["errors"]:
        print(f"[Repair Validator] ERROR: {error}")

    # --------------------------------------------------
    # Accept or reject repair
    # --------------------------------------------------

    repair_accepted = (
        validation["valid"]
        and not repair_analysis["unchanged"]
    )

    if not repair_accepted:

        print(
            "[Debug Agent] REPAIR REJECTED. "
            "Previous testbench preserved."
        )

        return {
            "testbench": previous_testbench,
            "retry_count": attempt,
            "debug_history": debug_history,
            "repair_analysis_history": repair_analysis_history,
            "status": "repair_rejected",
        }

    print("[Debug Agent] Testbench repair accepted.")

    return {
        "testbench": repaired_testbench,
        "retry_count": attempt,
        "debug_history": debug_history,
        "repair_analysis_history": repair_analysis_history,
        "status": "testbench_repaired",
    }
