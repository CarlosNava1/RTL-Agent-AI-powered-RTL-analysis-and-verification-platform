
from src.tools.verification_quality import evaluate_verification_quality


def test_quality_passed_without_repairs():
    result = evaluate_verification_quality({
        "repair_analysis_history": []
    })

    assert result["quality_status"] == "passed"


def test_quality_passed_after_clean_repair():
    result = evaluate_verification_quality({
        "repair_analysis_history": [
            {
                "validation": {
                    "valid": True,
                    "errors": [],
                    "warnings": [],
                }
            }
        ]
    })

    assert result["quality_status"] == "passed"


def test_quality_warning_after_weakened_repair():
    result = evaluate_verification_quality({
        "repair_analysis_history": [
            {
                "validation": {
                    "valid": True,
                    "errors": [],
                    "warnings": [
                        "The repair reduced the number of comparisons."
                    ],
                }
            }
        ]
    })

    assert result["quality_status"] == "warning"
    assert len(result["quality_warnings"]) == 1


def test_quality_failed_after_structural_error():
    result = evaluate_verification_quality({
        "repair_analysis_history": [
            {
                "validation": {
                    "valid": False,
                    "errors": [
                        "The repaired testbench is identical."
                    ],
                    "warnings": [],
                }
            }
        ]
    })

    assert result["quality_status"] == "failed"
    assert len(result["quality_errors"]) == 1


def test_only_latest_repair_is_evaluated():
    result = evaluate_verification_quality({
        "repair_analysis_history": [
            {
                "validation": {
                    "valid": True,
                    "errors": [],
                    "warnings": [
                        "Old warning from an intermediate repair."
                    ],
                }
            },
            {
                "validation": {
                    "valid": True,
                    "errors": [],
                    "warnings": [],
                }
            }
        ]
    })

    assert result["quality_status"] == "passed"


if __name__ == "__main__":
    print("Running Verification Quality Gate tests...")

    test_quality_passed_without_repairs()
    test_quality_passed_after_clean_repair()
    test_quality_warning_after_weakened_repair()
    test_quality_failed_after_structural_error()
    test_only_latest_repair_is_evaluated()

    print("PASS: All quality gate tests passed")
