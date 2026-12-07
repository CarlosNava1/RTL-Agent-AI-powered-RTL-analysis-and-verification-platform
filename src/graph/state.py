
from typing import NotRequired, TypedDict


class RTLAgentState(TypedDict):
    # Execution metadata
    run_id: str
    started_at: str
    report_json_path: str
    report_markdown_path: str

    # Original RTL
    rtl_code: str

    # Optional RTL project configuration
    rtl_source_files: NotRequired[list[str]]
    rtl_include_dirs: NotRequired[list[str]]
    rtl_defines: NotRequired[dict]
    top_module: NotRequired[str]
    source_file: NotRequired[str]
    hdl_language: NotRequired[str]

    # Structural analysis
    structural_analysis: NotRequired[dict]
    generic_analysis: NotRequired[dict]
    structural_analysis_status: NotRequired[str]
    structural_analysis_summary: NotRequired[dict]

    # RTL analysis
    analysis: str

    # Verification planning
    verification_plan: dict
    verification_plan_status: str
    verification_plan_summary: str

    # Verilator lint
    lint_output: str
    lint_success: bool
    lint_result: NotRequired[dict]

    # Testbench
    testbench: str
    testbench_history: list[dict]

    # Simulation configuration
    simulator: NotRequired[str]
    simulation_engine: NotRequired[str]
    simulation_result: NotRequired[dict]

    # Simulation
    simulation_compile_success: bool
    simulation_success: bool
    simulation_output: str
    simulation_history: list[dict]

    # Automatic debugging
    retry_count: int
    max_debug_attempts: int
    debug_history: list[str]
    repair_analysis_history: list[dict]
    inject_testbench_error: bool

    # Verification traceability
    traceability_status: str
    traceability_summary: str
    traceability_scenarios: list[dict]
    traceability_details: dict

    # Verification coverage analyzer
    coverage_status: str
    coverage_score: float
    coverage_summary: str
    coverage_scenarios: list[dict]
    coverage_details: dict

    # Verification quality gate
    quality_status: str
    quality_review: str
    quality_errors: list[str]
    quality_warnings: list[str]

    # Final review
    review: str
    status: str
