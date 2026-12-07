
import json
from datetime import datetime, timezone
from pathlib import Path

from src.graph.state import RTLAgentState


def _build_report_data(state: RTLAgentState) -> dict:
    """Build the complete verification report as a Python dictionary."""

    verification_plan = state.get("verification_plan") or {}

    return {
        "run_id": state.get("run_id"),
        "started_at": state.get("started_at"),
        "finished_at": datetime.now(timezone.utc).isoformat(),

        "status": state.get("status", "unknown"),

        "rtl": {
            "code": state.get("rtl_code", ""),
            "analysis": state.get("analysis", ""),
            "source_files": state.get("rtl_source_files", []),
            "hdl_language": state.get("hdl_language"),
            "top_module": state.get("top_module"),
            "include_dirs": state.get("rtl_include_dirs", []),
            "defines": state.get("rtl_defines", {}),
        },

        "structural_analysis": state.get(
            "structural_analysis", {}
        ),

        "structural_analysis_status": state.get(
            "structural_analysis_status", "not_evaluated"
        ),

        "structural_analysis_summary": state.get(
            "structural_analysis_summary", {}
        ),

        "lint": {
            "success": state.get("lint_success", False),
            "output": state.get("lint_output", ""),
            "details": state.get("lint_result", {}),
        },

        "verification_plan": {
            "status": state.get(
                "verification_plan_status",
                "not_evaluated",
            ),
            "summary": state.get(
                "verification_plan_summary",
                "",
            ),
            "design_type": verification_plan.get(
                "design_type",
                "unknown",
            ),
            "description": verification_plan.get(
                "summary",
                "",
            ),
            "scenarios": verification_plan.get(
                "scenarios",
                [],
            ),
            "limitations": verification_plan.get(
                "limitations",
                [],
            ),
            "scenario_execution_status": (
                "not_measured_individually"
            ),
        },

        "testbench": {
            "code": state.get("testbench", ""),
            "history": state.get("testbench_history", []),
        },

        "simulation": {
            "compile_success": state.get(
                "simulation_compile_success",
                False,
            ),
            "success": state.get(
                "simulation_success",
                False,
            ),
            "output": state.get("simulation_output", ""),
            "history": state.get("simulation_history", []),
        },

        "debug": {
            "retry_count": state.get("retry_count", 0),
            "max_debug_attempts": state.get(
                "max_debug_attempts",
                0,
            ),
            "history": state.get("debug_history", []),
            "repair_analysis": state.get(
                "repair_analysis_history",
                [],
            ),
        },

        "quality": {
            "status": state.get(
                "quality_status",
                "not_evaluated",
            ),
            "review": state.get("quality_review", ""),
            "errors": state.get("quality_errors", []),
            "warnings": state.get("quality_warnings", []),
        },

        "coverage": {
            "status": state.get(
                "coverage_status",
                "not_evaluated",
            ),
            "score": state.get("coverage_score"),
            "summary": state.get("coverage_summary", ""),
            "scenarios": state.get("coverage_scenarios", []),
            "details": state.get("coverage_details", {}),
        },

        "review": state.get("review", ""),
    }


def _markdown_cell(value) -> str:
    """Escape content for safe Markdown table rendering."""

    return (
        str(value)
        .replace("|", "\\|")
        .replace("\n", " ")
        .replace("\r", "")
    )


