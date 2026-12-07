
`timescale 1ns/1ps

module tb_system_top;

    logic clk;
    logic rst_n;
    logic enable;
    logic [3:0] threshold;

    logic [3:0] count;
    logic reached;

    system_top dut (
        .clk      (clk),
        .rst_n    (rst_n),
        .enable   (enable),
        .threshold(threshold),
        .count    (count),
        .reached  (reached)
    );

    always #5 clk = ~clk;

    initial begin
        clk = 0;
        rst_n = 0;
        enable = 0;
        threshold = 4'd2;

        // Reset
        repeat (2) @(posedge clk);
        #1;

        if (count !== 4'd0)
            $fatal(1, "FAIL: reset expected count=0, got=%0d", count);

        // First increment
        rst_n = 1;
        enable = 1;

        @(posedge clk);
        #1;

        if (count !== 4'd1)
            $fatal(1, "FAIL: expected count=1, got=%0d", count);

        if (reached !== 1'b0)
            $fatal(1, "FAIL: reached should be 0 at count=1");

        // Second increment
        @(posedge clk);
        #1;

        if (count !== 4'd2)
            $fatal(1, "FAIL: expected count=2, got=%0d", count);

        if (reached !== 1'b1)
            $fatal(1, "FAIL: reached should be 1 at count=2");

        // Disable counter: value must hold
        enable = 0;

        @(posedge clk);
        #1;

        if (count !== 4'd2)
            $fatal(1, "FAIL: counter should hold at 2");

        $display("PASS: hierarchical counter/comparator verified");
        $display("Final count=%0d reached=%0b", count, reached);

        $finish;
    end

endmodule
