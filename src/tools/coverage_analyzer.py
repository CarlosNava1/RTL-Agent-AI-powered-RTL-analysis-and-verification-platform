import re

from typing import Optional


# ============================================================
# Constants
# ============================================================

COUNTER_SCENARIOS = [
    "reset_at_clock_edge",
    "normal_increment",
    "wraparound",
    "reset_during_counting",
    "reset_held",
    "synchronous_reset",
]


SCENARIO_NAMES = {
    "reset_at_clock_edge": "Reset assertion at a clock edge",
    "normal_increment": "Normal increment",
    "wraparound": "Modulo counter wraparound",
    "reset_during_counting": "Reset during counting",
    "reset_held": "Reset held for multiple cycles",
    "synchronous_reset": (
        "Synchronous reset behavior between clock edges"
    ),
}


# ============================================================
# Basic parsing utilities
# ============================================================

def remove_comments(code: str) -> str:
    """
    Remove Verilog/SystemVerilog comments while preserving
    strings and line structure.
    """

    result = []
    i = 0
    in_string = False

    while i < len(code):

        char = code[i]

        if char == '"' and (i == 0 or code[i - 1] != "\\"):
            in_string = not in_string
            result.append(char)
            i += 1
            continue

        if not in_string:

            # Single-line comment
            if code[i:i + 2] == "//":

                while i < len(code) and code[i] != "\n":
                    result.append(" ")
                    i += 1

                continue

            # Multi-line comment
            if code[i:i + 2] == "/*":

                result.extend([" ", " "])
                i += 2

                while i < len(code) and code[i:i + 2] != "*/":

                    if code[i] == "\n":
                        result.append("\n")
                    else:
                        result.append(" ")

                    i += 1

                if i < len(code):
                    result.extend([" ", " "])
                    i += 2

                continue

        result.append(char)
        i += 1

    return "".join(result)


def parse_sv_literal(expression: str) -> Optional[int]:
    """
    Parse common Verilog/SystemVerilog numeric literals.

    Supported examples:
        0
        15
        4'd15
        4'b1111
        8'hFF
        4'b0000
    """

    expression = expression.strip()
    expression = expression.replace("_", "")

    # Decimal integer
    if re.fullmatch(r"[+-]?\d+", expression):
        return int(expression)

    # Sized based literal
    match = re.fullmatch(
        r"\d+'([sS]?)([bBoOdDhH])([0-9a-fA-F]+)",
        expression,
    )

    if not match:
        return None

    base_char = match.group(2).lower()
    value = match.group(3)

    bases = {
        "b": 2,
        "o": 8,
        "d": 10,
        "h": 16,
    }

    try:
        return int(value, bases[base_char])
    except ValueError:
        return None


# ============================================================
# RTL analysis
# ============================================================

def _extract_counter_width(rtl_code: str) -> Optional[int]:
    """
    Extract the width of the output signal named count.
    """

    patterns = [
        r"output\s+(?:logic|reg|wire)?\s*\[\s*(\d+)\s*:\s*(\d+)\s*\]\s*count",
        r"output\s+logic\s*\[\s*(\d+)\s*:\s*(\d+)\s*\]\s*count",
        r"output\s+reg\s*\[\s*(\d+)\s*:\s*(\d+)\s*\]\s*count",
    ]

    for pattern in patterns:

        match = re.search(
            pattern,
            rtl_code,
            re.IGNORECASE,
        )

        if match:

            msb = int(match.group(1))
            lsb = int(match.group(2))

            return abs(msb - lsb) + 1

    return None


