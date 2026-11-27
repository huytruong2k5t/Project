//-----------------------------------------------------------------------------
// File          : posit_add_prepare_mo.sv
// Author(s)     : Dan Huy
// Project       : Posit MAC IP
// Creation Date : 2026-11-20
// Description   : Timing-optimized Stage S1a of 6-stage Posit(32,3) adder
//                 (Option 1B, 200 MHz target). Performs scale/fraction
//                 comparison and alignment delta computation; the 52-bit
//                 operand swap mux moves cleanly to Stage S1b (1 LUT3).
//-----------------------------------------------------------------------------
module posit_add_prepare_mo (
    input  logic               a_sign,
    input  logic               a_is_zero,
    input  logic               a_is_nar,
    input  logic signed [10:0] a_sf,
    input  logic [25:0]        a_frac,
    input  logic               b_sign,
    input  logic               b_is_zero,
    input  logic               b_is_nar,
    input  logic signed [10:0] b_sf,
    input  logic [25:0]        b_frac,
    input  logic [4:0]         flags_in,
    output logic               choose_a,
    output logic [4:0]         shift_amount,
    output logic               clamped,
    output logic               both_nonzero,
    output logic               subtract,
    output logic signed [10:0] sf_base,
    output logic               both_zero,
    output logic               is_nar,
    output logic [3:0]         flags_lo
);
    wire signed [11:0] diff_ab = $signed({a_sf[10], a_sf}) - $signed({b_sf[10], b_sf});
    wire signed [11:0] diff_ba = $signed({b_sf[10], b_sf}) - $signed({a_sf[10], a_sf});

    // Exact signed comparison for 11-bit signed scales: diff_ab[11] == (a_sf < b_sf).
    wire sf_a_lt_b   = diff_ab[11];
    wire sf_equal    = (a_sf == b_sf);
    wire frac_a_ge_b = (a_frac >= b_frac);

    // Effective non-clamped shift is <= F + 2 = 28; delta >= 29 saturates to jam=1.
    wire clamp_ab = !diff_ab[11] && ((|diff_ab[10:5]) || (diff_ab[4:0] > 5'd28));
    wire clamp_ba = !diff_ba[11] && ((|diff_ba[10:5]) || (diff_ba[4:0] > 5'd28));

    // When a_sf == b_sf, sf_base equals a_sf (= b_sf) regardless of frac_a_ge_b.
    wire choose_a_sf = !a_is_zero && (b_is_zero || !sf_a_lt_b);

    assign choose_a     = !a_is_zero && (b_is_zero || (!sf_a_lt_b && (!sf_equal || frac_a_ge_b)));
    assign shift_amount = sf_a_lt_b ? diff_ba[4:0] : diff_ab[4:0];
    assign clamped      = clamp_ab || clamp_ba;
    assign both_nonzero = !a_is_zero && !b_is_zero;
    assign subtract     = both_nonzero && (a_sign != b_sign);
    assign sf_base      = choose_a_sf ? a_sf : b_sf;
    assign both_zero    = a_is_zero && b_is_zero;
    assign is_nar       = a_is_nar || b_is_nar || flags_in[4];
    assign flags_lo     = flags_in[3:0];

endmodule
//-----------------------------------------------------------------------------
// End of posit_add_prepare_mo.sv
//-----------------------------------------------------------------------------
