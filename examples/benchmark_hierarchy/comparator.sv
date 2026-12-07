
module comparator #(
    parameter WIDTH = 4
) (
    input  logic [WIDTH-1:0] value,
    input  logic [WIDTH-1:0] threshold,
    output logic             reached
);

    assign reached = (value >= threshold);

endmodule