def _is_supported_counter(rtl_code: str) -> bool:
    """
    Identify a simple synchronous binary counter.

    This is a heuristic classifier, not a complete RTL parser.
    """

    code = remove_comments(rtl_code)

    has_clocked_block = bool(
        re.search(
            r"always_ff\s*@\s*\(\s*posedge\s+\w+",
            code,
            re.IGNORECASE,
        )
        or re.search(
            r"always\s*@\s*\(\s*posedge\s+\w+",
            code,
            re.IGNORECASE,
        )
    )

    has_increment = bool(
        re.search(
            r"count\s*<=\s*count\s*\+\s*",
            code,
            re.IGNORECASE,
        )
    )

    has_reset = bool(
        re.search(
            r"if\s*\(\s*\w+\s*\)",
            code,
            re.IGNORECASE,
        )
    )

    has_zero_assignment = bool(
        re.search(
            r"count\s*<=\s*(?:\d+'[bBdDhH][0-9a-fA-F]+|\d+)\s*;",
            code,
            re.IGNORECASE,
        )
    )

    return all(
        [
            has_clocked_block,
            has_increment,
            has_reset,
            has_zero_assignment,
        ]
    )


def _get_design_type(rtl_code: str) -> str:
    code = remove_comments(rtl_code)

    if not _is_supported_counter(code):
        return "unknown"

    return "synchronous_reset_binary_counter"


# ============================================================
# Testbench event extraction
# ============================================================

def _extract_clock_events(testbench: str) -> list[dict]:
    """
    Extract positive and negative clock edges.
    """

    events = []

    pattern = re.compile(
        r"@\s*\(\s*(posedge|negedge)\s+(\w+)\s*\)",
        re.IGNORECASE,
    )

    for match in pattern.finditer(testbench):

        events.append(
            {
                "position": match.start(),
                "edge": match.group(1).lower(),
                "signal": match.group(2),
            }
        )

    return events


def _extract_reset_assignments(testbench: str) -> list[dict]:
    """
    Extract simple reset assignments.

    Examples:
        rst = 1'b1;
        rst = 1'b0;
        reset = 1;
    """

    events = []

    pattern = re.compile(
        r"\b(\w+)\s*=\s*"
        r"(\d+'[bBdDhH][0-9a-fA-F]+|\d+)\s*;",
        re.IGNORECASE,
    )

    for match in pattern.finditer(testbench):

        value = parse_sv_literal(match.group(2))

        if value is None:
            continue

        events.append(
            {
                "position": match.start(),
                "signal": match.group(1),
                "value": value,
                "asserted": value == 1,
            }
        )

    return events


def _extract_checks(testbench: str) -> list[dict]:
    """
    Extract direct assertions of the form:

        if (count !== 4'd5)
            $fatal(...);
    """

    checks = []

    pattern = re.compile(
        r"if\s*\(\s*(\w+)\s*"
        r"(===|!==|==|!=)\s*"
        r"([0-9]+'[bBoOdDhH][0-9a-fA-F]+|[0-9]+)\s*"
        r"\)",
        re.IGNORECASE,
    )

    for match in pattern.finditer(testbench):

        expected = parse_sv_literal(match.group(3))

        if expected is None:
            continue

        checks.append(
            {
                "position": match.start(),
                "signal": match.group(1),
                "operator": match.group(2),
                "expression": match.group(3),
                "expected": expected,
            }
        )

    return checks


def _extract_delays(testbench: str) -> list[dict]:
    """
    Extract simple numeric delays such as #1 or #10.
    """

    events = []

    pattern = re.compile(
        r"#\s*(\d+)\s*;"
    )

    for match in pattern.finditer(testbench):

        events.append(
            {
                "position": match.start(),
                "delay": int(match.group(1)),
            }
        )

    return events


# ============================================================
# Event utilities
# ============================================================

def _has_clock_between(
    clocks: list[dict],
    start: int,
    end: int,
    edge: str = "posedge",
) -> bool:

    return any(
        clock["edge"] == edge
        and start < clock["position"] < end
        for clock in clocks
    )


def _get_clocks_between(
    clocks: list[dict],
    start: int,
    end: int,
) -> list[dict]:

    return [
        clock
        for clock in clocks
        if clock["edge"] == "posedge"
        and start < clock["position"] < end
    ]


def _get_checks_between(
    checks: list[dict],
    start: int,
    end: int,
    expected: Optional[int] = None,
) -> list[dict]:

    result = []

    for check in checks:

        if not start < check["position"] < end:
            continue

        if expected is not None and check["expected"] != expected:
            continue

        result.append(check)

    return result


