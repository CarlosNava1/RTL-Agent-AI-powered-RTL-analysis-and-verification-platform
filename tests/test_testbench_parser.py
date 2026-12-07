from src.verification.testbench_parser import parse_testbench


def test_extracts_direct_fatal_assertion():
    tb = """
    initial begin
        if (count !== 4'b0000)
            $fatal(1, "Reset failed");
    end
    """

    result = parse_testbench(tb)

    assert len(result["checks"]) == 1
    assert result["checks"][0]["signal"] == "count"
    assert result["checks"][0]["expected"] == 0


def test_extracts_clock_events():
    tb = """
    initial begin
        @(posedge clk);
        @(negedge clk);
    end
    """

    result = parse_testbench(tb)

    assert len(result["clock_events"]) == 2
    assert result["clock_events"][0]["edge"] == "posedge"
    assert result["clock_events"][1]["edge"] == "negedge"


def test_extracts_reset_assignments():
    tb = """
    initial begin
        rst = 1'b1;
        rst = 1'b0;
    end
    """

    result = parse_testbench(tb)

    assert len(result["reset_assignments"]) == 2
    assert result["reset_assignments"][0]["asserted"] is True
    assert result["reset_assignments"][1]["asserted"] is False


def test_comments_are_not_counted():
    tb = """
    // if (count !== 4'b0000) $fatal;
    /*
       @(posedge clk);
       rst = 1'b1;
    */
    """

    result = parse_testbench(tb)

    assert result["checks"] == []
    assert result["clock_events"] == []
    assert result["reset_assignments"] == []


def test_extracts_multiple_expected_values():
    tb = """
    if (count !== 4'd5) $fatal(1, "Expected five");
    if (count !== 4'hF) $fatal(1, "Expected fifteen");
    """

    result = parse_testbench(tb)

    assert [item["expected"] for item in result["checks"]] == [5, 15]
