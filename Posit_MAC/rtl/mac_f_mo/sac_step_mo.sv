//-----------------------------------------------------------------------------
// File          : sac_step_mo.sv
// Author(s)     : Dan Huy
// Project       : Posit MAC IP
// Creation Date : 2026-11-22
// Description   : Stage L1 combinational step for mul_iter_core_mo (approximate12
//                 FULL_TERM26/Q24 iterative multiplier lane):
//                   - In-place leading-'1' clear via MSB prefix-OR (fx_next)
//                   - Direct 12-bit CLZ[3:0] encoder for Stage L2 term shift
//                   - Termination & truncation detection (is_init, is_last, cut_d)
//-----------------------------------------------------------------------------

module sac_step_mo (
    input  logic [11:0] fx,
    input  logic [3:0]  rem,
    output wire  [11:0] fx_next,
    output wire  [3:0]  clz,
    output wire         is_init,
    output wire         is_last,
    output wire         cut_d
);
    // In-place clear of highest '1' bit via MSB prefix-OR (independent of CLZ)
    wire hi6_any = |fx[11:6];
    wire mid_any = |fx[5:1];
    assign fx_next[11] = 1'b0;
    assign fx_next[10] = fx[10] & fx[11];
    assign fx_next[9]  = fx[9]  & (|fx[11:10]);
    assign fx_next[8]  = fx[8]  & (|fx[11:9]);
    assign fx_next[7]  = fx[7]  & (|fx[11:8]);
    assign fx_next[6]  = fx[6]  & (|fx[11:7]);
    assign fx_next[5]  = fx[5]  & hi6_any;
    assign fx_next[4]  = fx[4]  & (hi6_any | fx[5]);
    assign fx_next[3]  = fx[3]  & (hi6_any | (|fx[5:4]));
    assign fx_next[2]  = fx[2]  & (hi6_any | (|fx[5:3]));
    assign fx_next[1]  = fx[1]  & (hi6_any | (|fx[5:2]));
    assign fx_next[0]  = fx[0]  & (hi6_any | mid_any);

    // Direct 12-bit CLZ (0..11) for L2 shift
    wire n2_vld = |fx[11:8];
    wire n1_vld = |fx[7:4];
    wire [1:0] n2_pos = fx[11] ? 2'd0 : (fx[10] ? 2'd1 : (fx[9] ? 2'd2 : 2'd3));
    wire [1:0] n1_pos = fx[7]  ? 2'd0 : (fx[6]  ? 2'd1 : (fx[5] ? 2'd2 : 2'd3));
    wire [1:0] n0_pos = fx[3]  ? 2'd0 : (fx[2]  ? 2'd1 : (fx[1] ? 2'd2 : 2'd3));
    assign clz = n2_vld ? {2'd0, n2_pos} : (n1_vld ? {2'd1, n1_pos} : {2'd2, n0_pos});

    // Termination & approximation truncation flags
    wire fx_zero_lo  = ~(|fx[5:0]);
    wire fx_zero_hi  = ~(|fx[11:6]);
    wire fx_le1_lo   = ((fx[5:0]  & (fx[5:0]  - 6'd1)) == 6'd0);
    wire fx_le1_hi   = ((fx[11:6] & (fx[11:6] - 6'd1)) == 6'd0);
    wire rem_is_zero = ~(|rem);
    wire rem_is_one  = (rem == 4'd1);
    wire rem_le1     = ~(|rem[3:1]);
    wire fx_is_zero  = fx_zero_lo && fx_zero_hi;
    wire exhausted   = (fx_zero_hi && fx_le1_lo) || (fx_zero_lo && fx_le1_hi);

    assign is_init = fx_is_zero || rem_is_zero;
    assign is_last = exhausted || rem_le1;
    assign cut_d   = (!fx_is_zero && rem_is_zero) || (!exhausted && rem_is_one);

endmodule
// End of sac_step_mo.sv
