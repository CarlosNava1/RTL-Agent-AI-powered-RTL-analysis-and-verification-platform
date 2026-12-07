library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity tb_counter is
end entity tb_counter;

architecture sim of tb_counter is

    signal clk   : std_logic := '0';
    signal reset : std_logic := '1';
    signal count : unsigned(3 downto 0);

    constant CLK_PERIOD : time := 10 ns;

begin

    clk <= not clk after CLK_PERIOD / 2;

    dut: entity work.counter
        port map (
            clk   => clk,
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

        report "PASS: Counter verified"
            severity note;

        wait;

    end process;

end architecture sim;
