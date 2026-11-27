//-----------------------------------------------------------------------------
// File          : sbm_shift_mo.sv
// Author(s)     : Dan Huy
// Project       : Posit MAC IP
// Creation Date : 2026-11-22
// Description   : Stage L2 combinational 2-level 24-bit term shifter for
//                 mul_iter_core_mo (Q24 y_base and y_mant >> (clz + 1)).
//-----------------------------------------------------------------------------

module sbm_shift_mo (
    input  logic [12:0] y_mant,
    input  logic [3:0]  clz,
    input  logic        init_only,
    output wire  [25:0] y_base,
    output wire  [23:0] term
);
    // Q24: hidden bit plus fraction12, followed by twelve exact zero positions.
    assign y_base = {1'b0, y_mant, 12'b0};

    // 2-level shifter: fine shift (0..3) then coarse 4-bit nibble shift (0, 4, 8).
    wire [15:0] y_s1 = (clz[1:0] == 2'd0) ? {y_mant, 3'b000} :
                       (clz[1:0] == 2'd1) ? {1'b0, y_mant, 2'b00} :
                       (clz[1:0] == 2'd2) ? {2'b00, y_mant, 1'b0} :
                                            {3'b000, y_mant};

    assign term = init_only         ? 24'd0 :
                  (clz[3:2] == 2'd0) ? {y_s1, 8'b0} :
                  (clz[3:2] == 2'd1) ? {4'b0, y_s1, 4'b0} :
                                       {8'b0, y_s1};

endmodule
// End of sbm_shift_mo.sv
