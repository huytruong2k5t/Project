//-----------------------------------------------------------------------------
// File          : posit_pack_prepare_mo.sv
// Author(s)     : Dan Huy
// Project       : Posit MAC IP
// Creation Date : 2026-11-20
// Description   : Timing-optimized P1 encoding for 2-stage Posit(32,3) packer.
//                 Consumes pre-decoded regime/range flags from posit_add_mo S5,
//                 a strict 3-level Radix-4/4/2 33-bit shifter for
//                 {mag_trunc, guard, round}, and a strict 3-LUT-level
//                 Block-OR sticky detector (0 lost sticky bits).
//-----------------------------------------------------------------------------

module posit_pack_prepare_mo (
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
    output logic [30:0] mag_trunc,
    output logic        guard_bit,
    output logic        round_bit,
    output logic        sticky_bit,
    output logic        sign_o,
    output logic [2:0]  special_sel,
    output logic [4:0]  flags_o
);
    localparam logic [2:0] NORMAL   = 3'd0;
    localparam logic [2:0] ZERO     = 3'd1;
    localparam logic [2:0] NAR      = 3'd2;
    localparam logic [2:0] MAXPOS   = 3'd3;
    localparam logic [2:0] MINPOS   = 3'd4;
    localparam logic [2:0] NORM_MAX = 3'd5;
    localparam logic [2:0] NORM_MIN = 3'd6;

    (* max_fanout = 12 *) wire       first_reg_buf = first_reg;
    (* max_fanout = 12 *) wire [4:0] offset_buf    = offset;

    //-------------------------------------------------------------------------
    // 1. Top 33 Bits of Full 59-Bit Payload: {first_reg, ~first_reg, sf[2:0], frac[52:25]}
    //-------------------------------------------------------------------------
    wire [32:0] payload_hi = {first_reg_buf, ~first_reg_buf, sf_lo, frac_hi[28:1]};

    //-------------------------------------------------------------------------
    // 2. Strict 3-Level Radix-4/4/2 Right Shifter (33-bit)
    //-------------------------------------------------------------------------
    wire [32:0] shift_c = (offset_buf[4:3] == 2'd0) ? payload_hi :
                          (offset_buf[4:3] == 2'd1) ? {{8{first_reg_buf}},  payload_hi[32:8]}  :
                          (offset_buf[4:3] == 2'd2) ? {{16{first_reg_buf}}, payload_hi[32:16]} :
                                                      {{24{first_reg_buf}}, payload_hi[32:24]};

    wire [32:0] shift_m = (offset_buf[2:1] == 2'd0) ? shift_c :
                          (offset_buf[2:1] == 2'd1) ? {{2{first_reg_buf}}, shift_c[32:2]} :
                          (offset_buf[2:1] == 2'd2) ? {{4{first_reg_buf}}, shift_c[32:4]} :
                                                      {{6{first_reg_buf}}, shift_c[32:6]};

    wire [32:0] shifted_hi = offset_buf[0] ? {first_reg_buf, shift_m[32:1]} : shift_m;

    //-------------------------------------------------------------------------
    // 3. Exact 3-LUT-Level 4-Group Block-OR Sticky (0 Lost Sticky Bits)
    //-------------------------------------------------------------------------
    wire [30:0] sticky_upper = {sf_lo, frac_hi[28:1]};

    wire g0a = |sticky_upper[3:0];
    wire g0b = |sticky_upper[7:4];
    wire g1a = |sticky_upper[11:8];
    wire g1b = |sticky_upper[15:12];
    wire g2a = |sticky_upper[19:16];
    wire g2b = |sticky_upper[23:20];

    wire [1:0] hi = offset_buf[4:3];
    wire [2:0] lo = offset_buf[2:0];

    wire [6:0] sel_g = (hi == 2'd0) ? sticky_upper[6:0]   :
                       (hi == 2'd1) ? sticky_upper[14:8]  :
                       (hi == 2'd2) ? sticky_upper[22:16] :
                                      sticky_upper[30:24];

    wire f0    = ((lo > 3'd0) && sel_g[0]) || ((lo > 3'd1) && sel_g[1]) || ((lo > 3'd2) && sel_g[2]);
    wire f1    = ((lo > 3'd3) && sel_g[3]) || ((lo > 3'd4) && sel_g[4]) || ((lo > 3'd5) && sel_g[5]);
    wire f2_lo = sticky || frac_hi[0] || ((lo == 3'd7) && sel_g[6]);

    wire c_lo = ((hi >= 2'd1) && (g0a || g0b)) || ((hi >= 2'd2) && g1a);
    wire c_hi = ((hi >= 2'd2) && g1b)          || ((hi == 2'd3) && (g2a || g2b));

    wire normal_sticky = c_lo || c_hi || f0 || f1 || f2_lo;

    //-------------------------------------------------------------------------
    // 4. Range & Exception Classification (Uses Pre-Decoded Bounds from S5)
    //-------------------------------------------------------------------------
    wire nar_eff      = is_nar | flags_in[4];
    wire maxpos_ovf   = sf_gt_max | (|frac_hi) | sticky;
    wire offset_ge_30 = &offset_buf[4:1];

    assign sign_o     = sign;
    assign mag_trunc  = shifted_hi[32:2];
    assign guard_bit  = shifted_hi[1];
    assign round_bit  = shifted_hi[0];
    assign sticky_bit = normal_sticky;

    always_comb begin
        special_sel = NORMAL;
        flags_o     = {1'b0, flags_in[3:0]};

        if (nar_eff) begin
            special_sel = NAR;
            flags_o     = 5'b10000;
        end else if (is_zero) begin
            special_sel = ZERO;
            flags_o     = {1'b0, flags_in[3:0]};
        end else if (sf_ge_max) begin
            special_sel = MAXPOS;
            flags_o     = {1'b0, (flags_in[3] | maxpos_ovf), flags_in[2], (flags_in[1] | maxpos_ovf), flags_in[0]};
        end else if (sf_lt_min) begin
            special_sel = MINPOS;
            flags_o     = {1'b0, flags_in[3], 1'b1, 1'b1, flags_in[0]};
        end else if (offset_ge_30) begin
            special_sel = first_reg_buf ? NORM_MAX : NORM_MIN;
        end
    end

endmodule
//-----------------------------------------------------------------------------
// End of posit_pack_prepare_mo.sv
//-----------------------------------------------------------------------------
