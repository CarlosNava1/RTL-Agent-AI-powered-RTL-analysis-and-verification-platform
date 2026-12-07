
import json
import re
from typing import Any

from langchain_core.messages import SystemMessage, HumanMessage

from src.graph.state import RTLAgentState
from src.agents.llm import get_llm
from src.agents.rtl_context import (
    build_rtl_context,
    build_structural_context,
)


REQUIRED_SCENARIO_FIELDS = {
    "id",
    "name",
    "objective",
    "stimulus",
    "expected_result",
    "checks",
    "priority",
}

VALID_PRIORITIES = {"high", "medium", "low"}


def clean_json_response(response: str) -> str:
    """Remove Markdown fences and extract the JSON object."""

    response = response.strip()

    match = re.search(
        r"```(?:json)?\s*(.*?)```",
        response,
        re.DOTALL | re.IGNORECASE,
    )

    if match:
        response = match.group(1).strip()

    start = response.find("{")
    end = response.rfind("}")

    if start == -1 or end == -1 or end <= start:
        raise ValueError("The LLM response does not contain a JSON object.")

    return response[start:end + 1]


def validate_verification_plan(data: dict[str, Any]) -> dict:
    """Validate the structure and contents of a verification plan."""

    if not isinstance(data, dict):
        raise ValueError("Verification plan must be a JSON object.")

    required_fields = {
        "design_type",
        "summary",
        "scenarios",
        "limitations",
    }

    missing = required_fields - set(data.keys())

    if missing:
        raise ValueError(
            f"Verification plan is missing fields: {sorted(missing)}"
        )

    if not isinstance(data["design_type"], str) or not data["design_type"].strip():
        raise ValueError("design_type must be a non-empty string.")

    if not isinstance(data["summary"], str) or not data["summary"].strip():
        raise ValueError("summary must be a non-empty string.")

    if not isinstance(data["scenarios"], list):
        raise ValueError("scenarios must be a list.")

    if not isinstance(data["limitations"], list):
        raise ValueError("limitations must be a list.")

    validated_scenarios = []
    scenario_ids = set()

    for index, scenario in enumerate(data["scenarios"], start=1):

        if not isinstance(scenario, dict):
            raise ValueError(f"Scenario {index} must be an object.")

        missing = REQUIRED_SCENARIO_FIELDS - set(scenario.keys())

        if missing:
            raise ValueError(
                f"Scenario {index} is missing fields: {sorted(missing)}"
            )

        scenario_id = scenario["id"]

        if not isinstance(scenario_id, str) or not scenario_id.strip():
            raise ValueError(
                f"Scenario {index} has an invalid ID."
            )

        if scenario_id in scenario_ids:
            raise ValueError(
                f"Duplicate scenario ID: {scenario_id}"
            )

        scenario_ids.add(scenario_id)

        for field in (
            "name",
            "objective",
            "stimulus",
            "expected_result",
        ):
            if not isinstance(scenario[field], str) or not scenario[field].strip():
                raise ValueError(
                    f"Scenario {scenario_id}: {field} must be a non-empty string."
                )

        checks = scenario["checks"]

        if not isinstance(checks, list) or not checks:
            raise ValueError(
                f"Scenario {scenario_id} must contain at least one check."
            )

        if not all(
            isinstance(check, str) and check.strip()
            for check in checks
        ):
            raise ValueError(
                f"Scenario {scenario_id} contains an invalid check."
            )

        priority = scenario["priority"]

        if not isinstance(priority, str):
            raise ValueError(
                f"Scenario {scenario_id} has an invalid priority."
            )

        priority = priority.lower().strip()

        if priority not in VALID_PRIORITIES:
            raise ValueError(
                f"Scenario {scenario_id}: priority must be high, medium or low."
            )

        validated_scenarios.append({
            "id": scenario_id,
            "name": scenario["name"].strip(),
            "objective": scenario["objective"].strip(),
            "stimulus": scenario["stimulus"].strip(),
            "expected_result": scenario["expected_result"].strip(),
            "checks": [check.strip() for check in checks],
            "priority": priority,
        })

    limitations = data["limitations"]

    if not all(
        isinstance(item, str) and item.strip()
        for item in limitations
    ):
        raise ValueError("Every limitation must be a non-empty string.")

    return {
        "design_type": data["design_type"].strip(),
        "summary": data["summary"].strip(),
        "scenarios": validated_scenarios,
        "limitations": [item.strip() for item in limitations],
    }


