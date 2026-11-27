//-----------------------------------------------------------------------------
// File          : posit_add_align_mo.sv
// Author(s)     : Dan Huy
// Project       : Posit MAC IP
// Creation Date : 2026-11-20
// Description   : Timing-optimized Stage S2 of 6-stage Posit(32,3) adder
//                 (Option 1B v2, 200 MHz target). Consumes pre-coarse-shifted
//                 y_coarse & coarse_tail from S1b and completes fine Radix-4/2
//                 right shift + fine tail in strictly 2 LUT levels (LUT6 -> LUT5).
//-----------------------------------------------------------------------------
module posit_add_align_mo (
    input  logic [29:0] y_coarse,
    input  logic        coarse_tail,
    input  logic [6:0]  sel_g,
    input  logic [2:0]  shift_lo,
    input  logic        clamped,
    input  logic        both_nonzero,
    output logic [30:0] y,
    output logic        alignment_tail
);
    // 1. Strict 2-level fine Radix-4/2 right shift (0..7 bits)
    wire [29:0] s_m = (shift_lo[2:1] == 2'd0) ? y_coarse :
                      (shift_lo[2:1] == 2'd1) ? {2'd0, y_coarse[29:2]} :
                      (shift_lo[2:1] == 2'd2) ? {4'd0, y_coarse[29:4]} :
                                                {6'd0, y_coarse[29:6]};

    wire [29:0] shifted_full = shift_lo[0] ? {1'b0, s_m[29:1]} : s_m;

    // 2. Strict 2-level fine alignment_tail completion
    wire f0 = ((shift_lo > 3'd0) && sel_g[0]) || ((shift_lo > 3'd1) && sel_g[1]) || ((shift_lo > 3'd2) && sel_g[2]);
    wire f1 = ((shift_lo > 3'd3) && sel_g[3]) || ((shift_lo > 3'd4) && sel_g[4]) || ((shift_lo > 3'd5) && sel_g[5]);
    wire f2 = (shift_lo == 3'd7) && sel_g[6];

    wire raw_tail = coarse_tail || f0 || f1 || f2;

    // 3. Final aligned Y and tail formation
    assign y[30]          = 1'b0;
    assign y[29:1]        = (both_nonzero && !clamped) ? shifted_full[29:1] : 29'd0;
    assign y[0]           = both_nonzero && (clamped || shifted_full[0] || raw_tail);
    assign alignment_tail = both_nonzero && (clamped || raw_tail);

endmodule
//-----------------------------------------------------------------------------
// End of posit_add_align_mo.sv
//-----------------------------------------------------------------------------
