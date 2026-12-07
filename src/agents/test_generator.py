
import json
import re

from langchain_core.messages import SystemMessage, HumanMessage

from src.graph.state import RTLAgentState
from src.agents.llm import get_llm
from src.agents.rtl_context import (
    build_rtl_context,
    build_structural_context,
)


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


def validate_scenario_markers(testbench: str, verification_plan: dict) -> None:
    """Check that every planned scenario has a corresponding block."""

    scenarios = verification_plan.get("scenarios", [])

    for scenario in scenarios:
        scenario_id = scenario["id"]

        start_marker = f"// SCENARIO: {scenario_id}"
        end_marker = f"// END_SCENARIO: {scenario_id}"

        if testbench.count(start_marker) != 1:
            raise ValueError(
                f"Testbench must contain exactly one start marker "
                f"for {scenario_id}."
            )

        if testbench.count(end_marker) != 1:
            raise ValueError(
                f"Testbench must contain exactly one end marker "
                f"for {scenario_id}."
            )

        start = testbench.find(start_marker)
        end = testbench.find(end_marker)

        if end <= start:
            raise ValueError(
                f"Scenario markers are incorrectly ordered for {scenario_id}."
            )

        block = testbench[start + len(start_marker):end]

        if not block.strip():
            raise ValueError(
                f"Scenario {scenario_id} has an empty testbench block."
            )


