// Measurement wrapper only: explicit global clock buffer, no logic changes.
module mac_f_mo_ppa_top #(
    parameter int LANES = 4
) (
    input  logic        clk,
    input  logic        rst_n,
    input  logic        in_valid,
    output wire         in_ready,
    input  logic [31:0] a,
    input  logic [31:0] b,
    input  logic [31:0] c,
    input  logic [3:0]  cfg_n,
    output wire         out_valid,
    input  logic        out_ready,
    output wire  [31:0] d,
    output wire  [4:0]  flags
);
    wire clk_core;
    BUFG u_clk (
        .I (clk),
        .O (clk_core)
    );

    posit_mac_f_mo #(
        .LANES (LANES)
    ) u_dut (
        .clk       (clk_core),
        .rst_n     (rst_n),
        .in_valid  (in_valid),
        .in_ready  (in_ready),
        .a         (a),
        .b         (b),
        .c         (c),
        .cfg_n     (cfg_n),
        .out_valid (out_valid),
        .out_ready (out_ready),
        .d         (d),
        .flags     (flags)
    );
endmodule
