
import json
import re
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage

from src.agents.llm import get_llm
from src.agents.rtl_context import build_rtl_context, build_structural_context
from src.graph.state import RTLAgentState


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
VALID_APPLICABILITY = {"applicable", "not_applicable", "uncertain"}
VALID_EVIDENCE_TYPES = {
    "port",
    "signal",
    "process",
    "instance",
    "parameter",
    "design_evidence",
}


def clean_json_response(content: str) -> str:
    """Remove Markdown fences and extract the JSON object."""
    content = content.strip()

    if content.startswith("```"):
        content = re.sub(r"^```(?:json)?\s*", "", content)
        content = re.sub(r"\s*```$", "", content)

    start = content.find("{")
    end = content.rfind("}")

    if start == -1 or end == -1 or end < start:
        raise ValueError("The LLM response does not contain a valid JSON object.")

    return content[start : end + 1]


def _get_generic_analysis(state: dict[str, Any]) -> dict[str, Any]:
    """Get generic analysis regardless of whether it is stored at state or result level."""
    generic = state.get("generic_analysis")

    if isinstance(generic, dict):
        return generic

    structural = state.get("structural_analysis")

    if isinstance(structural, dict):
        generic = structural.get("generic_analysis")
        if isinstance(generic, dict):
            return generic

    return {}


def _get_feature_extraction(state: dict[str, Any]) -> dict[str, Any]:
    generic = _get_generic_analysis(state)
    features = generic.get("feature_extraction", {})
    return features if isinstance(features, dict) else {}


def _names(items: Any) -> set[str]:
    """Extract names from a list of strings or dictionaries."""
    result: set[str] = set()

    if not isinstance(items, list):
        return result

    for item in items:
        if isinstance(item, str) and item.strip():
            result.add(item.strip())
        elif isinstance(item, dict):
            name = item.get("name")
            if isinstance(name, str) and name.strip():
                result.add(name.strip())

    return result


def build_feature_index(feature_extraction: dict[str, Any]) -> dict[str, dict[str, set[str]]]:
    """
    Build a deterministic index of structural elements.

    The index is used only to validate that planner evidence references
    elements extracted from the RTL.
    """
    index: dict[str, dict[str, set[str]]] = {}

    modules = feature_extraction.get("modules", [])

    if not isinstance(modules, list):
        return index

    for module in modules:
        if not isinstance(module, dict):
            continue

        module_name = module.get("name")
        if not isinstance(module_name, str) or not module_name.strip():
            continue

        index[module_name] = {
            "port": _names(module.get("ports")),
            "signal": _names(module.get("signals")),
            "process": _names(module.get("processes")),
            "instance": _names(module.get("instances")),
            "parameter": _names(module.get("parameters")),
        }

    return index


def _validate_evidence(
    evidence: Any,
    feature_index: dict[str, dict[str, set[str]]],
    scenario_id: str,
) -> list[dict[str, str]]:
    if not isinstance(evidence, list):
        raise ValueError(f"{scenario_id}: evidence must be a list.")

    normalized: list[dict[str, str]] = []

    for item in evidence:
        if not isinstance(item, dict):
            raise ValueError(f"{scenario_id}: each evidence item must be an object.")

        module = str(item.get("module", "")).strip()
        element_type = str(item.get("element_type", "")).strip()
        name = str(item.get("name", "")).strip()
        description = str(item.get("description", "")).strip()

        if element_type not in VALID_EVIDENCE_TYPES:
            raise ValueError(
                f"{scenario_id}: invalid evidence element_type '{element_type}'."
            )

        if not description:
            raise ValueError(f"{scenario_id}: evidence description cannot be empty.")

        if element_type == "design_evidence":
            if not name:
                raise ValueError(
                    f"{scenario_id}: design_evidence must include a name."
                )
            normalized.append(
                {
                    "module": module,
                    "element_type": element_type,
                    "name": name,
                    "description": description,
                }
            )
            continue

        if not module or module not in feature_index:
            raise ValueError(
                f"{scenario_id}: evidence references unknown module '{module}'."
            )

        if not name:
            raise ValueError(f"{scenario_id}: evidence name cannot be empty.")

        available_names = feature_index[module].get(element_type, set())

        if name not in available_names:
            raise ValueError(
                f"{scenario_id}: '{name}' was not found as a {element_type} "
                f"in module '{module}'."
            )

        normalized.append(
            {
                "module": module,
                "element_type": element_type,
                "name": name,
                "description": description,
            }
        )

    return normalized


