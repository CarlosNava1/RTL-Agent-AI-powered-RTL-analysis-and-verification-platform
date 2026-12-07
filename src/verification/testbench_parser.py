import re
from typing import Any


def remove_comments(code: str) -> str:
    """Remove line and block comments, preserving strings."""

    pattern = r'"(?:\\.|[^"\\])*"|//[^\n]*|/\*[\s\S]*?\*/'

    def replace(match):
        value = match.group(0)
        return value if value.startswith('"') else " " * len(value)

    return re.sub(pattern, replace, code or "")


def parse_sv_literal(expression: str) -> int | None:
    """Parse common Verilog/SystemVerilog integer literals."""

    expression = expression.strip().replace("_", "")

    match = re.fullmatch(
        r"(?:\d+)?'\s*([sS]?[bBoOdDhH])\s*([0-9a-fA-F]+)",
        expression,
    )

    if match:
        base_token = match.group(1).lower().replace("s", "")
        digits = match.group(2)

        bases = {"b": 2, "o": 8, "d": 10, "h": 16}

        try:
            return int(digits, bases[base_token])
        except (ValueError, KeyError):
            return None

    if re.fullmatch(r"\d+", expression):
        return int(expression)

    return None


def extract_clock_events(code: str) -> list[dict[str, Any]]:
    """Extract explicit posedge/negedge event controls."""

    clean = remove_comments(code)
    events = []

    pattern = r"@\s*\(\s*(posedge|negedge)\s+([a-zA-Z_]\w*)\s*\)"

    for match in re.finditer(pattern, clean, re.IGNORECASE):
        events.append({
            "position": match.start(),
            "edge": match.group(1).lower(),
            "signal": match.group(2),
        })

    return events


def extract_reset_assignments(code: str) -> list[dict[str, Any]]:
    """Extract simple binary reset assignments."""

    clean = remove_comments(code)
    events = []

    pattern = (
        r"\b([a-zA-Z_]\w*)\s*=\s*"
        r"(1'b[01]|1'h[01]|1'b[01]|[01])\s*;"
    )

    for match in re.finditer(pattern, clean, re.IGNORECASE):
        value = match.group(2).lower()
        asserted = value in ("1'b1", "1'h1", "1")

        events.append({
            "position": match.start(),
            "signal": match.group(1),
            "value": int(asserted),
            "asserted": asserted,
        })

    return events


def extract_delay_events(code: str) -> list[dict[str, Any]]:
    """Extract simple numeric simulation delays."""

    clean = remove_comments(code)
    events = []

    for match in re.finditer(r"#\s*(\d+)", clean):
        events.append({
            "position": match.start(),
            "delay": int(match.group(1)),
        })

    return events


def extract_assertion_checks(code: str) -> list[dict[str, Any]]:
    """
    Extract direct comparisons followed by $fatal.

    Recognizes patterns such as:
        if (count !== 4'b0000)
            $fatal(1, "Reset failed");

    This is syntactic evidence only. It does not prove that
    the condition is reachable or that the test passes.
    """

    clean = remove_comments(code)
    checks = []

    pattern = (
        r"\bif\s*\(\s*"
        r"([a-zA-Z_]\w*)\s*"
        r"(===|!==|==|!=)\s*"
        r"([^)]*)"
        r"\)\s*"
        r"(?:begin\b[\s\S]*?\$fatal\s*\([\s\S]*?\)[\s\S]*?end"
        r"|[\s\S]{0,200}?\$fatal\s*\()"
    )

    for match in re.finditer(pattern, clean, re.IGNORECASE):
        signal = match.group(1)
        operator = match.group(2)
        expression = match.group(3).strip()

        checks.append({
            "position": match.start(),
            "signal": signal,
            "operator": operator,
            "expression": expression,
            "expected": parse_sv_literal(expression),
            "kind": "fatal_assertion",
        })

    return checks


def parse_testbench(code: str) -> dict[str, Any]:
    """Build a normalized, conservative testbench representation."""

    clean = remove_comments(code)

    return {
        "clock_events": extract_clock_events(clean),
        "reset_assignments": extract_reset_assignments(clean),
        "delays": extract_delay_events(clean),
        "checks": extract_assertion_checks(clean),
        "metadata": {
            "parser": "regex_static",
            "source_length": len(clean),
            "limitations": [
                "Does not evaluate procedural control flow.",
                "Does not prove that assertions execute.",
                "Does not support every SystemVerilog expression.",
                "Does not measure simulator functional coverage.",
            ],
        },
    }
