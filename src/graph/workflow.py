from langgraph.graph import StateGraph, START, END

from src.graph.state import RTLAgentState

from src.agents.structural_analysis_agent import analyze_structure
from src.agents.rtl_analyst import analyze_rtl
from src.agents.lint_agent import lint_rtl
from src.agents.verification_planner import plan_verification
from src.agents.test_generator import generate_testbench
from src.agents.simulation_agent import simulate_rtl
from src.agents.debug_agent import debug_testbench
from src.agents.traceability_agent import analyze_traceability
from src.agents.reviewer import review_results
from src.agents.report_writer import save_report


def route_after_lint(state: RTLAgentState) -> str:
    if state["lint_success"]:
        return "verification_planner"

    return "review_results"


def route_after_simulation(state: RTLAgentState) -> str:
    if state["simulation_success"]:
        return "verification_traceability"

    retry_count = state.get("retry_count", 0)
    max_attempts = state.get("max_debug_attempts", 3)

    if retry_count < max_attempts:
        return "debug_testbench"

    return "verification_traceability"


def route_after_debug(state: RTLAgentState) -> str:
    if state.get("status") == "testbench_repaired":
        return "simulate_rtl"

    retry_count = state.get("retry_count", 0)
    max_attempts = state.get("max_debug_attempts", 3)

    if retry_count < max_attempts:
        return "debug_testbench"

    return "verification_traceability"


def build_graph():

    workflow = StateGraph(RTLAgentState)

    # Structural and LLM analysis
    workflow.add_node(
        "structural_analysis",
        analyze_structure,
    )

    workflow.add_node("analyze_rtl", analyze_rtl)
    workflow.add_node("lint_rtl", lint_rtl)

    # Verification
    workflow.add_node(
        "verification_planner",
        plan_verification,
    )

    workflow.add_node(
        "generate_testbench",
        generate_testbench,
    )

    workflow.add_node("simulate_rtl", simulate_rtl)
    workflow.add_node("debug_testbench", debug_testbench)

    workflow.add_node(
        "verification_traceability",
        analyze_traceability,
    )

    workflow.add_node("review_results", review_results)
    workflow.add_node("save_report", save_report)

    # Initial pipeline
    workflow.add_edge(START, "structural_analysis")
    workflow.add_edge("structural_analysis", "analyze_rtl")
    workflow.add_edge("analyze_rtl", "lint_rtl")

    # Lint routing
    workflow.add_conditional_edges(
        "lint_rtl",
        route_after_lint,
        {
            "verification_planner": "verification_planner",
            "review_results": "review_results",
        },
    )

    # Verification planning
    workflow.add_edge(
        "verification_planner",
        "generate_testbench",
    )

    # Test generation and simulation
    workflow.add_edge(
        "generate_testbench",
        "simulate_rtl",
    )

    # Simulation routing
    workflow.add_conditional_edges(
        "simulate_rtl",
        route_after_simulation,
        {
            "debug_testbench": "debug_testbench",
            "verification_traceability": (
                "verification_traceability"
            ),
        },
    )

    # Automatic repair loop
    workflow.add_conditional_edges(
        "debug_testbench",
        route_after_debug,
        {
            "simulate_rtl": "simulate_rtl",
            "debug_testbench": "debug_testbench",
            "verification_traceability": (
                "verification_traceability"
            ),
        },
    )

    # Traceability
    workflow.add_edge(
        "verification_traceability",
        "review_results",
    )

    # Final review and report
    workflow.add_edge(
        "review_results",
        "save_report",
    )

    workflow.add_edge("save_report", END)

    return workflow.compile()
