
import json

import pytest

from src.hdl.analysis.pipeline import (
    RTLAnalysisPipeline,
    RTLAnalysisPipelineError,
)
from src.hdl.models.design import RTLDesign, RTLModule


class FakeFrontend:

    def __init__(self, design):
        self.design = design
        self.parse_called = False
        self.parse_files_called = False
        self.received_arguments = {}

    def parse(self, **kwargs):
        self.parse_called = True
        self.received_arguments = kwargs
        return self.design

    def parse_files(self, **kwargs):
        self.parse_files_called = True
        self.received_arguments = kwargs
        return self.design


@pytest.fixture
def simple_design():
    return RTLDesign(
        hdl="systemverilog",
        top_module="top",
        modules=[
            RTLModule(
                name="top",
                language="systemverilog",
            )
        ],
    )


def test_pipeline_analyzes_existing_design(simple_design):
    pipeline = RTLAnalysisPipeline(
        frontend=FakeFrontend(simple_design),
    )

    result = pipeline.analyze_design(simple_design)

    assert result["status"] == "completed"
    assert result["summary"]["top_module"] == "top"
    assert result["summary"]["module_count"] == 1

    assert "hierarchy" in result
    assert "signal_dependencies" in result
    assert "hierarchical_signals" in result


def test_pipeline_parses_single_file(simple_design):
    frontend = FakeFrontend(simple_design)

    pipeline = RTLAnalysisPipeline(frontend=frontend)

    result = pipeline.analyze(
        rtl_code="module top; endmodule",
        top_module="top",
        language="systemverilog",
    )

    assert frontend.parse_called
    assert result["status"] == "completed"


def test_pipeline_parses_multiple_files(simple_design):
    frontend = FakeFrontend(simple_design)

    pipeline = RTLAnalysisPipeline(frontend=frontend)

    pipeline.analyze(
        source_files=["counter.sv", "top.sv"],
        top_module="top",
        include_dirs=["include"],
        defines={"WIDTH": 8},
    )

    assert frontend.parse_files_called
    assert frontend.received_arguments["top_module"] == "top"
    assert frontend.received_arguments["defines"] == {
        "WIDTH": 8
    }


def test_pipeline_rejects_empty_source():
    pipeline = RTLAnalysisPipeline(
        frontend=FakeFrontend(None),
    )

    with pytest.raises(RTLAnalysisPipelineError):
        pipeline.analyze(rtl_code="")


def test_pipeline_rejects_unsupported_language():
    pipeline = RTLAnalysisPipeline(
        frontend=FakeFrontend(None),
    )

    with pytest.raises(RTLAnalysisPipelineError):
        pipeline.analyze(
            rtl_code="entity top is end entity;",
            language="vhdl",
        )


def test_pipeline_rejects_invalid_design():
    pipeline = RTLAnalysisPipeline(
        frontend=FakeFrontend(None),
    )

    with pytest.raises(RTLAnalysisPipelineError):
        pipeline.analyze_design(None)


def test_pipeline_generates_llm_context(simple_design):
    pipeline = RTLAnalysisPipeline(
        frontend=FakeFrontend(simple_design),
    )

    result = pipeline.analyze_design(simple_design)

    context = result["llm_context"]

    assert context["design"]["top_module"] == "top"
    assert context["design"]["modules"][0]["name"] == "top"
    assert "summary" in context
    assert "issues" in context


def test_pipeline_result_is_json_serializable(simple_design):
    pipeline = RTLAnalysisPipeline(
        frontend=FakeFrontend(simple_design),
    )

    result = pipeline.analyze_design(simple_design)

    serialized = json.dumps(result)

    assert isinstance(serialized, str)
    assert "top" in serialized
