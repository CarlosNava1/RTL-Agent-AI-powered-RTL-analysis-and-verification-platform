
import re
from typing import Any


SCENARIO_MARKER = re.compile(
    r"^\s*//\s*SCENARIO:\s*([A-Za-z0-9_-]+)\s*$",
    re.MULTILINE | re.IGNORECASE,
)

END_MARKER_TEMPLATE = r"^\s*//\s*END_SCENARIO:\s*{}\s*$"

ASSERTION_PATTERNS = [
    re.compile(r"\bassert\s*\(", re.IGNORECASE),
    re.compile(r"\$fatal\s*\(", re.IGNORECASE),
    re.compile(r"\$error\s*\(", re.IGNORECASE),
    re.compile(r"\bcheck(?:_[a-zA-Z0-9]+)?\s*\(", re.IGNORECASE),
]

STIMULUS_PATTERNS = [
    re.compile(r"@\s*\("),
    re.compile(r"#\s*\d+"),
    re.compile(
        r"\b(?:clk|rst|reset|enable|count|data|valid|ready)"
        r"\s*=\s*",
        re.IGNORECASE,
    ),
]


def _has_pattern(text: str, patterns: list[re.Pattern]) -> bool:
    return any(pattern.search(text) for pattern in patterns)


def _extract_scenario_blocks(testbench: str) -> dict[str, str]:
    """Extract code blocks associated with explicit scenario markers."""

    matches = list(SCENARIO_MARKER.finditer(testbench))
    blocks = {}

    for index, match in enumerate(matches):
        scenario_id = match.group(1).upper()
        block_start = match.end()

        next_start = (
            matches[index + 1].start()
            if index + 1 < len(matches)
            else len(testbench)
        )

        block = testbench[block_start:next_start]

        end_pattern = re.compile(
            END_MARKER_TEMPLATE.format(
                re.escape(scenario_id)
            ),
            re.MULTILINE | re.IGNORECASE,
        )

        end_match = end_pattern.search(block)

        if end_match:
            block = block[:end_match.start()]

        blocks[scenario_id] = block

    return blocks


def analyze_verification_traceability(
    verification_plan: dict[str, Any],
    testbench: str,
) -> dict[str, Any]:
    """
    Compare planned scenarios with explicitly marked testbench blocks.

    This is static structural analysis. It does not prove that a
    scenario is functionally correct or that its checks pass.
    """

    scenarios = verification_plan.get("scenarios", [])

    if not scenarios:
        return {
            "traceability_status": "not_evaluated",
            "traceability_summary": (
                "No verification scenarios are available."
            ),
            "traceability_scenarios": [],
            "traceability_details": {
                "planned_scenarios": 0,
                "traceable_scenarios": 0,
                "incomplete_scenarios": 0,
                "missing_scenarios": 0,
            },
        }

    if not testbench.strip():
        return {
            "traceability_status": "insufficient",
            "traceability_summary": (
                "No testbench is available for traceability analysis."
            ),
            "traceability_scenarios": [],
            "traceability_details": {
                "planned_scenarios": len(scenarios),
                "traceable_scenarios": 0,
                "incomplete_scenarios": 0,
                "missing_scenarios": len(scenarios),
            },
        }

    blocks = _extract_scenario_blocks(testbench)

    results = []

    for scenario in scenarios:
        scenario_id = str(
            scenario.get("id", "unknown")
        ).upper()

        block = blocks.get(scenario_id)

        if block is None:
            results.append({
                "id": scenario_id,
                "name": scenario.get("name", "Unknown"),
                "status": "missing",
                "has_marker": False,
                "has_stimulus": False,
                "has_check": False,
                "evidence": (
                    "No explicit SCENARIO marker was found."
                ),
            })
            continue

        has_stimulus = _has_pattern(
            block,
            STIMULUS_PATTERNS,
        )

        has_check = _has_pattern(
            block,
            ASSERTION_PATTERNS,
        )

        if has_stimulus and has_check:
            status = "traceable"
            evidence = (
                "Scenario marker, recognizable stimulus "
                "and check were found."
            )
        else:
            status = "incomplete"

            missing = []

            if not has_stimulus:
                missing.append("recognizable stimulus")

            if not has_check:
                missing.append("recognizable check")

            evidence = (
                "Missing: " + ", ".join(missing) + "."
            )

        results.append({
            "id": scenario_id,
            "name": scenario.get("name", "Unknown"),
            "status": status,
            "has_marker": True,
            "has_stimulus": has_stimulus,
            "has_check": has_check,
            "evidence": evidence,
        })

    traceable = sum(
        item["status"] == "traceable"
        for item in results
    )

    incomplete = sum(
        item["status"] == "incomplete"
        for item in results
    )

    missing = sum(
        item["status"] == "missing"
        for item in results
    )

    if traceable == len(scenarios):
        overall_status = "complete"
    elif traceable > 0:
        overall_status = "partial"
    else:
        overall_status = "insufficient"

    summary = (
        f"Static traceability analysis found {traceable} of "
        f"{len(scenarios)} planned scenarios with recognizable "
        f"stimulus and checks. "
        f"{incomplete} incomplete and {missing} missing."
    )

    return {
        "traceability_status": overall_status,
        "traceability_summary": summary,
        "traceability_scenarios": results,
        "traceability_details": {
            "planned_scenarios": len(scenarios),
            "traceable_scenarios": traceable,
            "incomplete_scenarios": incomplete,
            "missing_scenarios": missing,
        },
    }
