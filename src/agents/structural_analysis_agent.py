
from src.graph.state import RTLAgentState
from src.hdl.analysis.pipeline import RTLAnalysisPipeline
from src.hdl.models.design import RTLDesign
from src.analyzers.generic import GenericAnalyzer


def analyze_structure(state: RTLAgentState) -> dict:
    """
    Execute deterministic structural analysis and generic RTL
    inventory before LLM analysis.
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

        # Run the generic analyzer on the canonical RTL IR.
        # This is deliberately separate from verification coverage.
        generic_analysis = {
            "status": "not_available",
            "summary": (
                "Generic analysis could not be executed because "
                "the structural result did not contain an RTLDesign."
            ),
        }

        design_data = result.get("design")

        if isinstance(design_data, dict):
            try:
                design = RTLDesign.from_dict(design_data)

                generic_report = GenericAnalyzer().analyze(
                    design
                )

                generic_analysis = generic_report.model_dump(
                    mode="json"
                )

                print(
                    "[Generic Analysis] Completed: "
                    f"{generic_analysis['inventory']['module_count']} "
                    "modules, "
                    f"{generic_analysis['inventory']['port_count']} "
                    "ports, "
                    f"{generic_analysis['inventory']['process_count']} "
                    "processes."
                )

            except Exception as exc:
                generic_analysis = {
                    "status": "failed",
                    "error": f"{type(exc).__name__}: {exc}",
                    "summary": (
                        "Generic structural inventory failed. "
                        "The original structural analysis is preserved."
                    ),
                }

                print(
                    "[Generic Analysis] Failed: "
                    f"{generic_analysis['error']}"
                )

        result["generic_analysis"] = generic_analysis

        return {
            "structural_analysis": result,
            "structural_analysis_status": result["status"],
            "structural_analysis_summary": summary,
            "generic_analysis": generic_analysis,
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
            "generic_analysis": {
                "status": "not_available",
                "summary": (
                    "Generic analysis was not executed because "
                    "structural analysis failed."
                ),
            },
        }
