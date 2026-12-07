
import shutil

import pytest

from src.simulators.ghdl import GHDLSimulator
from src.simulators.manager import SimulationManager


pytestmark = pytest.mark.skipif(
    shutil.which("ghdl") is None,
    reason="GHDL is not installed",
)


RTL = """
library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity counter is
    port (
        clk   : in std_logic;
        reset : in std_logic;
        count : out unsigned(3 downto 0)
    );
end entity;

architecture rtl of counter is
    signal count_reg : unsigned(3 downto 0) := (others => '0');
begin
    process(clk, reset)
    begin
        if reset = '1' then
            count_reg <= (others => '0');
        elsif rising_edge(clk) then
            count_reg <= count_reg + 1;
        end if;
    end process;

    count <= count_reg;
end architecture;
"""


TB_PASS = """
library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use std.env.all;

entity tb_counter is
end entity;

architecture sim of tb_counter is
    signal clk   : std_logic := '0';
    signal reset : std_logic := '1';
    signal count : unsigned(3 downto 0);

    constant CLK_PERIOD : time := 10 ns;
begin
    clk <= not clk after CLK_PERIOD / 2;

    dut: entity work.counter
        port map (
            clk => clk,
            reset => reset,
            count => count
        );

    stimulus: process
    begin
        reset <= '1';
        wait for 20 ns;

        reset <= '0';
        wait for 10 ns;

        assert count = to_unsigned(1, 4)
            report "Counter failed at 1"
            severity failure;

        wait for 40 ns;

        assert count = to_unsigned(5, 4)
            report "Counter failed at 5"
            severity failure;

        report "PASS: Counter verified" severity note;
        stop;
        wait;
    end process;
end architecture;
"""


TB_FAIL = """
library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use std.env.all;

entity tb_counter is
end entity;

architecture sim of tb_counter is
    signal clk   : std_logic := '0';
    signal reset : std_logic := '1';
    signal count : unsigned(3 downto 0);
begin
    clk <= not clk after 5 ns;

    dut: entity work.counter
        port map (
            clk => clk,
            reset => reset,
            count => count
        );

    stimulus: process
    begin
        wait for 20 ns;
        reset <= '0';
        wait for 10 ns;

        assert count = to_unsigned(99, 4)
            report "FAIL: Unexpected counter value"
            severity failure;

        report "PASS" severity note;
        stop;
        wait;
    end process;
end architecture;
"""


def test_ghdl_is_available():
    simulator = GHDLSimulator()
    assert simulator.is_available()


def test_vhdl_entity_detection():
    simulator = GHDLSimulator()

    code = """
    -- entity fake_entity is
    entity tb_counter is
    end entity;
    """

    assert simulator.get_entity_name(code) == "tb_counter"


def test_simulation_passes():
    simulator = GHDLSimulator()

    result = simulator.simulate(RTL, TB_PASS)

    assert result.compile_success is True
    assert result.execution_success is True
    assert result.verification_passed is True
    assert result.pass_marker_found is True
    assert result.status == "passed"


def test_simulation_detects_assertion_failure():
    simulator = GHDLSimulator()

    result = simulator.simulate(RTL, TB_FAIL)

    assert result.compile_success is True
    assert result.verification_passed is False
    assert result.status in {
        "failure_marker_detected",
        "simulation_failed",
    }


def test_invalid_rtl():
    simulator = GHDLSimulator()

    result = simulator.simulate("", TB_PASS)

    assert result.status == "invalid_rtl"


def test_invalid_testbench():
    simulator = GHDLSimulator()

    result = simulator.simulate(RTL, "")

    assert result.status == "invalid_testbench"


def test_invalid_timeout():
    simulator = GHDLSimulator()

    result = simulator.simulate(RTL, TB_PASS, timeout=0)

    assert result.status == "invalid_timeout"


def test_manager_explicit_ghdl():
    manager = SimulationManager()

    result = manager.run(
        rtl_code=RTL,
        testbench=TB_PASS,
        simulator="ghdl",
    )

    assert result["simulator"] == "ghdl"
    assert result["status"] == "passed"
    assert result["verification_passed"] is True
