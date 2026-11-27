//-----------------------------------------------------------------------------
// File          : mac_f_mo_diff_tb.sv
// Author(s)     : Dan Huy
// Project       : Posit MAC IP
// Creation Date : 2026-11-20
// Description   : Differential testbench pairing posit_mac_f_mo (DUT) with
//                 frozen posit_mac_f (REF, cfg_ops fixed to 1). Includes
//                 output hold-stability assertion (T7).
//-----------------------------------------------------------------------------
`include "posit_mac.vh"

module mac_f_mo_diff_tb #(
    parameter int LANES = 4
) (
    input  logic        clk,

    // DUT interface (posit_mac_f_mo)
    input  logic        dut_rst_n,
    input  logic        dut_in_valid,
    output wire         dut_in_ready,
    input  logic [31:0] dut_a,
    input  logic [31:0] dut_b,
    input  logic [31:0] dut_c,
    input  logic [3:0]  dut_cfg_n,
    output wire         dut_out_valid,
    input  logic        dut_out_ready,
    output wire  [31:0] dut_d,
    output wire  [4:0]  dut_flags,

    // REF interface (frozen posit_mac_f with OPS=1)
    input  logic        ref_rst_n,
    input  logic        ref_in_valid,
    output wire         ref_in_ready,
    input  logic [31:0] ref_a,
    input  logic [31:0] ref_b,
    input  logic [31:0] ref_c,
    input  logic [3:0]  ref_cfg_n,
    output wire         ref_out_valid,
    input  logic        ref_out_ready,
    output wire  [31:0] ref_d,
    output wire  [4:0]  ref_flags
);

    posit_mac_f_mo #(
        .LANES (LANES)
    ) u_dut (
        .clk       (clk),
        .rst_n     (dut_rst_n),
        .in_valid  (dut_in_valid),
        .in_ready  (dut_in_ready),
        .a         (dut_a),
        .b         (dut_b),
        .c         (dut_c),
        .cfg_n     (dut_cfg_n),
        .out_valid (dut_out_valid),
        .out_ready (dut_out_ready),
        .d         (dut_d),
        .flags     (dut_flags)
    );

    posit_mac_f u_ref (
        .clk       (clk),
        .rst_n     (ref_rst_n),
        .in_valid  (ref_in_valid),
        .in_ready  (ref_in_ready),
        .a         (ref_a),
        .b         (ref_b),
        .c         (ref_c),
        .cfg_n     (ref_cfg_n),
        .cfg_ops   (2'd1),
        .out_valid (ref_out_valid),
        .out_ready (ref_out_ready),
        .d         (ref_d),
        .flags     (ref_flags)
    );

    // T7: Output stability assertion across backpressure stalls
    logic        prev_hold_q;
    logic [31:0] prev_d_q;
    logic [4:0]  prev_flags_q;

    always_ff @(posedge clk) begin
        if (!dut_rst_n) begin
            prev_hold_q  <= 1'b0;
            prev_d_q     <= 32'd0;
            prev_flags_q <= 5'd0;
        end else begin
            if (prev_hold_q) begin
                assert (dut_out_valid == 1'b1)
                    else $fatal(1, "F-MO T7: dut_out_valid dropped during !dut_out_ready");
                assert (dut_d == prev_d_q)
                    else $fatal(1, "F-MO T7: dut_d changed (%08x -> %08x) during hold", prev_d_q, dut_d);
                assert (dut_flags == prev_flags_q)
                    else $fatal(1, "F-MO T7: dut_flags changed (%02x -> %02x) during hold", prev_flags_q, dut_flags);
            end
            prev_hold_q  <= `CK2Q (dut_out_valid && !dut_out_ready);
            prev_d_q     <= `CK2Q dut_d;
            prev_flags_q <= `CK2Q dut_flags;
        end
    end

endmodule
// End of mac_f_mo_diff_tb.sv
