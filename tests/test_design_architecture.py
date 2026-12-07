import pytest

from src.models.design_spec import (
    DesignSpec,
    PortSpec,
    ClockDomainSpec,
    ResetSpec,
)

from src.analyzers.base import BaseAnalyzer
from src.analyzers.registry import (
    AnalyzerRegistry,
    create_default_registry,
)


def test_design_spec_serialization():

    design = DesignSpec(
        top_module="counter",
        hdl="systemverilog",
        design_type="binary_counter",
        ports=[
            PortSpec(
                name="clk",
                direction="input",
            ),
            PortSpec(
                name="count",
                direction="output",
                width=4,
            ),
        ],
        clock_domains=[
            ClockDomainSpec(
                name="main_clock",
                clock_signal="clk",
                edge="posedge",
            )
        ],
        resets=[
            ResetSpec(
                signal="rst",
                reset_type="synchronous",
                polarity="active_high",
                associated_clock="clk",
            )
        ],
    )

    serialized = design.to_dict()
    restored = DesignSpec.from_dict(serialized)

    assert restored.top_module == "counter"
    assert restored.hdl == "systemverilog"
    assert restored.ports[1].width == 4
    assert restored.resets[0].reset_type == "synchronous"


def test_design_spec_accepts_unknown_information():

    design = DesignSpec(
        top_module="unknown_design",
        hdl="unknown",
    )

    assert design.design_type == "unknown"
    assert design.confidence is None
    assert design.clock_domains == []


def test_default_registry_selects_counter_analyzer():

    registry = create_default_registry()

    design = DesignSpec(
        top_module="counter",
        hdl="systemverilog",
        design_type="binary_counter",
    )

    analyzer = registry.get_analyzer(design)

    assert analyzer is not None
    assert analyzer.name == "counter_analyzer"


def test_registry_does_not_invent_analyzer_for_unknown_design():

    registry = create_default_registry()

    design = DesignSpec(
        top_module="custom_processor",
        hdl="systemverilog",
        design_type="unknown",
    )

    result = registry.analyze(
        design=design,
        rtl_code="module custom_processor; endmodule",
        testbench="",
    )

    assert result.status == "not_supported"
    assert result.score is None
    assert result.total_scenarios == 0


def test_registry_rejects_duplicate_analyzers():

    registry = create_default_registry()

    with pytest.raises(ValueError):
        from src.analyzers.counter.analyzer import CounterAnalyzer

        registry.register(CounterAnalyzer())