def parse_verification_plan(response: str) -> dict:
    """Parse and validate the LLM response."""

    cleaned = clean_json_response(response)
    data = json.loads(cleaned)

    return validate_verification_plan(data)


def plan_verification(state: RTLAgentState) -> dict:

    print("[Verification Planner] Creating verification plan...")

    llm = get_llm()

    rtl_context = build_rtl_context(state)
    structural_context = build_structural_context(state)

    system_prompt = """
You are a senior RTL verification planning engineer.

Your task is to create a structured verification plan based on
the complete RTL project and its structural analysis.

You may receive multiple source files containing multiple
interconnected modules.

IMPORTANT RULES:

1. Inspect the actual RTL, not just module or signal names.
2. Consider all source files and the configured top module.
3. Understand the hierarchy and connections between instances.
4. Use structural analysis as supporting evidence, not as
   unquestionable ground truth.
5. Identify actual functionality and applicable scenarios.
6. Do not invent ports, resets, clocks or functionality.
7. Determine reset polarity and timing from the RTL.
8. Distinguish synchronous and asynchronous resets.
9. Consider signal widths, boundaries and state transitions.
10. Consider interactions between interconnected modules.
11. Include meaningful corner cases where applicable.
12. Do not include scenarios unsupported by the RTL.
13. Every scenario must contain an explicit expected result.
14. Every scenario must include explicit DUT output checks.
15. Stimulus without an output check is insufficient.
16. Prefer independent and meaningful checks.
17. State uncertainties and limitations explicitly.

HIERARCHICAL DESIGN REQUIREMENTS:

- Identify the actual top-level module.
- Consider the complete hierarchy below the top module.
- Consider how signals propagate between parent and child modules.
- Identify externally observable outputs.
- Consider integration scenarios where multiple modules interact.
- Do not test an internal signal as if it were a top-level port.
- Do not invent connections that are absent from the RTL.
- Do not assume that every module needs an independent testbench.

For each applicable scenario define:

- A unique ID.
- Scenario name.
- Verification objective.
- Stimulus sequence.
- Expected result.
- Explicit checks against DUT outputs.
- Priority: high, medium or low.

If the RTL does not provide enough information to define
a reliable expected result, describe the limitation instead
of inventing expected behavior.

OUTPUT FORMAT:

Return ONLY a valid JSON object with this structure:

{
  "design_type": "design classification",
  "summary": "verification plan summary",
  "scenarios": [
    {
      "id": "TC001",
      "name": "scenario name",
      "objective": "what must be verified",
      "stimulus": "input stimulus sequence",
      "expected_result": "expected DUT behavior",
      "checks": [
        "explicit output comparison"
      ],
      "priority": "high"
    }
  ],
  "limitations": [
    "known limitation or uncertainty"
  ]
}

Do not return Markdown.
Do not include text outside the JSON object.
Do not invent behavior to produce more scenarios.
"""


    human_prompt = f"""
COMPLETE RTL PROJECT:

{rtl_context}

STRUCTURAL ANALYSIS:

{structural_context}

ADDITIONAL RTL ANALYSIS:

{state.get("analysis", "")}

Create a verification plan for this exact design.

The verification plan must:

1. Be based on the complete RTL project.
2. Target the configured top-level module.
3. Consider the actual hierarchy and module connections.
4. Include integration scenarios when justified by the RTL.
5. Include explicit expected results and output checks.
6. Avoid unsupported assumptions.
7. Document uncertainties and limitations.

Do not assume that the design is a counter.
Do not assume reset behavior without examining the source.
Do not invent functionality based on module names.

Generate the JSON verification plan now.
"""

    response = llm.invoke([
        SystemMessage(content=system_prompt),
        HumanMessage(content=human_prompt),
    ])

    plan = parse_verification_plan(response.content)

    print(
        f"[Verification Planner] "
        f"{len(plan['scenarios'])} scenarios generated."
    )

    return {
        "verification_plan": plan,
        "verification_plan_status": "ready",
        "verification_plan_summary": plan["summary"],
    }
