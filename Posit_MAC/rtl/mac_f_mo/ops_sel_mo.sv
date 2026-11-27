//-----------------------------------------------------------------------------
// File          : ops_sel_mo.sv
// Author(s)     : Dan Huy
// Project       : Posit MAC IP
// Creation Date : 2026-11-21
// Description   : Timing-optimized Operand-Swap selector with fixed OPS=1
//                 (minimum popcount -> iterative multiplier x_frac).
//                 Computes sign(d_lo + d_hi) in 3 LUT6 levels via 3-bit carry
//                 c3 = carry(d_lo[2:0] + d_hi[2:0]) so choose_b & bypass fold
//                 into a single Level-4 LUT6 for every x_disp/y_disp output.
//-----------------------------------------------------------------------------

module ops_sel_mo (
    input  logic        [11:0] frac_a,
    input  logic        [11:0] frac_b,
    input  logic               s_a,
    input  logic               s_b,
    input  logic signed [10:0] sf_a,
    input  logic signed [10:0] sf_b,
    input  logic               bypass,
    output logic        [11:0] x_disp,
    output logic        [12:0] y_disp,
    output logic               sign_o,
    output logic signed [10:0] sf_o
);
    function automatic logic [2:0] popcount6(input logic [5:0] v);
        popcount6 = {2'b00, v[0]} + {2'b00, v[1]} + {2'b00, v[2]}
                  + {2'b00, v[3]} + {2'b00, v[4]} + {2'b00, v[5]};
    endfunction

    // Level 1 (1 LUT6): Independent 6-bit popcounts
    wire [2:0] da_lo = popcount6(frac_a[5:0]);
    wire [2:0] da_hi = popcount6(frac_a[11:6]);
    wire [2:0] db_lo = popcount6(frac_b[5:0]);
    wire [2:0] db_hi = popcount6(frac_b[11:6]);

    // Level 2 (1 LUT6, exact 6 inputs each): signed 6-bit slice differences (-6..+6)
    wire signed [3:0] d_lo = $signed({1'b0, db_lo}) - $signed({1'b0, da_lo});
    wire signed [3:0] d_hi = $signed({1'b0, db_hi}) - $signed({1'b0, da_hi});

    // Level 3 (1 LUT6, exact 6 inputs): 3-bit low sum carry
    /* verilator lint_off UNUSEDSIGNAL */
    wire [3:0] sum_lo3 = {1'b0, d_lo[2:0]} + {1'b0, d_hi[2:0]};
    /* verilator lint_on UNUSEDSIGNAL */
    wire c3 = sum_lo3[3];

    // Negative iff (d_lo + d_hi) < 0; folds with bypass & frac_a/frac_b into 1 LUT6.
    wire choose_b = (d_lo[3] & d_hi[3]) | ((d_lo[3] ^ d_hi[3]) & ~c3);

    // Level 4 (1 LUT6 per bit): Operand select & bypass zeroing
    assign x_disp = bypass ? 12'd0  : (choose_b ? frac_b : frac_a);
    assign y_disp = bypass ? 13'd0  : {1'b1, (choose_b ? frac_a : frac_b)};
    assign sign_o = bypass ? 1'b0   : (s_a ^ s_b);
    assign sf_o   = bypass ? 11'sd0 : (sf_a + sf_b);

endmodule
//-----------------------------------------------------------------------------
// End of ops_sel_mo.sv
//-----------------------------------------------------------------------------