def _get_asserted_resets(
    resets: list[dict],
) -> list[dict]:

    return [
        reset
        for reset in resets
        if reset["asserted"]
    ]


# ============================================================
# Scenario 1: Reset at clock edge
# ============================================================

def _analyze_reset_at_clock_edge(
    checks: list[dict],
    clocks: list[dict],
    resets: list[dict],
) -> tuple[bool, str]:

    for reset in _get_asserted_resets(resets):

        following_clocks = [
            clock
            for clock in clocks
            if clock["edge"] == "posedge"
            and clock["position"] > reset["position"]
        ]

        if not following_clocks:
            continue

        first_clock = following_clocks[0]

        following_checks = [
            check
            for check in checks
            if check["expected"] == 0
            and check["position"] > first_clock["position"]
        ]

        if following_checks:

            return True, (
                "Reset assertion is followed by a positive clock "
                "edge and a zero-value assertion."
            )

    return False, (
        "No reset assertion followed by a positive clock edge "
        "and a zero-value assertion was identified."
    )


# ============================================================
# Scenario 2: Normal increment
# ============================================================

def _analyze_normal_increment(
    checks: list[dict],
    clocks: list[dict],
) -> tuple[bool, str]:

    count_checks = sorted(
        checks,
        key=lambda check: check["position"],
    )

    for index in range(len(count_checks) - 2):

        first = count_checks[index]
        second = count_checks[index + 1]
        third = count_checks[index + 2]

        if not (
            first["signal"] == second["signal"]
            == third["signal"]
        ):
            continue

        if not (
            second["expected"] == first["expected"] + 1
            and third["expected"] == second["expected"] + 1
        ):
            continue

        first_second_clock = _has_clock_between(
            clocks,
            first["position"],
            second["position"],
        )

        second_third_clock = _has_clock_between(
            clocks,
            second["position"],
            third["position"],
        )

        if first_second_clock and second_third_clock:

            return True, (
                "Three consecutive incrementing values are "
                "asserted, with positive clock edges between "
                "the observations."
            )

    return False, (
        "No sequence of three consecutive incrementing "
        "literal assertions with clock edges was identified."
    )


# ============================================================
# Scenario 3: Wraparound
# ============================================================

def _analyze_wraparound(
    checks: list[dict],
    clocks: list[dict],
    maximum: Optional[int],
    resets: list[dict],
) -> tuple[bool, str]:

    if maximum is None:

        return False, (
            "Counter width could not be established."
        )

    for first in checks:

        if first["expected"] != maximum:
            continue

        for second in checks:

            if second["expected"] != 0:
                continue

            if second["position"] <= first["position"]:
                continue

            reset_between = any(
                reset["asserted"]
                and first["position"]
                < reset["position"]
                < second["position"]
                for reset in resets
            )

            if reset_between:
                continue

            if _has_clock_between(
                clocks,
                first["position"],
                second["position"],
            ):

                return True, (
                    f"Maximum value ({maximum}) is checked, "
                    "followed by a positive clock edge and a "
                    "zero-value check, without an intervening "
                    "reset assertion."
                )

    return False, (
        "No maximum-to-zero transition without an intervening "
        "reset assertion was identified."
    )


# ============================================================
# Scenario 4: Reset during counting
# ============================================================

def _analyze_reset_during_counting(
    checks: list[dict],
    clocks: list[dict],
    resets: list[dict],
) -> tuple[bool, str]:

    for reset in _get_asserted_resets(resets):

        previous_nonzero_checks = [
            check
            for check in checks
            if check["expected"] > 0
            and check["position"] < reset["position"]
        ]

        if not previous_nonzero_checks:
            continue

        previous_check = previous_nonzero_checks[-1]

        following_clocks = [
            clock
            for clock in clocks
            if clock["edge"] == "posedge"
            and clock["position"] > reset["position"]
        ]

        if not following_clocks:
            continue

        first_clock = following_clocks[0]

        following_zero_checks = [
            check
            for check in checks
            if check["expected"] == 0
            and check["position"] > first_clock["position"]
        ]

        if following_zero_checks:

            return True, (
                "A nonzero value is asserted before reset. "
                "Reset is then asserted, followed by a positive "
                "clock edge and a zero-value assertion."
            )

    return False, (
        "No nonzero observation followed by reset assertion "
        "and a zero-value observation was identified."
    )


