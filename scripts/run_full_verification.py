from __future__ import annotations

import argparse
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

# Add project root to Python path.
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.graph.workflow import build_graph


DEFAULT_SOURCES = [
    "examples/benchmark_hierarchy/counter.sv",
    "examples/benchmark_hierarchy/comparator.sv",
    "examples/benchmark_hierarchy/system_top.sv",
]


def parse_args():
    parser = argparse.ArgumentParser(
        description="Run the complete RTL-Agent verification workflow."
    )

    parser.add_argument(
        "--sources",
        nargs="+",
        default=DEFAULT_SOURCES,
        help="RTL source files.",
    )

    parser.add_argument(
        "--top",
        default="system_top",
        help="Top-level RTL module.",
    )

    parser.add_argument(
        "--simulator",
        default="auto",
        choices=["auto", "icarus", "verilator", "ghdl"],
        help="Simulation backend.",
    )

    parser.add_argument(
        "--max-debug-attempts",
        type=int,
        default=2,
        help="Maximum automatic testbench repair attempts.",
    )

    parser.add_argument(
        "--include-dirs",
        nargs="*",
        default=[],
        help="RTL include directories.",
    )

    return parser.parse_args()


def load_sources(source_files: list[str]) -> tuple[list[str], str]:
    resolved_files = []
    source_sections = []

    for source in source_files:
        path = (ROOT / source).resolve()

        if not path.exists():
            raise FileNotFoundError(f"RTL source not found: {path}")

        if not path.is_file():
            raise ValueError(f"Not a file: {path}")

        content = path.read_text(encoding="utf-8")

        resolved_files.append(str(path))

        source_sections.extend([
            f"// SOURCE FILE: {path.name}",
            content,
            "",
        ])

    return resolved_files, "\n".join(source_sections)


def main():
    args = parse_args()

    print("=" * 70)
    print("RTL-AGENT: FULL VERIFICATION WORKFLOW")
    print("=" * 70)

    source_files, rtl_code = load_sources(args.sources)

    run_id = datetime.now(timezone.utc).strftime(
        "%Y%m%d_%H%M%S"
    ) + "_" + uuid.uuid4().hex[:8]

    reports_dir = ROOT / "reports"
    reports_dir.mkdir(parents=True, exist_ok=True)

    report_json = reports_dir / f"verification_{run_id}.json"
    report_markdown = reports_dir / f"verification_{run_id}.md"

    started_at = datetime.now(timezone.utc).isoformat()

    initial_state = {
        # Execution metadata
        "run_id": run_id,
        "started_at": started_at,
        "report_json_path": str(report_json),
        "report_markdown_path": str(report_markdown),

        # RTL project
        "rtl_code": rtl_code,
        "rtl_source_files": source_files,
        "rtl_include_dirs": [
            str((ROOT / directory).resolve())
            for directory in args.include_dirs
        ],
        "rtl_defines": {},
        "top_module": args.top,
        "source_file": source_files[0],
        "hdl_language": "systemverilog",

        # RTL analysis
        "analysis": "",

        # Structural analysis
        "structural_analysis": {},
        "structural_analysis_status": "pending",
        "structural_analysis_summary": {},

        # Verification planning
        "verification_plan": {},
        "verification_plan_status": "pending",
        "verification_plan_summary": "",

        # Lint
        "lint_output": "",
        "lint_success": False,
        "lint_result": {},

        # Testbench
        "testbench": "",
        "testbench_history": [],

        # Simulation configuration
        "simulator": args.simulator,

        # Simulation
        "simulation_compile_success": False,
        "simulation_success": False,
        "simulation_output": "",
        "simulation_history": [],
        "simulation_result": {},

        # Debug
        "retry_count": 0,
        "max_debug_attempts": args.max_debug_attempts,
        "debug_history": [],
        "repair_analysis_history": [],
        "inject_testbench_error": False,

        # Traceability
        "traceability_status": "pending",
        "traceability_summary": "",
        "traceability_scenarios": [],
        "traceability_details": {},

        # Coverage
        "coverage_status": "pending",
        "coverage_score": 0.0,
        "coverage_summary": "",
        "coverage_scenarios": [],
        "coverage_details": {},

        # Quality
        "quality_status": "pending",
        "quality_review": "",
        "quality_errors": [],
        "quality_warnings": [],

        # Final review
        "review": "",
        "status": "running",
    }

    print(f"\nRun ID: {run_id}")
    print(f"Top module: {args.top}")
    print(f"Simulator: {args.simulator}")
    print("\nRTL source files:")

    for source in source_files:
        print(f"  - {source}")

    print("\nStarting LangGraph workflow...\n")

    app = build_graph()

    try:
        final_state = app.invoke(
            initial_state,
            config={
                "recursion_limit": 100,
            },
        )

    except Exception as exc:
        print("\nWORKFLOW EXECUTION FAILED")
        print(f"{type(exc).__name__}: {exc}")
        raise

    print("\n" + "=" * 70)
    print("FINAL VERIFICATION RESULTS")
    print("=" * 70)

    print(f"Status: {final_state.get('status', 'unknown')}")
    print(f"Lint successful: {final_state.get('lint_success', False)}")
    print(
        "Simulation compilation successful: "
        f"{final_state.get('simulation_compile_success', False)}"
    )
    print(
        f"Simulation successful: "
        f"{final_state.get('simulation_success', False)}"
    )
    print(
        f"Structural analysis: "
        f"{final_state.get('structural_analysis_status', 'unknown')}"
    )
    print(
        f"Verification quality: "
        f"{final_state.get('quality_status', 'unknown')}"
    )
    print(
        f"Coverage status: "
        f"{final_state.get('coverage_status', 'unknown')}"
    )
    print(
        f"Traceability status: "
        f"{final_state.get('traceability_status', 'unknown')}"
    )

    print("\nReview:")
    print(final_state.get("review", "No review available."))

    print("\nReports:")
    print(f"  JSON: {final_state.get('report_json_path', report_json)}")
    print(
        "  Markdown: "
        f"{final_state.get('report_markdown_path', report_markdown)}"
    )

    print("\n" + "=" * 70)

    return final_state


if __name__ == "__main__":
    main()
