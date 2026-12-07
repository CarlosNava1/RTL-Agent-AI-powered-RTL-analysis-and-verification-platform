
import json
from datetime import datetime, timezone
from pathlib import Path

from src.graph.state import RTLAgentState


def _build_report_data(state: RTLAgentState) -> dict:
    """Build the complete verification report as a Python dictionary."""

    verification_plan = state.get("verification_plan") or {}

    return {
        # Execution metadata
        "run_id": state.get("run_id"),
        "started_at": state.get("started_at"),
        "finished_at": datetime.now(timezone.utc).isoformat(),

        # Final status
        "status": state.get("status", "unknown"),

        # RTL analysis
        "rtl": {
            "code": state.get("rtl_code", ""),
            "analysis": state.get("analysis", ""),
        },

        # Verification plan
        "verification_plan": {
            "status": state.get(
                "verification_plan_status",
                "not_evaluated"
            ),
            "summary": state.get(
                "verification_plan_summary",
                ""
            ),
            "design_type": verification_plan.get(
                "design_type",
                "unknown"
            ),
            "description": verification_plan.get(
                "description",
                ""
            ),
            "scenarios": verification_plan.get(
                "scenarios",
                []
            ),
            "limitations": verification_plan.get(
                "limitations",
                []
            ),
            "scenario_execution_status": "not_measured_individually",
        },

        # Verilator
        "lint": {
            "success": state.get("lint_success", False),
            "output": state.get("lint_output", ""),
        },

        # Testbench
        "testbench": {
            "code": state.get("testbench", ""),
            "history": state.get("testbench_history", []),
        },

        # Simulation
        "simulation": {
            "compile_success": state.get(
                "simulation_compile_success",
                False
            ),
            "success": state.get(
                "simulation_success",
                False
            ),
            "output": state.get(
                "simulation_output",
                ""
            ),
            "history": state.get(
                "simulation_history",
                []
            ),
        },

        # Automatic debugging
        "debug": {
            "retry_count": state.get("retry_count", 0),
            "max_debug_attempts": state.get(
                "max_debug_attempts",
                0
            ),
            "history": state.get("debug_history", []),
            "repair_analysis": state.get(
                "repair_analysis_history",
                []
            ),
        },

        # Verification quality
        "quality": {
            "status": state.get(
                "quality_status",
                "not_evaluated"
            ),
            "review": state.get(
                "quality_review",
                ""
            ),
            "errors": state.get(
                "quality_errors",
                []
            ),
            "warnings": state.get(
                "quality_warnings",
                []
            ),
        },

        # Static verification coverage
        "coverage": {
            "status": state.get(
                "coverage_status",
                "not_evaluated"
            ),
            "score": state.get("coverage_score"),
            "summary": state.get(
                "coverage_summary",
                ""
            ),
            "scenarios": state.get(
                "coverage_scenarios",
                []
            ),
            "details": state.get(
                "coverage_details",
                {}
            ),
        },

        # Verification traceability
        "traceability": {
            "status": state.get(
                "traceability_status",
                "not_evaluated"
            ),
            "summary": state.get(
                "traceability_summary",
                ""
            ),
            "scenarios": state.get(
                "traceability_scenarios",
                []
            ),
            "details": state.get(
                "traceability_details",
                {}
            ),
        },

        # Final review
        "review": state.get("review", ""),
    }


def _escape_markdown_table(value) -> str:
    """Escape values before inserting them into Markdown tables."""

    value = str(value if value is not None else "")

    return (
        value
        .replace("|", "\\|")
        .replace("\n", " ")
        .replace("\r", " ")
    )


