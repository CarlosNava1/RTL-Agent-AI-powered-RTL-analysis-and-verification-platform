
from pathlib import Path
import sys

# Add project root to Python import path.
PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from src.hdl.parser.verilator.frontend import (
    VerilatorFrontend,
    VerilatorFrontendError,
)
from src.hdl.analysis.hierarchical_signals import (
    HierarchicalSignalAnalyzer,
)


BENCHMARK_DIR = PROJECT_ROOT / "examples" / "benchmark_hierarchy"

SOURCE_FILES = [
    "counter.sv",
    "comparator.sv",
    "system_top.sv",
]


def load_rtl_sources():
    sources = []

    for filename in SOURCE_FILES:
        path = BENCHMARK_DIR / filename

        if not path.exists():
            raise FileNotFoundError(f"RTL source not found: {path}")

        sources.append(path.read_text(encoding="utf-8"))

    return "\n\n".join(sources)


def main():
    print("=" * 65)
    print("RTL-AGENT - HIERARCHICAL RTL BENCHMARK")
    print("=" * 65)

    rtl_code = load_rtl_sources()

    print("\n[1] Running Verilator frontend...")

    frontend = VerilatorFrontend()

    design = frontend.parse(
        rtl_code=rtl_code,
        top_module="system_top",
        source_file="benchmark_hierarchy.sv",
        language="systemverilog",
    )

    print("\n[2] RTL extraction")
    print("-" * 65)

    print(f"Top module: {design.top_module}")
    print(f"HDL: {design.hdl}")
    print(f"Modules extracted: {len(design.modules)}")

    instance_count = sum(
        len(module.instances) for module in design.modules
    )
    print(f"Instances extracted: {instance_count}")

    for module in design.modules:
        print(f"\nModule: {module.name}")

        print("  Ports:")
        for port in module.ports:
            print(
                f"    {port.direction:6} "
                f"{port.name:15} width={port.width}"
            )

        print("  Instances:")
        for instance in module.instances:
            print(
                f"    {instance.instance_name} -> "
                f"{instance.module_type}"
            )
            for port, expression in instance.port_connections.items():
                print(f"        .{port}({expression})")

        print("  Processes:")
        for process in module.processes:
            print(
                f"    {process.name}: kind={process.kind}, "
                f"reads={process.reads}, writes={process.writes}"
            )

    print("\n[3] Hierarchical signal analysis")
    print("-" * 65)

    analyzer = HierarchicalSignalAnalyzer()
    report = analyzer.analyze(design)

    print(f"Hierarchy valid: {report.hierarchy_valid}")
    print(f"Module occurrences: {report.module_occurrence_count}")
    print(f"Signals: {report.signal_count}")
    print(f"Process dependencies: {report.dependency_count}")
    print(f"Port connections: {report.port_connection_count}")

    print("\nSignal nodes:")
    for node in report.nodes:
        print(
            f"  {node.qualified_name:45} "
            f"{node.category:6} {node.direction or ''}"
        )

    print("\nSignal edges:")
    for edge in report.edges:
        print(
            f"  {edge.source} --[{edge.relation}]--> {edge.target}"
        )

    print("\n[4] Analysis issues")
    print("-" * 65)

    if not report.issues:
        print("No issues reported.")
    else:
        for issue in report.issues:
            print(
                f"  [{issue.severity.upper()}] "
                f"{issue.code}: {issue.message}"
            )

    print("\n[5] Benchmark checks")
    print("-" * 65)

    module_names = {module.name for module in design.modules}

    top = next(
        (module for module in design.modules
         if module.name == "system_top"),
        None,
    )

    checks = {
        "Top module is system_top":
            design.top_module == "system_top",

        "All three modules extracted":
            {"system_top", "counter", "comparator"}.issubset(
                module_names
            ),

        "Two top-level instances extracted":
            top is not None and len(top.instances) == 2,

        "Hierarchy has three occurrences":
            report.module_occurrence_count == 3,

        "Counter output connected to top count":
            any(
                edge.source == "system_top.u_counter.count"
                and edge.target == "system_top.count"
                and edge.relation == "port_connection"
                for edge in report.edges
            ),

        "Top count connected to comparator input":
            any(
                edge.source == "system_top.count"
                and edge.target == "system_top.u_comparator.value"
                and edge.relation == "port_connection"
                for edge in report.edges
            ),
    }

    passed = 0

    for description, result in checks.items():
        print(f"  [{'PASS' if result else 'FAIL'}] {description}")
        passed += bool(result)

    print(f"\nChecks passed: {passed}/{len(checks)}")

    print("\nUncertainties:")
    for uncertainty in design.uncertainties:
        print(f"  - {uncertainty}")

    if passed != len(checks):
        print("\nBENCHMARK: NOT FULLY VALIDATED")
        return 1

    print("\nBENCHMARK: ALL STRUCTURAL CHECKS PASSED")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (VerilatorFrontendError, FileNotFoundError, ValueError) as exc:
        print(f"\nERROR: {exc}", file=sys.stderr)
        sys.exit(1)