def generate_testbench(state: RTLAgentState) -> dict:

    print("[Test Generator] Generating testbench with DeepSeek...")

    llm = get_llm()

    verification_plan = state.get("verification_plan", {})

    if not verification_plan:
        raise ValueError(
            "Test Generator cannot run without a verification plan."
        )

    rtl_context = build_rtl_context(state)
    structural_context = build_structural_context(state)

    verification_plan_text = json.dumps(
        verification_plan,
        indent=2,
        ensure_ascii=False,
    )

    system_prompt = """
You are an expert hardware verification engineer specializing
in SystemVerilog, RTL design, and digital hardware validation.

Your task is to generate a complete, self-checking SystemVerilog
testbench for the supplied RTL project.

The RTL project may contain multiple source files, modules,
and hierarchical connections.

You will receive:

1. The complete original RTL project.
2. A static structural analysis.
3. A structured verification plan.

The verification plan defines the scenarios that must be tested.

GENERAL REQUIREMENTS:

1. Inspect all RTL source files.
2. Identify the configured top-level module.
3. Identify the actual top-level ports.
4. Understand the hierarchy and child module connections.
5. Instantiate the top-level DUT correctly.
6. Generate a clock when required.
7. Apply the appropriate reset sequence.
8. Test the normal functionality of the design.
9. Test applicable boundary conditions.
10. Include self-checking assertions or explicit comparisons.
11. Print PASS or FAIL.
12. Finish the simulation with $finish.
13. Name the testbench module using the prefix tb_.
14. Ensure compatibility with Icarus Verilog -g2012.

HIERARCHICAL DESIGN REQUIREMENTS:

- Instantiate the configured top-level module, not an arbitrary
  internal module.
- Connect every required top-level input.
- Observe the top-level outputs.
- Do not drive internal child-module signals directly.
- Do not invent hierarchy or port connections.
- Consider the interaction between interconnected modules.
- Use internal hierarchy references only when justified by the RTL
  and necessary for a specific check.
- The testbench must work with all supplied RTL source files.

PASS/FAIL REQUIREMENTS:

- The final successful simulation must print exactly:
  PASS: All tests passed

- If any test fails:
  - Print a message containing FAIL.
  - Terminate with $fatal(1, ...).

- Never print the PASS message before all checks have completed.

SYSTEMVERILOG RULES:

- Never assign values to DUT output signals.
- DUT outputs must only be observed and checked.
- Only drive DUT input signals from the testbench.
- Do not initialize DUT output signals.
- Initialize all DUT inputs before starting verification.
- Use the correct reset polarity and timing.
- Respect signal widths and signedness.
- Use nonblocking assignments in sequential reference models
  when appropriate.
- Avoid race conditions around clock edges.
- Use #1 or another suitable sampling delay after a rising edge
  when necessary.
- Use begin/end around all multi-statement if/else branches.
- Avoid unsupported simulator features.
- Do not invent ports, signals, or design behavior.

VERIFICATION PLAN REQUIREMENTS:

1. Read the complete verification plan.
2. Inspect every scenario.
3. Determine whether each scenario is applicable to the actual RTL.
4. Implement every applicable scenario.
5. Do not invent functionality to satisfy a scenario.
6. Do not silently omit a relevant scenario.
7. Use the specified stimulus sequence where appropriate.
8. Implement the expected behavior using an independent
   reference model when possible.
9. Compare expected values against actual DUT outputs.
10. Every scenario must contain an explicit check.
11. A stimulus sequence without a corresponding check
    is not sufficient verification.
12. Do not claim that a scenario is verified if it is not checked.

COUNTER-SPECIFIC REQUIREMENTS:

For a synchronous-reset binary counter, include applicable tests for:

1. Reset assertion at a clock edge.
2. Normal increment.
3. Modulo wraparound.
4. Reset during counting.
5. Reset held for multiple cycles.
6. Synchronous reset behavior between clock edges.

Only apply these scenarios when relevant to the RTL.

Do not assume:

- That every design is a counter.
- That every design has a reset.
- That reset is synchronous.
- That reset is active-high.
- That every output is registered.

Determine actual behavior from the RTL.

RESET REQUIREMENTS:

- Inspect the sensitivity list of sequential blocks.
- Distinguish synchronous and asynchronous reset.
- Determine reset polarity.
- Check reset behavior at the correct clock edge.
- For synchronous reset, verify that asserting reset between
  edges does not immediately change the registered output.
- For asynchronous reset, verify its actual asynchronous behavior.
- Ensure the reference model is updated correctly after reset.

VERIFICATION TRACEABILITY REQUIREMENTS:

The verification plan contains uniquely identified scenarios.

For EVERY scenario in the verification plan:

1. Create a separate testbench section.
2. Use the exact scenario ID provided by the plan.
3. Mark the beginning of the section using:
   // SCENARIO: TC001

4. Mark the end of the section using:
   // END_SCENARIO: TC001

5. Replace TC001 with the actual scenario ID.

6. Include the scenario stimulus inside its section.
7. Include the corresponding expected-value checks inside it.
8. Every scenario must contain an explicit DUT output check.
9. Do not create empty scenario sections.
10. Do not invent scenario IDs.
11. Do not omit applicable scenarios.
12. Markers must be valid SystemVerilog comments.
13. Do not place scenario checks outside their corresponding blocks.
14. A marker alone does not constitute verification.
15. Keep the testbench compilable with Icarus Verilog -g2012.

TEST QUALITY:

- Prefer meaningful independent checks.
- Do not use redundant comparisons merely to increase
  the apparent number of checks.
- Do not weaken a test to make the simulation pass.
- Do not omit a failing test.
- Do not replace exact expected-value checks with weaker
  conditions.
- Keep the testbench readable and structured.
- Ensure every test has a clear verification objective.
- Use expected-value comparisons rather than checking only
  that an output is not unknown.

FINAL VALIDATION:

Before returning the testbench, check that:

- The DUT instance uses the actual top-level module and ports.
- All driven signals are DUT inputs.
- All variables are declared.
- Clock and reset sequences are valid.
- The expected-value model is synchronized with the DUT.
- All applicable verification scenarios have explicit checks.
- Every scenario has its required markers.
- The PASS message is printed only after every check passes.
- The code is compatible with Icarus Verilog -g2012.

OUTPUT FORMAT:

Return ONLY the complete SystemVerilog testbench.

Do not include explanations.
Do not include Markdown code fences.
Do not include text before or after the SystemVerilog code.
"""

    human_prompt = f"""
COMPLETE RTL PROJECT:

{rtl_context}

STRUCTURAL ANALYSIS:

{structural_context}

ADDITIONAL RTL ANALYSIS:

{state.get("analysis", "")}

STRUCTURED VERIFICATION PLAN:

{verification_plan_text}

VERIFICATION OBJECTIVE:

Generate a complete self-checking SystemVerilog testbench
that verifies the actual behavior of this RTL project.

For every applicable scenario in the verification plan:

1. Apply the specified stimulus.
2. Calculate the expected result.
3. Update the reference model correctly.
4. Compare the expected result against the DUT output.
5. Include a meaningful failure message.
6. Use $fatal if the comparison fails.

TRACEABILITY:

Use every scenario ID exactly as specified.

Organize the testbench into explicit scenario blocks:

// SCENARIO: TC001

... stimulus and checks ...

// END_SCENARIO: TC001

Each block must contain its own stimulus and corresponding
self-checking comparisons.

Do not omit scenarios or fabricate evidence.

IMPORTANT:

- Follow the actual RTL, not assumptions.
- Instantiate the configured top-level module.
- Consider all source files and hierarchical connections.
- Do not invent functionality.
- Do not silently omit scenarios.
- Do not weaken expected-value checks.
- Respect the limitations described in the plan.
- Do not count stimulus without an explicit output check.

Generate the complete SystemVerilog testbench now.
"""

    response = llm.invoke([
        SystemMessage(content=system_prompt),
        HumanMessage(content=human_prompt),
    ])

    testbench = clean_testbench(response.content)

    if not testbench:
        raise ValueError(
            "Test Generator returned an empty testbench."
        )

    if not re.search(
        r"\bmodule\s+tb_\w+",
        testbench,
        re.IGNORECASE,
    ):
        raise ValueError(
            "Generated testbench does not contain a module "
            "whose name starts with tb_."
        )

    if not re.search(
        r"\bendmodule\b",
        testbench,
        re.IGNORECASE,
    ):
        raise ValueError(
            "Generated testbench is missing endmodule."
        )

    if "PASS: All tests passed" not in testbench:
        raise ValueError(
            "Generated testbench is missing the required PASS marker."
        )

    if "$fatal" not in testbench:
        raise ValueError(
            "Generated testbench does not contain $fatal checks."
        )

    validate_scenario_markers(testbench, verification_plan)

    print(
        "[Test Generator] Testbench generated "
        "and basic checks passed."
    )

    previous_history = state.get("testbench_history", [])

    return {
        "testbench": testbench,
        "testbench_history": previous_history + [
            {
                "generation": len(previous_history) + 1,
                "testbench": testbench,
                "generator": "DeepSeek",
                "verification_plan": verification_plan,
            }
        ],
        "status": "testbench_generated",
    }
