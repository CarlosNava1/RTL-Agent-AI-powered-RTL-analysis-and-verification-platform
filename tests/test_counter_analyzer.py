
from src.analyzers.counter.analyzer import CounterAnalyzer
from src.models.design_spec import DesignSpec


def test_counter_analyzer_maps_legacy_scenario_id(monkeypatch):
    from src.tools import coverage_analyzer

    def fake_analyze_coverage(rtl_code, testbench):
        return {
            "design_type": "synchronous_reset_binary_counter",
            "status": "partial",
            "score": 50.0,
            "covered_scenarios": 1,
            "total_scenarios": 2,
            "summary": "One of two scenarios identified.",
            "scenarios": [
                {
                    "scenario_id": "normal_increment",
                    "name": "Normal increment",
                    "covered": True,
                    "evidence": "Three incrementing values detected.",
                    "method": "static_heuristic",
                },
                {
                    "scenario_id": "wraparound",
                    "name": "Modulo counter wraparound",
                    "covered": False,
                    "evidence": "No wraparound evidence detected.",
                    "method": "static_heuristic",
                },
            ],
        }

    monkeypatch.setattr(
        coverage_analyzer,
        "analyze_coverage",
        fake_analyze_coverage,
    )

    design = DesignSpec(
        top_module="counter",
        hdl="systemverilog",
        design_type="binary_counter",
    )

    result = CounterAnalyzer().analyze(
        design=design,
        rtl_code="module counter; endmodule",
        testbench="",
    )

    assert result.status == "partial"
    assert result.score == 50.0
    assert result.covered_scenarios == 1
    assert result.total_scenarios == 2

    assert result.scenarios[0].id == "normal_increment"
    assert result.scenarios[1].id == "wraparound"