def validate_verification_plan(
    data: dict[str, Any],
    feature_extraction: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Validate plan structure and verify evidence references against the RTL IR."""
    if not isinstance(data, dict):
        raise ValueError("Verification plan must be a JSON object.")

    required_plan_fields = {"design_type", "summary", "scenarios", "limitations"}
    missing = required_plan_fields - data.keys()

    if missing:
        raise ValueError(
            f"Verification plan is missing fields: {', '.join(sorted(missing))}"
        )

    design_type = data.get("design_type")
    summary = data.get("summary")
    scenarios = data.get("scenarios")
    limitations = data.get("limitations")

    if not isinstance(design_type, str) or not design_type.strip():
        raise ValueError("design_type must be a non-empty string.")

    if not isinstance(summary, str) or not summary.strip():
        raise ValueError("summary must be a non-empty string.")

    if not isinstance(scenarios, list) or not scenarios:
        raise ValueError("scenarios must be a non-empty list.")

    if not isinstance(limitations, list):
        raise ValueError("limitations must be a list.")

    for limitation in limitations:
        if not isinstance(limitation, str) or not limitation.strip():
            raise ValueError("Each limitation must be a non-empty string.")

    feature_extraction = feature_extraction or {}
    feature_index = build_feature_index(feature_extraction)

    normalized_scenarios = []
    seen_ids: set[str] = set()

    for position, scenario in enumerate(scenarios, start=1):
        if not isinstance(scenario, dict):
            raise ValueError(f"Scenario {position} must be an object.")

        missing_fields = REQUIRED_SCENARIO_FIELDS - scenario.keys()
        if missing_fields:
            raise ValueError(
                f"Scenario {position} is missing fields: "
                f"{', '.join(sorted(missing_fields))}"
            )

        scenario_id = str(scenario.get("id", "")).strip()
        if not scenario_id:
            raise ValueError(f"Scenario {position} has an empty id.")

        if scenario_id in seen_ids:
            raise ValueError(f"Duplicate scenario id: {scenario_id}")

        seen_ids.add(scenario_id)

        text_fields = (
            "name",
            "objective",
            "stimulus",
            "expected_result",
        )

        for field in text_fields:
            value = scenario.get(field)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(
                    f"{scenario_id}: '{field}' must be a non-empty string."
                )

        checks = scenario.get("checks")
        if (
            not isinstance(checks, list)
            or not checks
            or any(not isinstance(check, str) or not check.strip() for check in checks)
        ):
            raise ValueError(
                f"{scenario_id}: checks must be a non-empty list of strings."
            )

        priority = scenario.get("priority")
        if priority not in VALID_PRIORITIES:
            raise ValueError(
                f"{scenario_id}: priority must be one of "
                f"{', '.join(sorted(VALID_PRIORITIES))}."
            )

        applicability = scenario.get("applicability", "uncertain")
        if applicability not in VALID_APPLICABILITY:
            raise ValueError(
                f"{scenario_id}: applicability must be one of "
                f"{', '.join(sorted(VALID_APPLICABILITY))}."
            )

        evidence = _validate_evidence(
            scenario.get("evidence", []),
            feature_index,
            scenario_id,
        )

        if applicability == "applicable" and not evidence:
            raise ValueError(
                f"{scenario_id}: an applicable scenario must include "
                "at least one structural evidence reference."
            )

        normalized_scenarios.append(
            {
                "id": scenario_id,
                "name": scenario["name"].strip(),
                "objective": scenario["objective"].strip(),
                "stimulus": scenario["stimulus"].strip(),
                "expected_result": scenario["expected_result"].strip(),
                "checks": [check.strip() for check in checks],
                "priority": priority,
                "applicability": applicability,
                "evidence": evidence,
            }
        )

    return {
        "design_type": design_type.strip(),
        "summary": summary.strip(),
        "scenarios": normalized_scenarios,
        "limitations": [item.strip() for item in limitations],
    }


def parse_verification_plan(
    response: str,
    feature_extraction: dict[str, Any] | None = None,
) -> dict[str, Any]:
    cleaned = clean_json_response(response)
    data = json.loads(cleaned)
    return validate_verification_plan(data, feature_extraction)


def _build_planner_feature_context(
    feature_extraction: dict[str, Any],
) -> dict[str, Any]:
    """Return the structural information relevant to test planning."""
    return {
        "status": feature_extraction.get("status"),
        "top_module": feature_extraction.get("top_module"),
        "features": feature_extraction.get("features", {}),
        "modules": feature_extraction.get("modules", []),
        "evidence": feature_extraction.get("evidence", []),
        "uncertainties": feature_extraction.get("uncertainties", []),
        "limitations": feature_extraction.get("limitations", []),
    }


def plan_verification(state: RTLAgentState) -> dict[str, Any]:
    llm = get_llm()

    rtl_context = build_rtl_context(state)
    structural_context = build_structural_context(state)

    feature_extraction = _get_feature_extraction(state)
    planner_features = _build_planner_feature_context(feature_extraction)

    system_prompt = """
You are a senior RTL verification engineer.

Your task is to create a verification plan grounded in the supplied RTL,
structural analysis, and extracted design features.

STRICT RULES:
1. Do not invent ports, signals, registers, modules, clocks, resets,
   protocols, operating modes, or functionality.
2. Use the structural feature extraction as the source of truth for
   structural names and hierarchy.
3. Distinguish facts from assumptions. If functionality cannot be established,
   mark the scenario applicability as "uncertain".
4. Use "applicable" only when the supplied evidence supports that the
   scenario is relevant to the design.
5. Use "not_applicable" when the supplied design evidence shows that the
   scenario does not apply.
6. Every "applicable" scenario must contain at least one evidence reference.
7. Evidence references must identify an existing module and an element
   that appears in that module's extracted structure.
8. Do not infer reset polarity or reset synchrony unless the supplied
   evidence explicitly establishes it.
9. Do not infer protocol semantics from signal names alone.
10. A structural connection does not prove functional behavior.
11. Prefer meaningful, testable scenarios over generic boilerplate.
12. Keep scenario IDs stable and sequential, such as TC001, TC002, TC003.
13. Do not claim exhaustive verification or coverage.

Allowed applicability values:
- "applicable"
- "not_applicable"
- "uncertain"

Allowed evidence element_type values:
- "port"
- "signal"
- "process"
- "instance"
- "parameter"
- "design_evidence"

For port, signal, process, instance, and parameter evidence:
- module must exactly match an extracted module name.
- name must exactly match an element in that module.
For design_evidence:
- module may be an empty string.
- name must identify a supplied design-level evidence item.

Return ONLY valid JSON with this schema:

{
  "design_type": "string",
  "summary": "string",
  "scenarios": [
    {
      "id": "TC001",
      "name": "string",
      "objective": "string",
      "stimulus": "string",
      "expected_result": "string",
      "checks": ["string"],
      "priority": "high | medium | low",
      "applicability": "applicable | not_applicable | uncertain",
      "evidence": [
        {
          "module": "exact module name or empty string for design_evidence",
          "element_type": "port | signal | process | instance | parameter | design_evidence",
          "name": "exact extracted element name",
          "description": "why this element supports the scenario"
        }
      ]
    }
  ],
  "limitations": ["string"]
}

Do not include Markdown fences or text outside the JSON.
"""

    human_prompt = f"""
RTL DESIGN CONTEXT:
{rtl_context}

STRUCTURAL ANALYSIS:
{structural_context}

EXTRACTED STRUCTURAL FEATURES (authoritative names for evidence references):
{json.dumps(planner_features, indent=2, default=str)}

ADDITIONAL RTL ANALYSIS:
{state.get("analysis", "")}

Create a verification plan based only on the supplied information.
If a behavior cannot be justified from the evidence, mark its applicability
as uncertain and explain the limitation.
"""

    response = llm.invoke(
        [
            SystemMessage(content=system_prompt),
            HumanMessage(content=human_prompt),
        ]
    )

    plan = parse_verification_plan(
        str(response.content),
        feature_extraction=feature_extraction,
    )

    applicable = sum(
        item["applicability"] == "applicable" for item in plan["scenarios"]
    )
    uncertain = sum(
        item["applicability"] == "uncertain" for item in plan["scenarios"]
    )
    not_applicable = sum(
        item["applicability"] == "not_applicable" for item in plan["scenarios"]
    )

    summary = (
        f"{len(plan['scenarios'])} scenarios generated: "
        f"{applicable} applicable, {uncertain} uncertain, "
        f"{not_applicable} not applicable."
    )

    print(f"Verification Planner: {summary}")

    return {
        "verification_plan": plan,
        "verification_plan_status": "ready",
        "verification_plan_summary": summary,
    }
