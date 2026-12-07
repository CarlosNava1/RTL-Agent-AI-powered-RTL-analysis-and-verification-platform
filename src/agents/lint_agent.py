
from src.graph.state import RTLAgentState
from src.tools.verilator_lint_multifile import (
    run_verilator_lint,
    run_verilator_lint_files,
)


def lint_rtl(state: RTLAgentState) -> dict:
    print("[Verilator Agent] Running RTL lint...")

    source_files = state.get("rtl_source_files") or []
    top_module = state.get("top_module")

    if not top_module:
        structural_summary = state.get(
            "structural_analysis_summary", {}
        )
        top_module = structural_summary.get("top_module")

    timeout = state.get("lint_timeout", 30)

    try:
        if source_files:
            print(
                f"[Verilator Agent] Multi-file mode: "
                f"{len(source_files)} source files."
            )

            result = run_verilator_lint_files(
                source_files=source_files,
                top_module=top_module,
                include_dirs=state.get("rtl_include_dirs"),
                defines=state.get("rtl_defines"),
                timeout=timeout,
            )
        else:
            result = run_verilator_lint(
                rtl_code=state.get("rtl_code", ""),
                top_module=top_module,
                timeout=timeout,
            )

    except Exception as exc:
        result = {
            "success": False,
            "status": "lint_error",
            "output": f"{type(exc).__name__}: {exc}",
            "returncode": None,
            "duration_seconds": 0.0,
        }

    success = result.get("success", False)

    if success:
        print("[Verilator Agent] Lint PASSED.")
    else:
        print(
            f"[Verilator Agent] Lint FAILED "
            f"({result.get('status', 'unknown')})."
        )

    return {
        "lint_output": result.get("output", ""),
        "lint_success": success,
        "lint_result": result,
        "status": "lint_passed" if success else "lint_failed",
    }
