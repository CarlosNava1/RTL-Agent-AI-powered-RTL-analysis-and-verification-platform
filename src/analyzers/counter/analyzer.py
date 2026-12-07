
from src.analyzers.base import (
    AnalysisResult,
    BaseAnalyzer,
    ScenarioCoverage,
)

from src.models.design_spec import DesignSpec


class CounterAnalyzer(BaseAnalyzer):
    """
    Specialized static analyzer for binary counters.

    This analyzer currently adapts the legacy counter coverage
    implementation. Its results are static heuristic estimates,
    not measured functional or simulation coverage.
    """

    name = "counter_analyzer"

    supported_design_types = (
        "binary_counter",
        "synchronous_reset_binary_counter",
    )

    def supports(self, design: DesignSpec) -> bool:
        normalized_type = design.design_type.lower()

        return (
            normalized_type in self.supported_design_types
            or "binary_counter" in design.features
        )

    def analyze(
        self,
        design: DesignSpec,
        rtl_code: str,
        testbench: str,
    ) -> AnalysisResult:
        from src.tools.coverage_analyzer import analyze_coverage

        legacy_result = analyze_coverage(
            rtl_code,
            testbench,
        )

        scenarios = [
            ScenarioCoverage(
                id=item["scenario_id"],
                name=item["name"],
                covered=item["covered"],
                evidence=item["evidence"],
                method="static_heuristic",
            )
            for item in legacy_result.get("scenarios", [])
        ]

        return AnalysisResult(
            design_type=legacy_result["design_type"],
            status=legacy_result["status"],
            coverage_type="static_heuristic",
            score=legacy_result.get("score"),
            covered_scenarios=legacy_result["covered_scenarios"],
            total_scenarios=legacy_result["total_scenarios"],
            scenarios=scenarios,
            summary=legacy_result["summary"],
            limitations=legacy_result.get(
                "limitations",
                [
                    "Results are based on static heuristics.",
                    "Simulation coverage is not measured.",
                ],
            ),
        )
