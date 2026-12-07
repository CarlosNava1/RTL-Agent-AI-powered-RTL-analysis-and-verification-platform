
import pytest

from src.simulators.base import BaseSimulator
from src.simulators.manager import SimulationManager
from src.simulators.registry import SimulatorRegistry
from src.simulators.result import SimulationResult


class FakeSimulator(BaseSimulator):

    def __init__(self, name, available=True):
        self.name = name
        self.available = available

    def is_available(self):
        return self.available

    def simulate(self, rtl_code, testbench, timeout=30):
        return SimulationResult(
            simulator=self.name,
            status="passed",
            compile_success=True,
            simulation_success=True,
            execution_success=True,
            verification_passed=True,
            output=f"PASS: {self.name}",
        )


def build_registry(
    icarus_available=True,
    verilator_available=True,
    ghdl_available=None,
):
    registry = SimulatorRegistry()

    registry.register(
        FakeSimulator("icarus", icarus_available)
    )

    registry.register(
        FakeSimulator("verilator", verilator_available)
    )

    if ghdl_available is not None:
        registry.register(
            FakeSimulator("ghdl", ghdl_available)
        )

    return registry


# ---------------------------------------------------------
# Existing simulator selection tests
# ---------------------------------------------------------

def test_auto_prefers_icarus():
    manager = SimulationManager(build_registry())

    result = manager.run(
        rtl_code="module dut; endmodule",
        testbench="module tb; endmodule",
        simulator="auto",
    )

    assert result["simulator"] == "icarus"
    assert result["verification_passed"] is True


def test_auto_falls_back_to_verilator():
    manager = SimulationManager(
        build_registry(icarus_available=False)
    )

    result = manager.run(
        rtl_code="module dut; endmodule",
        testbench="module tb; endmodule",
        simulator="auto",
    )

    assert result["simulator"] == "verilator"
    assert result["verification_passed"] is True


def test_auto_returns_no_simulator_available():
    manager = SimulationManager(
        build_registry(
            icarus_available=False,
            verilator_available=False,
        )
    )

    result = manager.run(
        rtl_code="module dut; endmodule",
        testbench="module tb; endmodule",
        simulator="auto",
    )

    assert result["status"] == "no_simulator_available"
    assert result["verification_passed"] is False


def test_explicit_icarus_selection():
    manager = SimulationManager(build_registry())

    result = manager.run(
        rtl_code="module dut; endmodule",
        testbench="module tb; endmodule",
        simulator="icarus",
    )

    assert result["simulator"] == "icarus"


def test_explicit_verilator_selection():
    manager = SimulationManager(build_registry())

    result = manager.run(
        rtl_code="module dut; endmodule",
        testbench="module tb; endmodule",
        simulator="verilator",
    )

    assert result["simulator"] == "verilator"


def test_unsupported_simulator():
    manager = SimulationManager(build_registry())

    result = manager.run(
        rtl_code="module dut; endmodule",
        testbench="module tb; endmodule",
        simulator="questa",
    )

    assert result["status"] == "unsupported_simulator"


def test_explicit_unavailable_simulator():
    manager = SimulationManager(
        build_registry(icarus_available=False)
    )

    result = manager.run(
        rtl_code="module dut; endmodule",
        testbench="module tb; endmodule",
        simulator="icarus",
    )

    assert result["status"] == "simulator_not_available"


def test_duplicate_registration():
    registry = SimulatorRegistry()

    registry.register(FakeSimulator("icarus"))

    with pytest.raises(ValueError):
        registry.register(FakeSimulator("icarus"))


def test_unknown_registry_simulator():
    registry = SimulatorRegistry()

    with pytest.raises(KeyError):
        registry.get("unknown")


# ---------------------------------------------------------
# HDL source fixtures
# ---------------------------------------------------------

VHDL_RTL = """
library ieee;
use ieee.std_logic_1164.all;

entity counter is
    port (
        clk : in std_logic
    );
end entity counter;

architecture rtl of counter is
begin
end architecture rtl;
"""


VHDL_TB = """
entity tb_counter is
end entity tb_counter;

architecture sim of tb_counter is
begin
end architecture sim;
"""


SYSTEMVERILOG_RTL = """
module counter (
    input logic clk,
    output logic [3:0] count
);
    always_ff @(posedge clk)
        count <= count + 1;
endmodule
"""


VERILOG_RTL = """
module counter (
    input wire clk,
    output reg [3:0] count
);
    always @(posedge clk)
        count <= count + 1;
endmodule
"""


# ---------------------------------------------------------
# Automatic HDL-based simulator selection
# ---------------------------------------------------------

def test_auto_selects_ghdl_for_vhdl():
    manager = SimulationManager(
        build_registry(ghdl_available=True)
    )

    result = manager.run(
        rtl_code=VHDL_RTL,
        testbench=VHDL_TB,
        simulator="auto",
    )

    assert result["simulator"] == "ghdl"
    assert result["hdl_language"] == "vhdl"
    assert result["verification_passed"] is True


def test_auto_selects_icarus_for_systemverilog():
    manager = SimulationManager(build_registry())

    result = manager.run(
        rtl_code=SYSTEMVERILOG_RTL,
        testbench="",
        simulator="auto",
    )

    assert result["simulator"] == "icarus"
    assert result["hdl_language"] == "systemverilog"


def test_auto_selects_icarus_for_verilog():
    manager = SimulationManager(build_registry())

    result = manager.run(
        rtl_code=VERILOG_RTL,
        testbench="",
        simulator="auto",
    )

    assert result["simulator"] == "icarus"
    assert result["hdl_language"] == "verilog"


def test_auto_reports_unknown_language():
    manager = SimulationManager(build_registry())

    result = manager.run(
        rtl_code="some unknown source",
        testbench="",
        simulator="auto",
    )

    assert result["status"] == "unknown_hdl_language"
    assert result["simulator"] == "none"


def test_auto_reports_mixed_languages():
    manager = SimulationManager(
        build_registry(ghdl_available=True)
    )

    result = manager.run(
        rtl_code=VHDL_RTL,
        testbench=VERILOG_RTL,
        simulator="auto",
    )

    assert result["status"] == "mixed_hdl_languages"
    assert result["simulator"] == "none"


def test_auto_reports_missing_ghdl():
    manager = SimulationManager(
        build_registry(ghdl_available=False)
    )

    result = manager.run(
        rtl_code=VHDL_RTL,
        testbench=VHDL_TB,
        simulator="auto",
    )

    assert result["status"] == "no_simulator_available"
    assert result["hdl_language"] == "vhdl"


def test_explicit_ghdl_selection():
    manager = SimulationManager(
        build_registry(ghdl_available=True)
    )

    result = manager.run(
        rtl_code=VHDL_RTL,
        testbench=VHDL_TB,
        simulator="ghdl",
    )

    assert result["simulator"] == "ghdl"
    assert result["verification_passed"] is True
