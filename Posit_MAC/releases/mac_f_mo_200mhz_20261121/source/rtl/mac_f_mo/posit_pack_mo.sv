//-----------------------------------------------------------------------------
// File          : posit_pack_mo.sv
// Author(s)     : Dan Huy
// Project       : Posit MAC IP
// Creation Date : 2026-11-20
// Description   : 2-stage timing-optimized elastic RNE Posit(32,3) packer
//                 (Option 1B, 200 MHz target) with a 2-slot post-P1 elastic
//                 skid buffer AFTER posit_pack_prepare_mo so the 33-bit P1
//                 shifter/sticky receive registered u_add outputs directly
//                 while in_ready = !p1_skid_valid_q stays purely registered.
//-----------------------------------------------------------------------------
`include "posit_mac.vh"

module posit_pack_mo (
    input  logic        clk,
    input  logic        reset_n,
    input  logic        in_valid,
    output wire         in_ready,
    input  logic        sign,
    input  logic        is_zero,
    input  logic        is_nar,
    input  logic        first_reg,
    input  logic [4:0]  offset,
    input  logic [2:0]  sf_lo,
    input  logic        sf_ge_max,
    input  logic        sf_gt_max,
    input  logic        sf_lt_min,
    input  logic [28:0] frac_hi,
    input  logic        sticky,
    input  logic [4:0]  flags_in,
    output wire         out_valid,
    input  logic        out_ready,
    output wire  [31:0] d,
    output wire  [4:0]  flags
);
    //-------------------------------------------------------------------------
    // Reset Synchronizer
    //-------------------------------------------------------------------------
    (* ASYNC_REG = "TRUE" *) logic meta_sync1;
    (* ASYNC_REG = "TRUE" *) logic meta_sync2;
    wire reset_b_sync_clk = meta_sync2;

    always_ff @(posedge clk or negedge reset_n) begin
        if (!reset_n) begin
            meta_sync1 <= 1'b0;
            meta_sync2 <= 1'b0;
        end else begin
            meta_sync1 <= `CK2Q 1'b1;
            meta_sync2 <= `CK2Q meta_sync1;
        end
    end

    //-------------------------------------------------------------------------
    // Stage P1: 33-bit Radix-4/4/2 Shift & 3-Level Block-OR Sticky (No Input Mux)
    //-------------------------------------------------------------------------
    wire [30:0] p1_mag_trunc_d;
    wire        p1_guard_bit_d;
    wire        p1_round_bit_d;
    wire        p1_sticky_bit_d;
    wire        p1_sign_d;
    wire [2:0]  p1_special_sel_d;
    wire [4:0]  p1_flags_d;

    posit_pack_prepare_mo u_prepare (
        .sign        (sign),
        .is_zero     (is_zero),
        .is_nar      (is_nar),
        .first_reg   (first_reg),
        .offset      (offset),
        .sf_lo       (sf_lo),
        .sf_ge_max   (sf_ge_max),
        .sf_gt_max   (sf_gt_max),
        .sf_lt_min   (sf_lt_min),
        .frac_hi     (frac_hi),
        .sticky      (sticky),
        .flags_in    (flags_in),
        .mag_trunc   (p1_mag_trunc_d),
        .guard_bit   (p1_guard_bit_d),
        .round_bit   (p1_round_bit_d),
        .sticky_bit  (p1_sticky_bit_d),
        .sign_o      (p1_sign_d),
        .special_sel (p1_special_sel_d),
        .flags_o     (p1_flags_d)
    );

    //-------------------------------------------------------------------------
    // Post-P1 2-Slot Elastic Register Stage (Main + Skid, Registered in_ready)
    //-------------------------------------------------------------------------
    (* max_fanout = 12 *) logic p1_main_valid_q;
    (* max_fanout = 8 *) logic p1_skid_valid_q;
    logic                       p2_valid_q;

    (* extract_reset = "no" *) logic [30:0] p1_mag_trunc_q;
    logic                                    p1_guard_bit_q;
    logic                                    p1_round_bit_q;
    logic                                    p1_sticky_bit_q;
    (* max_fanout = 8 *)       logic        p1_sign_q;
    (* max_fanout = 12 *)      logic [2:0]  p1_special_sel_q;
    logic [4:0]                              p1_flags_q;

    (* extract_reset = "no" *) logic [30:0] p1_skid_mag_trunc_q;
    logic                                    p1_skid_guard_bit_q;
    logic                                    p1_skid_round_bit_q;
    logic                                    p1_skid_sticky_bit_q;
    logic                                    p1_skid_sign_q;
    logic [2:0]                              p1_skid_special_sel_q;
    logic [4:0]                              p1_skid_flags_q;

    wire p2_ready       = !p2_valid_q || out_ready;
    wire p1_main_accept = !p1_main_valid_q || p2_ready;

    (* max_fanout = 16 *) wire p1_load_skid = !p1_skid_valid_q && in_valid && !p1_main_accept;
    (* max_fanout = 16 *) wire p1_load_main = p1_main_accept && (p1_skid_valid_q || in_valid);

    assign in_ready  = !p1_skid_valid_q;
    assign out_valid = reset_b_sync_clk && p2_valid_q;

    //-------------------------------------------------------------------------
    // Stage P2: RNE Rounding, Endpoint Clamp & 2's Complement Encoding
    //-------------------------------------------------------------------------
    wire [31:0] d_d;
    wire [4:0]  flags_d;

    (* extract_reset = "no" *) logic [31:0] d_q;
    (* extract_reset = "no" *) logic [4:0]  flags_q;

    posit_pack_finish_mo u_finish (
        .mag_trunc   (p1_mag_trunc_q),
        .guard_bit   (p1_guard_bit_q),
        .round_bit   (p1_round_bit_q),
        .sticky_bit  (p1_sticky_bit_q),
        .sign        (p1_sign_q),
        .special_sel (p1_special_sel_q),
        .flags_in    (p1_flags_q),
        .d           (d_d),
        .flags       (flags_d)
    );

    assign d     = d_q;
    assign flags = flags_q;

    //-------------------------------------------------------------------------
    // Sequential Control & Datapath (Valid-Only Async Reset)
    //-------------------------------------------------------------------------
    always_ff @(posedge clk or negedge reset_b_sync_clk) begin
        if (!reset_b_sync_clk) begin
            p1_skid_valid_q <= 1'b0;
            p1_main_valid_q <= 1'b0;
            p2_valid_q      <= 1'b0;
        end else begin
            if (p1_skid_valid_q) begin
                if (p2_ready) p1_skid_valid_q <= `CK2Q 1'b0;
            end else if (in_valid && !p1_main_accept) begin
                p1_skid_valid_q <= `CK2Q 1'b1;
            end
            if (p1_main_accept) p1_main_valid_q <= `CK2Q (p1_skid_valid_q || in_valid);
            if (p2_ready)       p2_valid_q      <= `CK2Q p1_main_valid_q;
        end
    end

    always_ff @(posedge clk) begin
        if (p1_load_skid) begin
            p1_skid_mag_trunc_q   <= `CK2Q p1_mag_trunc_d;
            p1_skid_guard_bit_q   <= `CK2Q p1_guard_bit_d;
            p1_skid_round_bit_q   <= `CK2Q p1_round_bit_d;
            p1_skid_sticky_bit_q  <= `CK2Q p1_sticky_bit_d;
            p1_skid_sign_q        <= `CK2Q p1_sign_d;
            p1_skid_special_sel_q <= `CK2Q p1_special_sel_d;
            p1_skid_flags_q       <= `CK2Q p1_flags_d;
        end
        if (p1_load_main) begin
            p1_mag_trunc_q   <= `CK2Q (p1_skid_valid_q ? p1_skid_mag_trunc_q   : p1_mag_trunc_d);
            p1_guard_bit_q   <= `CK2Q (p1_skid_valid_q ? p1_skid_guard_bit_q   : p1_guard_bit_d);
            p1_round_bit_q   <= `CK2Q (p1_skid_valid_q ? p1_skid_round_bit_q   : p1_round_bit_d);
            p1_sticky_bit_q  <= `CK2Q (p1_skid_valid_q ? p1_skid_sticky_bit_q  : p1_sticky_bit_d);
            p1_sign_q        <= `CK2Q (p1_skid_valid_q ? p1_skid_sign_q        : p1_sign_d);
            p1_special_sel_q <= `CK2Q (p1_skid_valid_q ? p1_skid_special_sel_q : p1_special_sel_d);
            p1_flags_q       <= `CK2Q (p1_skid_valid_q ? p1_skid_flags_q       : p1_flags_d);
        end
        if (p2_ready && p1_main_valid_q) begin
            d_q     <= `CK2Q d_d;
            flags_q <= `CK2Q flags_d;
        end
    end

endmodule
// End of posit_pack_mo.sv
