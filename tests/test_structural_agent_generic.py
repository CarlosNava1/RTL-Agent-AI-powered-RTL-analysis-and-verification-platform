
from src.agents import structural_analysis_agent
from src.hdl.models.design import RTLDesign, RTLModule, RTLPort


def test_structural_agent_runs_generic_analysis(monkeypatch):
    design = RTLDesign(
        hdl="systemverilog",
        top_module="top",
        modules=[
            RTLModule(
                name="top",
                language="systemverilog",
                ports=[
                    RTLPort(
                        name="clk",
                        direction="input",
                        width=1,
                    ),
                    RTLPort(
                        name="result",
                        direction="output",
                        width=8,
                    ),
                ],
            )
        ],
    )

    class FakePipeline:
        def analyze(self, **kwargs):
            return {
                "status": "completed",
                "design": design.to_dict(),
                "summary": {
                    "module_count": 1,
                    "issue_count": 0,
                },
            }

    monkeypatch.setattr(
        structural_analysis_agent,
        "RTLAnalysisPipeline",
        FakePipeline,
    )

    result = structural_analysis_agent.analyze_structure(
        {"rtl_code": "module top; endmodule"}
    )

    assert result["structural_analysis_status"] == "completed"

    generic = result["generic_analysis"]

    assert generic["status"] == "completed"
    assert generic["inventory"]["module_count"] == 1
    assert generic["inventory"]["input_port_count"] == 1
    assert generic["inventory"]["output_port_count"] == 1

    assert (
        result["structural_analysis"]["generic_analysis"]["status"]
        == "completed"
    )
