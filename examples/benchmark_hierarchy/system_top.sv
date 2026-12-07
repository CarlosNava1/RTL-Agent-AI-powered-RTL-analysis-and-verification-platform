
module system_top (
    input  logic       clk,
    input  logic       rst_n,
    input  logic       enable,
    input  logic [3:0] threshold,

    output logic [3:0] count,
    output logic       reached
);

    counter #(
        .WIDTH(4)
    ) u_counter (
        .clk   (clk),
        .rst_n (rst_n),
        .enable(enable),
        .count (count)
    );

    comparator #(
        .WIDTH(4)
    ) u_comparator (
        .value    (count),
        .threshold(threshold),
        .reached  (reached)
    );

endmodule
