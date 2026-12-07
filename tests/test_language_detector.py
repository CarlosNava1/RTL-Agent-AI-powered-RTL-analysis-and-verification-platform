
from src.hdl.language_detector import (
    HDLLanguage,
    detect_hdl_language,
)


def test_detect_vhdl():
    rtl = """
    library ieee;
    use ieee.std_logic_1164.all;

    entity counter is
    end entity;

    architecture rtl of counter is
    begin
    end architecture;
    """

    result = detect_hdl_language(rtl)

    assert result.language == HDLLanguage.VHDL
    assert result.confidence > 0


def test_detect_systemverilog():
    rtl = """
    module counter(input logic clk);
        always_ff @(posedge clk) begin
        end
    endmodule
    """

    result = detect_hdl_language(rtl)

    assert result.language == HDLLanguage.SYSTEMVERILOG


def test_detect_verilog():
    rtl = """
    module counter(input wire clk);
        reg count;
        always @(posedge clk)
            count <= ~count;
    endmodule
    """

    result = detect_hdl_language(rtl)

    assert result.language == HDLLanguage.VERILOG


def test_ignore_verilog_comments():
    rtl = """
    // module fake;
    /*
       always_ff @(posedge clk);
    */
    module counter;
    endmodule
    """

    result = detect_hdl_language(rtl)

    assert result.language == HDLLanguage.VERILOG


def test_ignore_vhdl_comments():
    rtl = """
    -- entity fake is
    library ieee;
    use ieee.std_logic_1164.all;

    entity counter is
    end entity;

    architecture rtl of counter is
    begin
    end architecture;
    """

    result = detect_hdl_language(rtl)

    assert result.language == HDLLanguage.VHDL


def test_detect_mixed_languages():
    rtl = """
    module counter;
    endmodule
    """

    tb = """
    entity tb_counter is
    end entity;
    """

    result = detect_hdl_language(rtl, tb)

    assert result.language == HDLLanguage.MIXED


def test_unknown_language():
    result = detect_hdl_language(
        "this is not recognizable HDL"
    )

    assert result.language == HDLLanguage.UNKNOWN


def test_empty_sources():
    result = detect_hdl_language("", "")

    assert result.language == HDLLanguage.UNKNOWN
    assert result.confidence == 0.0


def test_detection_evidence_is_serializable():
    result = detect_hdl_language(
        "module counter; endmodule"
    )

    data = result.to_dict()

    assert data["language"] == "verilog"
    assert isinstance(data["evidence"], list)
