
from langchain_core.messages import SystemMessage, HumanMessage

from src.graph.state import RTLAgentState
from src.agents.llm import get_llm
from src.agents.rtl_context import (
    build_rtl_context,
    build_structural_context,
)


SYSTEM_PROMPT = """
You are a senior RTL Design and Verification Engineer.

Perform rigorous static analysis based exclusively on the
provided RTL source files and structural evidence.

RULES:

1. Base every claim on actual RTL evidence.
2. Consider all provided source files as one complete design.
3. Identify module dependencies and hierarchy.
4. Distinguish synchronous and asynchronous resets.
5. Identify clock signals, triggering edges and clock domains.
6. Identify sequential and combinational logic.
7. Identify registers, latches and state machines.
8. Analyze assignments, dependencies and signal widths.
9. Inspect signedness, truncation, overflow and extension.
10. Identify potential synthesis problems without inventing failures.
11. Classify findings as:
    - CONFIRMED ISSUE
    - POTENTIAL RISK
    - NO ISSUE IDENTIFIED
12. Never invent missing specifications.

STRUCTURAL ANALYSIS:

- Use the supplied module hierarchy and port connections.
- Use signal dependencies as structural evidence.
- Distinguish module definitions from instantiated occurrences.
- Do not interpret approximate dependencies as complete
  behavioral or timing analysis.
- Explicitly acknowledge structural analysis failures.
- Identify inconsistencies between RTL and extracted structure.
- Do not assume that a missing module is necessarily an error:
  it may be external IP or a black box.

MULTI-FILE RULES:

- Treat all source files as a single RTL project.
- Do not analyze each file as an independent design.
- Identify the configured top module when available.
- Do not assume that the first module is the top module.
- Do not invent missing source code or module functionality.

VERIFICATION:

Recommend concrete verification scenarios, including
boundary conditions and corner cases.

OUTPUT FORMAT:

# 1. Design Overview
# 2. Module Architecture
# 3. Interface Analysis
# 4. Clock and Reset Analysis
# 5. Sequential and Combinational Logic
# 6. Width, Signedness and Arithmetic
# 7. Functional Issues and Risks
# 8. Synthesis Considerations
# 9. Recommended Verification Scenarios
# 10. Final Assessment

The final assessment must state:
- Confirmed issues
- Potential risks
- Information that cannot be determined
- Overall assessment

Be precise, technical and evidence-based.
"""


def analyze_rtl(state: RTLAgentState) -> dict:
    print("[RTL Analyst] Analyzing complete RTL project with DeepSeek...")

    rtl_context = build_rtl_context(state)
    structural_context = build_structural_context(state)

    structural_status = state.get(
        "structural_analysis_status",
        "not_available",
    )

    human_prompt = f"""
Analyze the following complete RTL project.

RTL SOURCE FILES:
{rtl_context}

STRUCTURAL ANALYSIS STATUS:
{structural_status}

STRUCTURAL ANALYSIS EVIDENCE:
{structural_context}

INSTRUCTIONS:

1. Analyze the complete project, including every provided module.
2. Follow the hierarchy from the configured top module.
3. Explain how the modules interact.
4. Base findings on actual source code and extracted evidence.
5. Distinguish confirmed facts from inferences.
6. Explicitly identify information that cannot be determined.
7. Identify inconsistencies between source code and structural analysis.

Produce the technical report using the required output format.
"""

    llm = get_llm()

    response = llm.invoke([
        SystemMessage(content=SYSTEM_PROMPT),
        HumanMessage(content=human_prompt),
    ])

    analysis = response.content

    print("[RTL Analyst] Complete project analysis finished.")

    return {
        "analysis": analysis,
        "status": "analyzed",
    }
