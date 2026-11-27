//-----------------------------------------------------------------------------
// File          : posit_pack_finish_mo.sv
// Author(s)     : Dan Huy
// Project       : Posit MAC IP
// Creation Date : 2026-11-21
// Description   : Timing-optimized P2 combinational RNE rounding & 2's
//                 complement encoding (1b3, 200 MHz 8/8 F1 closure).
//                 Removes the 31-bit &/| endpoint clamp trees from P2 because
//                 in Posit(32,3) NORMAL mode (-240 <= sf <= 239) offset <= 29
//                 and any offset >= 30 clamp is pre-classified in P1 via
//                 NORM_MAX/NORM_MIN.
//-----------------------------------------------------------------------------

module posit_pack_finish_mo (
    input  logic [30:0] mag_trunc,
    input  logic        guard_bit,
    input  logic        round_bit,
    input  logic        sticky_bit,
    input  logic        sign,
    input  logic [2:0]  special_sel,
    input  logic [4:0]  flags_in,
    output logic [31:0] d,
    output logic [4:0]  flags
);
    localparam logic [2:0] NORMAL   = 3'd0;
    localparam logic [2:0] ZERO     = 3'd1;
    localparam logic [2:0] NAR      = 3'd2;
    localparam logic [2:0] MAXPOS   = 3'd3;
    localparam logic [2:0] MINPOS   = 3'd4;
    localparam logic [2:0] NORM_MAX = 3'd5;
    localparam logic [2:0] NORM_MIN = 3'd6;

    localparam logic [31:0] POS_MAX_MAG = 32'h7FFF_FFFF;
    localparam logic [31:0] POS_MIN_MAG = 32'h0000_0001;
    localparam logic [31:0] NEG_MAX_MAG = 32'h8000_0001;
    localparam logic [31:0] NEG_MIN_MAG = 32'hFFFF_FFFF;
    localparam logic [31:0] NAR_PATTERN = 32'h8000_0000;

    //-------------------------------------------------------------------------
    // 1. Round-to-Nearest-Even (RNE) & Merged Sign/Rounding Carry Chain
    //-------------------------------------------------------------------------
    wire        round_up         = guard_bit & (mag_trunc[0] | round_bit | sticky_bit);
    wire [31:0] signed_base      = {1'b0, mag_trunc} ^ {32{sign}};
    wire        signed_increment = sign ^ round_up;
    wire [31:0] rounded_signed   = signed_base + {31'd0, signed_increment};

    wire [31:0] min_encoded = sign ? NEG_MIN_MAG : POS_MIN_MAG;
    wire [31:0] max_encoded = sign ? NEG_MAX_MAG : POS_MAX_MAG;

    //-------------------------------------------------------------------------
    // 2. Final Output & Flag Selection
    //-------------------------------------------------------------------------
    always_comb begin
        flags = flags_in;
        unique case (special_sel)
            ZERO:   d = 32'h0000_0000;
            NAR: begin
                d     = NAR_PATTERN;
                flags = 5'b10000;
            end
            MAXPOS: d = max_encoded;
            MINPOS: d = min_encoded;
            NORMAL: begin
                flags[1] = flags_in[1] | guard_bit | round_bit | sticky_bit;
                d        = rounded_signed;
            end
            NORM_MAX: begin
                flags[1] = flags_in[1] | guard_bit | round_bit | sticky_bit;
                d        = max_encoded;
            end
            NORM_MIN: begin
                flags[1] = flags_in[1] | guard_bit | round_bit | sticky_bit;
                d        = min_encoded;
            end
            default: begin
                d     = 32'h0000_0000;
                flags = 5'b00000;
            end
        endcase
    end

endmodule
//-----------------------------------------------------------------------------
// End of posit_pack_finish_mo.sv
//-----------------------------------------------------------------------------
