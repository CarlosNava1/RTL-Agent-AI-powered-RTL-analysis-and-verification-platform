
from src.tools.testbench_analysis import analyze_repair


original = """
module tb_counter;
    initial begin
        if (count !== 4'd0)
            $fatal(1, "FAIL: incorrect reset");

        $display("PASS: All tests passed");
    end
endmodule
"""


def test_unchanged_repair():
    result = analyze_repair(original, original)

    assert result["unchanged"] is True
    assert result["validation"]["valid"] is False


def test_repair_with_changes():
    replacement = """        if (count !== 4'd1)
            $fatal(1, "FAIL: incorrect count");

        $display("PASS: All tests passed");"""

    repaired = original.replace(
        '        $display("PASS: All tests passed");',
        replacement,
    )

    result = analyze_repair(original, repaired)

    assert result["unchanged"] is False
    assert result["added_lines"] > 0
    assert result["validation"]["valid"] is True


def test_repair_removing_checks():
    weakened = """
module tb_counter;
    initial begin
        $display("PASS: All tests passed");
    end
endmodule
"""

    result = analyze_repair(original, weakened)

    assert result["unchanged"] is False
    assert result["validation"]["warnings"]


if __name__ == "__main__":
    test_unchanged_repair()
    test_repair_with_changes()
    test_repair_removing_checks()

    print("PASS: All testbench analysis tests passed")
