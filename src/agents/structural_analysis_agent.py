from src.graph.state import RTLAgentState
from src.hdl.analysis.pipeline import RTLAnalysisPipeline


def analyze_structure(state: RTLAgentState) -> dict:
    """
    Execute deterministic structural analysis before LLM analysis.
    """

    print("[Structural Analysis] Starting RTL analysis...")

    pipeline = RTLAnalysisPipeline()

    try:
        source_files = state.get("rtl_source_files")

        if source_files:
            result = pipeline.analyze(
                source_files=source_files,
                top_module=state.get("top_module"),
                include_dirs=state.get("rtl_include_dirs"),
                defines=state.get("rtl_defines"),
            )

        else:
            result = pipeline.analyze(
                rtl_code=state.get("rtl_code", ""),
                top_module=state.get("top_module"),
                source_file=state.get(
                    "source_file",
                    "design.sv",
                ),
                language=state.get(
                    "hdl_language",
                    "systemverilog",
                ),
            )

        summary = result["summary"]

        print(
            "[Structural Analysis] Completed: "
            f"{summary['module_count']} modules, "
            f"{summary['issue_count']} issues."
        )

        return {
            "structural_analysis": result,
            "structural_analysis_status": result["status"],
            "structural_analysis_summary": summary,
        }

    except Exception as exc:
        error_message = (
            f"{type(exc).__name__}: {exc}"
        )

        print(
            "[Structural Analysis] Failed: "
            f"{error_message}"
        )

        return {
            "structural_analysis": {
                "status": "failed",
                "error": error_message,
                "summary": {},
                "issues": [],
            },
            "structural_analysis_status": "failed",
            "structural_analysis_summary": {
                "status": "failed",
                "error": error_message,
            },
        }
