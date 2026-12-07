
import pytest

from src.agents.verification_planner import (
    build_feature_index,
    validate_verification_plan,
)


@pytest.fixture
def feature_extraction():
    return {
        "status": "completed",
        "top_module": "system_top",
        "modules": [
            {
                "name": "system_top",
                "ports": [
                    {"name": "clk"},
                    {"name": "rst_n"},
                    {"name": "enable"},
                    {"name": "count"},
                ],
                "signals": [{"name": "count_internal"}],
                "processes": [{"name": "always_ff"}],
                "instances": [{"name": "u_counter"}],
                "parameters": [{"name": "WIDTH"}],
            },
            {
                "name": "counter",
                "ports": [
                    {"name": "clk"},
                    {"name": "rst_n"},
                    {"name": "enable"},
                    {"name": "count"},
                ],
                "signals": [{"name": "count_reg"}],
                "processes": [{"name": "sequential_process"}],
                "instances": [],
                "parameters": [{"name": "WIDTH"}],
            },
        ],
    }


@pytest.fixture
def valid_plan():
    return {
        "design_type": "Hierarchical digital design",
        "summary": "Basic counter verification scenarios.",
        "scenarios": [
            {
                "id": "TC001",
                "name": "Counter enable",
                "objective": "Check the counter enable input.",
                "stimulus": "Apply enable to the counter.",
                "expected_result": "The counter responds to the enable input.",
                "checks": ["Check the count output."],
                "priority": "high",
                "applicability": "applicable",
                "evidence": [
                    {
                        "module": "counter",
                        "element_type": "port",
                        "name": "enable",
                        "description": "The counter module exposes an enable port.",
                    }
                ],
            }
        ],
        "limitations": ["Functional behavior requires simulation."],
    }


def test_build_feature_index(feature_extraction):
    index = build_feature_index(feature_extraction)

    assert "system_top" in index
    assert "clk" in index["system_top"]["port"]
    assert "u_counter" in index["system_top"]["instance"]
    assert "count_reg" in index["counter"]["signal"]


def test_valid_plan_is_accepted(valid_plan, feature_extraction):
    result = validate_verification_plan(valid_plan, feature_extraction)

    assert result["scenarios"][0]["id"] == "TC001"
    assert result["scenarios"][0]["applicability"] == "applicable"
    assert result["scenarios"][0]["evidence"][0]["name"] == "enable"


def test_unknown_module_is_rejected(valid_plan, feature_extraction):
    valid_plan["scenarios"][0]["evidence"][0]["module"] = "unknown_module"

    with pytest.raises(ValueError, match="unknown module"):
        validate_verification_plan(valid_plan, feature_extraction)


def test_unknown_port_is_rejected(valid_plan, feature_extraction):
    valid_plan["scenarios"][0]["evidence"][0]["name"] = "unknown_port"

    with pytest.raises(ValueError, match="was not found"):
        validate_verification_plan(valid_plan, feature_extraction)


def test_applicable_scenario_requires_evidence(valid_plan, feature_extraction):
    valid_plan["scenarios"][0]["evidence"] = []

    with pytest.raises(ValueError, match="must include"):
        validate_verification_plan(valid_plan, feature_extraction)


def test_uncertain_scenario_can_have_no_evidence(valid_plan, feature_extraction):
    valid_plan["scenarios"][0]["applicability"] = "uncertain"
    valid_plan["scenarios"][0]["evidence"] = []

    result = validate_verification_plan(valid_plan, feature_extraction)

    assert result["scenarios"][0]["applicability"] == "uncertain"
    assert result["scenarios"][0]["evidence"] == []


def test_not_applicable_scenario_can_have_no_evidence(
    valid_plan, feature_extraction
):
    valid_plan["scenarios"][0]["applicability"] = "not_applicable"
    valid_plan["scenarios"][0]["evidence"] = []

    result = validate_verification_plan(valid_plan, feature_extraction)

    assert result["scenarios"][0]["applicability"] == "not_applicable"


def test_duplicate_scenario_ids_are_rejected(valid_plan, feature_extraction):
    second = dict(valid_plan["scenarios"][0])
    valid_plan["scenarios"].append(second)

    with pytest.raises(ValueError, match="Duplicate scenario id"):
        validate_verification_plan(valid_plan, feature_extraction)


def test_invalid_applicability_is_rejected(valid_plan, feature_extraction):
    valid_plan["scenarios"][0]["applicability"] = "maybe"

    with pytest.raises(ValueError, match="applicability"):
        validate_verification_plan(valid_plan, feature_extraction)


def test_missing_checks_are_rejected(valid_plan, feature_extraction):
    valid_plan["scenarios"][0]["checks"] = []

    with pytest.raises(ValueError, match="checks"):
        validate_verification_plan(valid_plan, feature_extraction)


def test_design_evidence_does_not_require_module(
    valid_plan, feature_extraction
):
    valid_plan["scenarios"][0]["evidence"] = [
        {
            "module": "",
            "element_type": "design_evidence",
            "name": "topology_extracted",
            "description": "The structural parser extracted the design hierarchy.",
        }
    ]

    result = validate_verification_plan(valid_plan, feature_extraction)

    assert result["scenarios"][0]["evidence"][0]["element_type"] == "design_evidence"


def test_missing_feature_extraction_rejects_unverifiable_evidence(valid_plan):
    with pytest.raises(ValueError, match="unknown module"):
        validate_verification_plan(valid_plan, feature_extraction={})
