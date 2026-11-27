//-----------------------------------------------------------------------------
// File          : posit_mac_f_mo.sv
// Author(s)     : Dan Huy
// Project       : Posit MAC IP
// Creation Date : 2026-11-20
// Description   : Multi-outstanding FULL_TERM26/Q24 fused Posit(32,3) MAC top.
//                 All logic lives in mac_f_mo_wrapper #(.LANES(LANES)).
//-----------------------------------------------------------------------------
module posit_mac_f_mo #(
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

    mac_f_mo_wrapper #(
        .LANES (LANES)
    ) u_wrapper (
        .clk       (clk),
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
// End of posit_mac_f_mo.sv