def _build_markdown_report(data: dict) -> str:
    """Convert report data into a readable Markdown report."""

    rtl = data["rtl"]
    lint = data["lint"]
    plan = data["verification_plan"]
    simulation = data["simulation"]
    debug = data["debug"]
    quality = data["quality"]
    coverage = data["coverage"]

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
        "## 1. RTL Project",
        "",
        f"**HDL language:** `{rtl.get('hdl_language') or 'Auto-detected'}`",
        "",
        f"**Top module:** `{rtl.get('top_module') or 'Not specified'}`",
        "",
        "### Source files",
        "",
    ]

    source_files = rtl.get("source_files", [])

    if source_files:
        for source_file in source_files:
            lines.append(f"- `{source_file}`")
    else:
        lines.append("No source file list available.")

    structural = data.get("structural_analysis", {})
    structural_summary = data.get(
        "structural_analysis_summary", {}
    )

    lines.extend([
        "",
        "## 2. Structural Analysis",
        "",
        f"**Status:** `{data.get('structural_analysis_status', 'not_evaluated')}`",
        "",
    ])

    if structural_summary:
        lines.extend([
            f"- **Modules:** {structural_summary.get('module_count', 'unknown')}",
            f"- **Instances:** {structural_summary.get('hierarchy', {}).get('instance_count', 'unknown')}",
            f"- **Hierarchy valid:** {structural_summary.get('hierarchy', {}).get('valid', 'unknown')}",
            f"- **Errors:** {structural_summary.get('error_count', 'unknown')}",
            f"- **Warnings:** {structural_summary.get('warning_count', 'unknown')}",
            "",
        ])
    else:
        lines.append("No structural summary available.")
        lines.append("")

    structural_issues = structural.get("issues", [])

    if structural_issues:
        lines.extend(["### Structural issues", ""])
        for issue in structural_issues:
            lines.append(f"- {issue}")
        lines.append("")

    lines.extend([
        "## 3. RTL Analysis",
        "",
        rtl["analysis"] or "No RTL analysis available.",
        "",
        "## 4. Verification Plan",
        "",
        f"**Planner status:** `{plan['status']}`",
        "",
        f"**Design type:** `{plan['design_type']}`",
        "",
        plan["description"] or plan["summary"]
        or "No verification plan available.",
        "",
    ])

    planned_scenarios = plan.get("scenarios", [])

    lines.extend([
        f"**Number of planned scenarios:** "
        f"{len(planned_scenarios)}",
        "",
    ])

    if planned_scenarios:
        lines.extend([
            "### Planned verification scenarios",
            "",
            "| ID | Scenario | Priority |",
            "|---|---|---|",
        ])

        for scenario in planned_scenarios:
            scenario_id = _markdown_cell(
                scenario.get("id", "unknown")
            )
            name = _markdown_cell(
                scenario.get("name", "Unnamed scenario")
            )
            priority = _markdown_cell(
                scenario.get("priority", "unknown")
            )

            lines.append(
                f"| {scenario_id} | {name} | {priority} |"
            )

        lines.append("")

        for index, scenario in enumerate(
            planned_scenarios,
            start=1,
        ):
            lines.extend([
                f"### Scenario {index}: "
                f"{scenario.get('name', 'Unnamed scenario')}",
                "",
                f"- **ID:** `{scenario.get('id', 'unknown')}`",
                f"- **Priority:** "
                f"{scenario.get('priority', 'unknown')}",
                f"- **Objective:** "
                f"{scenario.get('objective', 'Not specified')}",
                f"- **Stimulus:** "
                f"{scenario.get('stimulus', 'Not specified')}",
                f"- **Expected result:** "
                f"{scenario.get('expected_result', 'Not specified')}",
                "",
                "**Required checks:**",
                "",
            ])

            checks = scenario.get("checks", [])

            if checks:
                for check in checks:
                    lines.append(f"- {check}")
            else:
                lines.append("- No checks specified.")

            lines.extend([
                "",
                "**Individual execution result:** "
                "Not measured individually.",
                "",
            ])
    else:
        lines.extend([
            "No verification scenarios were generated.",
            "",
        ])

    limitations = plan.get("limitations", [])

    if limitations:
        lines.extend([
            "### Verification plan limitations",
            "",
        ])

        for limitation in limitations:
            lines.append(f"- {limitation}")

        lines.append("")

    lines.extend([
        (
            "> Note: the scenarios above represent the "
            "verification plan generated by the planner. "
            "Their individual execution and pass/fail status "
            "are not currently measured separately."
        ),
        "",
        "## 5. Lint Results",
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
        "## 6. Simulation Results",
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
        "## 7. Verification Quality",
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

    # Verification coverage
    lines.extend([
        "## 8. Verification Coverage Analysis",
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
            "No coverage analysis available.",
        ),
        "",
    ])

    scenarios = coverage.get("scenarios", [])

    if scenarios:
        lines.extend([
            "| Scenario | Status | Evidence |",
            "|---|---|---|",
        ])

        for scenario in scenarios:
            scenario_status = (
                "Covered"
                if scenario.get("covered", False)
                else "Not detected"
            )

            name = _markdown_cell(
                scenario.get("name", "Unknown")
            )
            evidence = _markdown_cell(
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

    limitations = coverage.get(
        "details", {}
    ).get("limitations", [])

    if limitations:
        lines.extend([
            "### Coverage limitations",
            "",
        ])

        for limitation in limitations:
            lines.append(f"- {limitation}")

        lines.append("")

    # Debug and repair history
    lines.extend([
        "## 9. Debug and Repair History",
        "",
        f"**Repair attempts:** {debug['retry_count']}/"
        f"{debug['max_debug_attempts']}",
        "",
    ])

    for index, attempt in enumerate(
        debug["history"],
        start=1,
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

    # Repair analysis
    lines.extend([
        "## 10. Repair Analysis",
        "",
    ])

    for index, repair in enumerate(
        debug["repair_analysis"],
        start=1,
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
            lines.append("**Errors:**")

            for error in errors:
                lines.append(f"- {error}")

            lines.append("")

        if warnings:
            lines.append("**Warnings:**")

            for warning in warnings:
                lines.append(f"- {warning}")

            lines.append("")

    if not debug["repair_analysis"]:
        lines.extend([
            "No repair analysis available.",
            "",
        ])

    # Final review
    lines.extend([
        "## 11. Final Review",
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

    print(
        f"[Report Writer] JSON report saved: {json_path}"
    )

    print(
        f"[Report Writer] Markdown report saved: {markdown_path}"
    )

    return {
        "report_json_path": str(json_path),
        "report_markdown_path": str(markdown_path),
    }
