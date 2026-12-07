from __future__ import annotations

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from src.hdl.analysis.pipeline import RTLAnalysisPipeline


def main() -> int:
    benchmark_dir = PROJECT_ROOT / "examples" / "benchmark_hierarchy"

    source_files = [
        benchmark_dir / "counter.sv",
        benchmark_dir / "comparator.sv",
        benchmark_dir / "system_top.sv",
    ]

    for source_file in source_files:
        if not source_file.is_file():
            raise FileNotFoundError(
                f"RTL source file not found: {source_file}"
            )

    print("=" * 70)
    print("RTL-AGENT: STRUCTURAL PIPELINE BENCHMARK")
    print("=" * 70)

    pipeline = RTLAnalysisPipeline()

    result = pipeline.analyze(
        source_files=source_files,
        top_module="system_top",
    )

    summary = result["summary"]

    print("\n[1] ANALYSIS SUMMARY")
    print(json.dumps(summary, indent=2, default=str))

    print("\n[2] HIERARCHICAL SIGNAL CONNECTIONS")

    hierarchical = result["hierarchical_signals"]
    edges = hierarchical.get("edges", [])

    print(f"Total connections/dependencies: {len(edges)}")

    for edge in edges:
        print(json.dumps(edge, indent=2, default=str))

    print("\n[3] VALIDATION")

    checks = {
        "Three RTL modules extracted": summary["module_count"] == 3,
        "Correct top module": summary["top_module"] == "system_top",
        "Two module instances found": (
            summary["hierarchy"]["instance_count"] == 2
        ),
        "Three module occurrences found": (
            summary["hierarchical_signals"][
                "module_occurrence_count"
            ] == 3
        ),
        "Seven port connections found": (
            summary["hierarchical_signals"][
                "port_connection_count"
            ] == 7
        ),
        "No structural errors": summary["error_count"] == 0,
    }

    serialized_edges = json.dumps(edges, default=str)

    checks["Counter output connection reconstructed"] = (
        "system_top.u_counter.count" in serialized_edges
        and "system_top.count" in serialized_edges
    )

    checks["Comparator input connection reconstructed"] = (
        "system_top.u_comparator.value" in serialized_edges
        and "system_top.count" in serialized_edges
    )

    passed = 0

    for description, success in checks.items():
        print(f"[{'PASS' if success else 'FAIL'}] {description}")
        passed += int(success)

    print(f"\nRESULT: {passed}/{len(checks)} checks passed")

    if passed != len(checks):
        return 1

    print("\nStructural pipeline benchmark completed successfully.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
