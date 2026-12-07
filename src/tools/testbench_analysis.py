
import difflib
import re


def _count_checks(code: str) -> int:
    """
    Estimate the number of comparison/assertion expressions.
    This is a heuristic, not a SystemVerilog parser.
    """
    patterns = [
        r"!==",
        r"!=",
        r"===",
        r"==",
        r"\bassert\s*\(",
    ]

    return sum(len(re.findall(pattern, code)) for pattern in patterns)


def _count_fatals(code: str) -> int:
    return len(re.findall(r"\$fatal\s*\(", code))


def _count_fail_messages(code: str) -> int:
    return len(re.findall(r"\$display\s*\(\s*\"FAIL", code))


def analyze_testbench_diff(
    previous: str,
    candidate: str,
) -> dict:
    """
    Compare two testbench versions and summarize their differences.
    """

    previous_lines = previous.splitlines()
    candidate_lines = candidate.splitlines()

    diff = list(
        difflib.unified_diff(
            previous_lines,
            candidate_lines,
            fromfile="previous_testbench",
            tofile="repaired_testbench",
            lineterm="",
        )
    )

    added_lines = [
        line for line in diff
        if line.startswith("+") and not line.startswith("+++")
    ]

    removed_lines = [
        line for line in diff
        if line.startswith("-") and not line.startswith("---")
    ]

    similarity = difflib.SequenceMatcher(
        None,
        previous,
        candidate,
    ).ratio()

    return {
        "unchanged": previous == candidate,
        "similarity": round(similarity, 4),
        "added_lines": len(added_lines),
        "removed_lines": len(removed_lines),
        "diff": "\n".join(diff),
        "previous_checks": _count_checks(previous),
        "candidate_checks": _count_checks(candidate),
        "previous_fatals": _count_fatals(previous),
        "candidate_fatals": _count_fatals(candidate),
        "previous_fail_messages": _count_fail_messages(previous),
        "candidate_fail_messages": _count_fail_messages(candidate),
    }


def validate_repair(
    previous: str,
    candidate: str,
    diff_analysis: dict,
) -> dict:
    """
    Validate basic testbench properties after an automatic repair.

    This validator is advisory: it does not replace compilation
    or simulation with Icarus Verilog.
    """

    warnings = []
    errors = []

    if diff_analysis["unchanged"]:
        errors.append(
            "The repaired testbench is identical to the previous version."
        )

    if not candidate.strip():
        errors.append("The repaired testbench is empty.")

    if not re.search(r"\bmodule\s+\w+", candidate):
        errors.append("No SystemVerilog module declaration found.")

    if not re.search(r"\bendmodule\b", candidate):
        errors.append("Missing endmodule.")

    if "PASS: All tests passed" not in candidate:
        warnings.append("PASS success marker is missing.")

    if (
        diff_analysis["previous_fatals"] > 0
        and diff_analysis["candidate_fatals"]
        < diff_analysis["previous_fatals"]
    ):
        warnings.append(
            "The repair reduced the number of $fatal statements."
        )

    if (
        diff_analysis["previous_fail_messages"] > 0
        and diff_analysis["candidate_fail_messages"]
        < diff_analysis["previous_fail_messages"]
    ):
        warnings.append(
            "The repair reduced the number of FAIL messages."
        )

    if (
        diff_analysis["candidate_checks"]
        < diff_analysis["previous_checks"]
    ):
        warnings.append(
            "The repair reduced the estimated number of comparisons."
        )

    if (
        diff_analysis["removed_lines"] > 0
        and diff_analysis["added_lines"] == 0
    ):
        warnings.append(
            "The repair only removed lines and did not add any."
        )

    return {
        "valid": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
    }


def analyze_repair(
    previous: str,
    candidate: str,
) -> dict:
    """
    Run both diff analysis and repair validation.
    """

    diff_analysis = analyze_testbench_diff(
        previous,
        candidate,
    )

    validation = validate_repair(
        previous,
        candidate,
        diff_analysis,
    )

    return {
        **diff_analysis,
        "validation": validation,
    }
