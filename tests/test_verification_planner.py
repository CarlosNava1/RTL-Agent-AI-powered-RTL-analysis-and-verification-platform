import pytest

from src.agents.verification_planner import (
    parse_verification_plan,
    validate_verification_plan,
)


def valid_plan():
    return {
        "design_type": "synchronous_counter",
        "summary": "Verify counter functionality.",
        "scenarios": [
            {
                "id": "TC001",
                "name": "Normal increment",
                "objective": "Verify counter increments.",
                "stimulus": "Apply a rising clock edge.",
                "expected_result": "Count increments by one.",
                "checks": [
                    "Compare count with expected value."
                ],
                "priority": "high",
            }
        ],
        "limitations": [],
    }


def test_valid_plan():
    result = validate_verification_plan(valid_plan())

    assert result["design_type"] == "synchronous_counter"
    assert len(result["scenarios"]) == 1


def test_parse_json_response():
    import json

    response = json.dumps(valid_plan())

    result = parse_verification_plan(response)

    assert result["scenarios"][0]["id"] == "TC001"


def test_parse_markdown_json():
    import json

    response = "```json\n" + json.dumps(valid_plan()) + "\n```"

    result = parse_verification_plan(response)

    assert len(result["scenarios"]) == 1


def test_reject_missing_checks():
    plan = valid_plan()
    plan["scenarios"][0]["checks"] = []

    with pytest.raises(ValueError):
        validate_verification_plan(plan)


def test_reject_duplicate_scenario_ids():
    plan = valid_plan()
    duplicate = dict(plan["scenarios"][0])
    plan["scenarios"].append(duplicate)

    with pytest.raises(ValueError):
        validate_verification_plan(plan)


def test_reject_invalid_priority():
    plan = valid_plan()
    plan["scenarios"][0]["priority"] = "critical"

    with pytest.raises(ValueError):
        validate_verification_plan(plan)
