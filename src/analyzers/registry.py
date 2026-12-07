from src.analyzers.base import (
    AnalysisResult,
    BaseAnalyzer,
)

from src.analyzers.counter.analyzer import CounterAnalyzer
from src.models.design_spec import DesignSpec


class AnalyzerRegistry:
    """
    Central registry for circuit-specific analyzers.

    New circuit analyzers can be registered without changing
    the registry implementation.
    """

    def __init__(self):
        self._analyzers: list[BaseAnalyzer] = []

    def register(self, analyzer: BaseAnalyzer) -> None:

        if not isinstance(analyzer, BaseAnalyzer):
            raise TypeError(
                "Analyzer must inherit from BaseAnalyzer."
            )

        if any(
            existing.name == analyzer.name
            for existing in self._analyzers
        ):
            raise ValueError(
                f"Analyzer already registered: {analyzer.name}"
            )

        self._analyzers.append(analyzer)

    def get_analyzer(
        self,
        design: DesignSpec,
    ) -> BaseAnalyzer | None:

        for analyzer in self._analyzers:

            if analyzer.supports(design):
                return analyzer

        return None

    def analyze(
        self,
        design: DesignSpec,
        rtl_code: str,
        testbench: str,
    ) -> AnalysisResult:

        analyzer = self.get_analyzer(design)

        if analyzer is None:

            return AnalysisResult(
                design_type=design.design_type,
                status="not_supported",
                coverage_type="unknown",
                score=None,
                covered_scenarios=0,
                total_scenarios=0,
                scenarios=[],
                summary=(
                    "No specialized analyzer is currently "
                    "available for this design."
                ),
                limitations=[
                    "The design has not been matched to a specialized analyzer.",
                    "No coverage score was calculated.",
                ],
            )

        return analyzer.analyze(
            design,
            rtl_code,
            testbench,
        )


def create_default_registry() -> AnalyzerRegistry:
    """
    Create the default analyzer registry.

    Additional analyzers will be registered here as they are developed.
    """

    registry = AnalyzerRegistry()

    registry.register(CounterAnalyzer())

    return registry