def _build_markdown_report(data: dict) -> str:
    """Convert report data into a readable Markdown report."""

    rtl = data["rtl"]
    plan = data["verification_plan"]
    lint = data["lint"]
    simulation = data["simulation"]
    debug = data["debug"]
    quality = data["quality"]
    coverage = data["coverage"]
    traceability = data["traceability"]

    lines = [
        "# RTL-Agent Verification Report",
        "",
        f"**Run ID:** `{data['run_id']}`",
        "",
        f"**Started at:** {data['started_at']}",
        "",
        f"**Finished at:** {data['finished_at']}",
        "",
        f"**Final status:** `{data['status']}`",
        "",
        "---",
        "",
    ]

    # ---------------------------------------------------------
    # 1. RTL Analysis
    # ---------------------------------------------------------

    lines.extend([
        "## 1. RTL Analysis",
        "",
        rtl["analysis"] or "No RTL analysis available.",
        "",
    ])

    # ---------------------------------------------------------
    # 2. Verification Plan
    # ---------------------------------------------------------

    lines.extend([
        "## 2. Verification Plan",
        "",
        f"**Plan status:** `{plan['status']}`",
        "",
        f"**Design type:** `{plan['design_type']}`",
        "",
        plan["summary"] or "No verification plan summary available.",
        "",
    ])

    if plan["description"]:
        lines.extend([
            "### Design description",
            "",
            plan["description"],
            "",
        ])

    planned_scenarios = plan.get("scenarios", [])

    if planned_scenarios:
        lines.extend([
            "### Planned scenarios",
            "",
            "| ID | Scenario | Priority | Objective |",
            "|---|---|---|---|",
        ])

        for scenario in planned_scenarios:
            scenario_id = _escape_markdown_table(
                scenario.get("id", "N/A")
            )
            name = _escape_markdown_table(
                scenario.get("name", "Unnamed")
            )
            priority = _escape_markdown_table(
                scenario.get("priority", "N/A")
            )
            objective = _escape_markdown_table(
                scenario.get("objective", "")
            )

            lines.append(
                f"| {scenario_id} | {name} | "
                f"{priority} | {objective} |"
            )

        lines.append("")
    else:
        lines.extend([
            "No verification scenarios were planned.",
            "",
        ])

    if plan["limitations"]:
        lines.extend([
            "### Plan limitations",
            "",
        ])

        for limitation in plan["limitations"]:
            lines.append(f"- {limitation}")

        lines.append("")

    lines.append(
        "> The verification plan describes intended scenarios. "
        "It does not, by itself, demonstrate that those scenarios "
        "were implemented or passed."
    )
    lines.append("")

    # ---------------------------------------------------------
    # 3. Verification Traceability
    # ---------------------------------------------------------

    lines.extend([
        "## 3. Verification Traceability",
        "",
        f"**Traceability status:** `{traceability['status']}`",
        "",
        traceability["summary"]
        or "No traceability analysis available.",
        "",
    ])

    details = traceability.get("details", {})

    lines.extend([
        f"- **Planned scenarios:** "
        f"{details.get('planned_scenarios', 0)}",
        f"- **Traceable scenarios:** "
        f"{details.get('traceable_scenarios', 0)}",
        f"- **Incomplete scenarios:** "
        f"{details.get('incomplete_scenarios', 0)}",
        f"- **Missing scenarios:** "
        f"{details.get('missing_scenarios', 0)}",
        "",
    ])

    traceability_scenarios = traceability.get("scenarios", [])

    if traceability_scenarios:
        lines.extend([
            "| ID | Scenario | Status | Stimulus | Check | Evidence |",
            "|---|---|---|---|---|---|",
        ])

        for scenario in traceability_scenarios:
            scenario_id = _escape_markdown_table(
                scenario.get("id", "N/A")
            )
            name = _escape_markdown_table(
                scenario.get("name", "Unnamed")
            )
            status = _escape_markdown_table(
                scenario.get("status", "unknown")
            )
            has_stimulus = (
                "Yes"
                if scenario.get("has_stimulus", False)
                else "No"
            )
            has_check = (
                "Yes"
                if scenario.get("has_check", False)
                else "No"
            )
            evidence = _escape_markdown_table(
                scenario.get("evidence", "")
            )

            lines.append(
                f"| {scenario_id} | {name} | {status} | "
                f"{has_stimulus} | {has_check} | {evidence} |"
            )

        lines.append("")
    else:
        lines.extend([
            "No individual traceability scenarios were evaluated.",
            "",
        ])

    lines.extend([
        "> Traceability is a static structural analysis. "
        "It checks whether planned scenarios can be associated "
        "with marked testbench blocks containing stimulus and "
        "checks. It does not prove that the checks are semantically "
        "correct or that each scenario passed independently.",
        "",
    ])

    # ---------------------------------------------------------
    # 4. Lint Results
    # ---------------------------------------------------------

    lines.extend([
        "## 4. Lint Results",
        "",
        f"**Lint successful:** "
        f"{'Yes' if lint['success'] else 'No'}",
        "",
        "### Verilator output",
        "",
        "```text",
        lint["output"] or "No lint diagnostics.",
        "```",
        "",
    ])

    # ---------------------------------------------------------
    # 5. Simulation Results
    # ---------------------------------------------------------

    lines.extend([
        "## 5. Simulation Results",
        "",
        f"**Compilation successful:** "
        f"{'Yes' if simulation['compile_success'] else 'No'}",
        "",
        f"**Simulation successful:** "
        f"{'Yes' if simulation['success'] else 'No'}",
        "",
        "### Simulation output",
        "",
        "```text",
        simulation["output"] or "No simulation output.",
        "```",
        "",
    ])

    # ---------------------------------------------------------
    # 6. Verification Quality
    # ---------------------------------------------------------

    lines.extend([
        "## 6. Verification Quality",
        "",
        f"**Quality status:** `{quality['status']}`",
        "",
        quality["review"] or "No quality review available.",
        "",
    ])

    if quality["errors"]:
        lines.extend([
            "### Quality errors",
            "",
        ])

        for error in quality["errors"]:
            lines.append(f"- {error}")

        lines.append("")

    if quality["warnings"]:
        lines.extend([
            "### Quality warnings",
            "",
        ])

        for warning in quality["warnings"]:
            lines.append(f"- {warning}")

        lines.append("")

    if not quality["errors"] and not quality["warnings"]:
        lines.extend([
            "No quality errors or warnings detected.",
            "",
        ])

    # ---------------------------------------------------------
    # 7. Verification Coverage
    # ---------------------------------------------------------

    lines.extend([
        "## 7. Verification Coverage Analysis",
        "",
        f"**Coverage status:** `{coverage['status']}`",
        "",
    ])

    score = coverage.get("score")

    if score is not None:
        lines.extend([
            f"**Static coverage estimate:** {score}%",
            "",
        ])
    else:
        lines.extend([
            "**Static coverage estimate:** Not available",
            "",
        ])

    lines.extend([
        coverage.get(
            "summary",
            "No coverage analysis available."
        ),
        "",
    ])

    coverage_scenarios = coverage.get("scenarios", [])

    if coverage_scenarios:
        lines.extend([
            "| Scenario | Status | Evidence |",
            "|---|---|---|",
        ])

        for scenario in coverage_scenarios:
            scenario_status = (
                "Covered"
                if scenario.get("covered", False)
                else "Not detected"
            )

            name = _escape_markdown_table(
                scenario.get("name", "Unknown")
            )
            evidence = _escape_markdown_table(
                scenario.get("evidence", "")
            )

            lines.append(
                f"| {name} | {scenario_status} | {evidence} |"
            )

        lines.append("")
    else:
        lines.extend([
            "No individual coverage scenarios were evaluated.",
            "",
        ])

    limitations = coverage.get("details", {}).get(
        "limitations",
        []
    )

    if limitations:
        lines.extend([
            "### Coverage limitations",
            "",
        ])

        for limitation in limitations:
            lines.append(f"- {limitation}")

        lines.append("")

    # ---------------------------------------------------------
    # 8. Debug and Repair History
    # ---------------------------------------------------------

    lines.extend([
        "## 8. Debug and Repair History",
        "",
        f"**Repair attempts:** {debug['retry_count']}/"
        f"{debug['max_debug_attempts']}",
        "",
    ])

    for index, attempt in enumerate(
        debug["history"],
        start=1
    ):
        lines.extend([
            f"### Debug attempt {index}",
            "",
            str(attempt),
            "",
        ])

    if not debug["history"]:
        lines.extend([
            "No automatic repairs were performed.",
            "",
        ])

    # ---------------------------------------------------------
    # 9. Repair Analysis
    # ---------------------------------------------------------

    lines.extend([
        "## 9. Repair Analysis",
        "",
    ])

    for index, repair in enumerate(
        debug["repair_analysis"],
        start=1
    ):
        validation = repair.get("validation", {})

        lines.extend([
            f"### Repair {index}",
            "",
            f"- **Valid:** {validation.get('valid', 'unknown')}",
            f"- **Unchanged:** {repair.get('unchanged', 'unknown')}",
            f"- **Similarity:** {repair.get('similarity', 'unknown')}",
            f"- **Previous checks:** "
            f"{repair.get('previous_checks', 'unknown')}",
            f"- **Candidate checks:** "
            f"{repair.get('candidate_checks', 'unknown')}",
            f"- **Previous $fatal:** "
            f"{repair.get('previous_fatals', 'unknown')}",
            f"- **Candidate $fatal:** "
            f"{repair.get('candidate_fatals', 'unknown')}",
            "",
        ])

        errors = validation.get("errors", [])
        warnings = validation.get("warnings", [])

        if errors:
            lines.extend([
                "**Errors:**",
                "",
            ])

            for error in errors:
                lines.append(f"- {error}")

            lines.append("")

        if warnings:
            lines.extend([
                "**Warnings:**",
                "",
            ])

            for warning in warnings:
                lines.append(f"- {warning}")

            lines.append("")

    if not debug["repair_analysis"]:
        lines.extend([
            "No repair analysis available.",
            "",
        ])

    # ---------------------------------------------------------
    # 10. Final Review
    # ---------------------------------------------------------

    lines.extend([
        "## 10. Final Review",
        "",
        data["review"] or "No final review available.",
        "",
        "---",
        "",
        "*Generated automatically by RTL-Agent.*",
        "",
    ])

    return "\n".join(lines)


def save_report(state: RTLAgentState) -> dict:
    """Save verification results as JSON and Markdown files."""

    print("[Report Writer] Generating verification reports...")

    reports_dir = Path("reports")
    reports_dir.mkdir(parents=True, exist_ok=True)

    run_id = state.get("run_id", "unknown")

    report_data = _build_report_data(state)

    json_path = (
        reports_dir / f"verification_{run_id}.json"
    )

    markdown_path = (
        reports_dir / f"verification_{run_id}.md"
    )

    # Save JSON report
    with json_path.open("w", encoding="utf-8") as file:
        json.dump(
            report_data,
            file,
            indent=4,
            ensure_ascii=False,
            default=str,
        )

    # Save Markdown report
    markdown_report = _build_markdown_report(report_data)

    with markdown_path.open("w", encoding="utf-8") as file:
        file.write(markdown_report)

    print(f"[Report Writer] JSON report: {json_path}")
    print(f"[Report Writer] Markdown report: {markdown_path}")
    print("[Report Writer] Reports generated successfully.")

    return {
        "report_json_path": str(json_path),
        "report_markdown_path": str(markdown_path),
    }