# ============================================================
# Scenario 5: Reset held for multiple cycles
# ============================================================

def _analyze_held_reset(
    checks: list[dict],
    clocks: list[dict],
    resets: list[dict],
) -> tuple[bool, str]:

    for reset in _get_asserted_resets(resets):

        # Find the next deassertion of the same reset signal.
        deassertions = [
            event
            for event in resets
            if event["signal"] == reset["signal"]
            and not event["asserted"]
            and event["position"] > reset["position"]
        ]

        end_position = (
            deassertions[0]["position"]
            if deassertions
            else float("inf")
        )

        reset_clocks = [
            clock
            for clock in clocks
            if clock["edge"] == "posedge"
            and reset["position"] < clock["position"] < end_position
        ]

        if len(reset_clocks) < 2:
            continue

        zero_checks = [
            check
            for check in checks
            if check["expected"] == 0
            and reset["position"] < check["position"] < end_position
        ]

        # Require at least one zero check after each of two
        # distinct clock edges.
        checks_after_edges = 0

        for clock in reset_clocks:

            next_clock = next(
                (
                    candidate
                    for candidate in reset_clocks
                    if candidate["position"] > clock["position"]
                ),
                None,
            )

            interval_end = (
                next_clock["position"]
                if next_clock
                else end_position
            )

            if any(
                clock["position"] < check["position"] < interval_end
                for check in zero_checks
            ):
                checks_after_edges += 1

        if checks_after_edges >= 2:

            return True, (
                "Reset remains asserted across multiple positive "
                "clock edges, with zero-value checks after at "
                "least two separate edges."
            )

    return False, (
        "No reset held across multiple clock cycles with "
        "separate zero-value observations was identified."
    )


# ============================================================
# Scenario 6: Synchronous reset
# ============================================================

def _analyze_synchronous_reset(
    checks: list[dict],
    clocks: list[dict],
    resets: list[dict],
) -> tuple[bool, str]:

    for reset in _get_asserted_resets(resets):

        # The reset must be asserted before the observation.
        pre_edge_checks = [
            check
            for check in checks
            if check["expected"] > 0
            and check["position"] > reset["position"]
        ]

        for pre_check in pre_edge_checks:

            # Find the first positive clock edge after the
            # reset assertion and the nonzero observation.
            following_clocks = [
                clock
                for clock in clocks
                if clock["edge"] == "posedge"
                and clock["position"] > pre_check["position"]
            ]

            if not following_clocks:
                continue

            first_clock = following_clocks[0]

            # There must be a zero assertion after that edge.
            post_edge_checks = [
                check
                for check in checks
                if check["expected"] == 0
                and check["position"] > first_clock["position"]
            ]

            if post_edge_checks:

                return True, (
                    "A nonzero value is observed after reset "
                    "assertion but before the next positive "
                    "clock edge. A zero value is then observed "
                    "after the edge."
                )

    return False, (
        "No nonzero observation between reset assertion and "
        "the next positive edge followed by a zero observation "
        "was found."
    )


# ============================================================
# Scenario result builder
# ============================================================

def _scenario(
    scenario_id: str,
    covered: bool,
    evidence: str,
) -> dict:

    return {
        "scenario_id": scenario_id,
        "name": SCENARIO_NAMES[scenario_id],
        "covered": covered,
        "evidence": evidence,
        "method": "static_heuristic",
    }


# ============================================================
# Main analysis
# ============================================================

