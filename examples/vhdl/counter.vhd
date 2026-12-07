library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity counter is
    port (
        clk   : in  std_logic;
        reset : in  std_logic;
        count : out unsigned(3 downto 0)
    );
end entity counter;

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

end architecture rtl;
