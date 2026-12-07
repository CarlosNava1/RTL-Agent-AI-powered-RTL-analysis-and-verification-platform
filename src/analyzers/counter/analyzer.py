from src.analyzers.base import (
    AnalysisResult,
    BaseAnalyzer,
    ScenarioCoverage,
)

from src.models.design_spec import DesignSpec


class CounterAnalyzer(BaseAnalyzer):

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

        # Temporary adapter to the existing implementation.
        # The legacy analyzer will be replaced progressively.

        from src.tools.coverage_analyzer import analyze_coverage

        legacy_result = analyze_coverage(
            rtl_code,
            testbench,
        )

        scenarios = [
            ScenarioCoverage(
                id=item["id"],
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
            score=legacy_result["score"],
            covered_scenarios=legacy_result["covered_scenarios"],
            total_scenarios=legacy_result["total_scenarios"],
            scenarios=scenarios,
            summary=legacy_result["summary"],
            limitations=legacy_result.get("limitations", []),
        )