def analyze_coverage(
    rtl_code: str,
    testbench: str,
) -> dict:
    """
    Analyze static evidence of counter verification.

    Important:
        This function does not execute simulation.
        It does not measure functional coverage.
        It uses static heuristics on RTL and testbench text.
    """

    rtl_code = remove_comments(rtl_code or "")
    testbench = remove_comments(testbench or "")

    design_type = _get_design_type(rtl_code)

    # --------------------------------------------------------
    # Unsupported design
    # --------------------------------------------------------

    if design_type == "unknown":

        return {
            "design_type": "unknown",
            "status": "not_supported",
            "summary": (
                "The RTL design is not recognized by the "
                "counter-specific static analyzer."
            ),
            "score": None,
            "scenarios": [],
            "covered_scenarios": 0,
            "total_scenarios": 0,
        }

    # --------------------------------------------------------
    # Empty testbench
    # --------------------------------------------------------

    if not testbench.strip():

        scenarios = [
            _scenario(
                scenario_id,
                False,
                "No testbench evidence was provided.",
            )
            for scenario_id in COUNTER_SCENARIOS
        ]

        return {
            "design_type": design_type,
            "status": "insufficient",
            "summary": "No testbench evidence was provided.",
            "score": 0.0,
            "scenarios": scenarios,
            "covered_scenarios": 0,
            "total_scenarios": len(COUNTER_SCENARIOS),
        }

    # --------------------------------------------------------
    # Extract testbench information
    # --------------------------------------------------------

    clocks = _extract_clock_events(testbench)
    resets = _extract_reset_assignments(testbench)
    checks = _extract_checks(testbench)

    # Only assertions on count are relevant to this analyzer.
    checks = [
        check
        for check in checks
        if check["signal"].lower() == "count"
    ]

    width = _extract_counter_width(rtl_code)

    maximum = (
        (2 ** width) - 1
        if width is not None
        else None
    )

    # --------------------------------------------------------
    # Analyze individual scenarios
    # --------------------------------------------------------

    reset_edge, reset_edge_evidence = (
        _analyze_reset_at_clock_edge(
            checks,
            clocks,
            resets,
        )
    )

    increment, increment_evidence = (
        _analyze_normal_increment(
            checks,
            clocks,
        )
    )

    wraparound, wraparound_evidence = (
        _analyze_wraparound(
            checks,
            clocks,
            maximum,
            resets,
        )
    )

    reset_counting, reset_counting_evidence = (
        _analyze_reset_during_counting(
            checks,
            clocks,
            resets,
        )
    )

    reset_held, reset_held_evidence = (
        _analyze_held_reset(
            checks,
            clocks,
            resets,
        )
    )

    synchronous_reset, synchronous_reset_evidence = (
        _analyze_synchronous_reset(
            checks,
            clocks,
            resets,
        )
    )

    # --------------------------------------------------------
    # Build result
    # --------------------------------------------------------

    scenario_results = [
        _scenario(
            "reset_at_clock_edge",
            reset_edge,
            reset_edge_evidence,
        ),
        _scenario(
            "normal_increment",
            increment,
            increment_evidence,
        ),
        _scenario(
            "wraparound",
            wraparound,
            wraparound_evidence,
        ),
        _scenario(
            "reset_during_counting",
            reset_counting,
            reset_counting_evidence,
        ),
        _scenario(
            "reset_held",
            reset_held,
            reset_held_evidence,
        ),
        _scenario(
            "synchronous_reset",
            synchronous_reset,
            synchronous_reset_evidence,
        ),
    ]

    total_scenarios = len(scenario_results)

    covered_scenarios = sum(
        1
        for scenario in scenario_results
        if scenario["covered"]
    )

    score = round(
        (covered_scenarios / total_scenarios) * 100,
        1,
    )

    # --------------------------------------------------------
    # Determine status
    # --------------------------------------------------------

    if covered_scenarios == 0:
        status = "insufficient"

    elif covered_scenarios == total_scenarios:
        status = "complete"

    else:
        status = "partial"

    summary = (
        f"Static analysis identified evidence for "
        f"{covered_scenarios} of {total_scenarios} "
        f"counter verification scenarios. "
        f"This is a heuristic evidence score, not measured "
        f"simulation or functional coverage."
    )

    return {
        "design_type": design_type,
        "status": status,
        "summary": summary,
        "score": score,
        "scenarios": scenario_results,
        "covered_scenarios": covered_scenarios,
        "total_scenarios": total_scenarios,
    }
