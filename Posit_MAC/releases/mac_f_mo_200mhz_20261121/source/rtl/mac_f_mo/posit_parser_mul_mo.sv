//-----------------------------------------------------------------------------
// File          : posit_parser_mul_mo.sv
// Author(s)     : Dan Huy
// Project       : Posit MAC IP
// Creation Date : 2026-11-20
// Description   : Timing-optimized 2-stage Posit(32,3) parser. Computes
//                 tail_cut in parallel directly from p1_payload_seed_q &
//                 p1_cnt_q (off the dyn_left_shifter critical path) and keeps
//                 async reset strictly on valid registers.
//-----------------------------------------------------------------------------
`include "posit_mac.vh"

module posit_parser_mul_mo (
    input  logic              clk,
    input  logic              reset_n,
    input  logic              in_valid,
    output wire               in_ready,
    input  logic [31:0]       p,
    output wire               out_valid,
    input  logic              out_ready,
    output wire               s,
    output wire               is_zero,
    output wire               is_nar,
    output wire signed [10:0] sf,
    output wire [11:0]        frac,
    output wire [13:0]        frac_lo,
    output wire               tail_cut
);
    localparam int NB         = 32;
    localparam int ES         = 3;
    localparam int FRAC_MAX   = 26;
    localparam int FRAC_OUT_W = 12;
    localparam int TAIL_W     = FRAC_MAX - FRAC_OUT_W; // 14
    localparam int SF_W       = 11;
    localparam int CNT_W      = 5;
    localparam int REG_W      = 6;

    // Reset synchronizer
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
    // P1: Magnitude & Regime Count
    //-------------------------------------------------------------------------
    wire [NB-1:0] magnitude;
    wire [NB-4:0] payload_seed;
    wire          first_regime_bit;
    wire [NB-3:0] terminator_bits;
    /* verilator lint_off UNUSEDSIGNAL */
    wire          terminator_valid_discarded;
    /* verilator lint_on UNUSEDSIGNAL */
    wire [NB-2:0] detector_in;

    logic [CNT_W-1:0] cnt_d;
    wire s_d            = p[NB-1];
    wire rest_is_zero_d = ~(|p[NB-2:0]);
    wire is_zero_d      = !s_d && rest_is_zero_d;
    wire is_nar_d       =  s_d && rest_is_zero_d;

    assign magnitude        = (p ^ {NB{s_d}}) + {{(NB-1){1'b0}}, s_d};
    assign first_regime_bit = magnitude[NB-2];
    assign payload_seed     = magnitude[NB-4:0];
    assign terminator_bits  = magnitude[NB-3:0] ^ magnitude[NB-2:1];
    assign detector_in      = {terminator_bits, 1'b1};

    posit_parser_f_regime_lod u_regime_detector (
        .in  (detector_in),
        .K   (cnt_d),
        .vld (terminator_valid_discarded)
    );

    // P1 registers
    (* max_fanout = 8 *) logic p1_valid_q;
    logic                   p1_s_q;
    logic                   p1_is_zero_q;
    logic                   p1_is_nar_q;
    (* max_fanout = 16 *) logic [CNT_W-1:0] p1_cnt_q;
    logic                   p1_first_regime_bit_q;
    (* extract_reset = "no" *) logic [NB-4:0] p1_payload_seed_q;

    // P2 registers
    (* max_fanout = 8 *) logic p2_valid_q;
    logic                    p2_s_q;
    logic                    p2_is_zero_q;
    logic                    p2_is_nar_q;
    (* extract_reset = "no" *) logic signed [SF_W-1:0]  p2_sf_q;
    (* extract_reset = "no" *) logic [FRAC_OUT_W-1:0]   p2_frac_q;
    (* extract_reset = "no" *) logic [TAIL_W-1:0]       p2_frac_lo_q;
    logic                    p2_tail_cut_q;

    wire p2_ready = !p2_valid_q || out_ready;
    wire p1_ready = !p1_valid_q || p2_ready;

    assign in_ready  = p1_ready;
    assign out_valid = reset_b_sync_clk && p2_valid_q;

    //-------------------------------------------------------------------------
    // P2: Payload Alignment + Parallel Tail-Cut Masking
    //-------------------------------------------------------------------------
    wire [NB-4:0]          payload;
    wire signed [REG_W-1:0] regime        = ~({1'b0, p1_cnt_q} ^ {REG_W{p1_first_regime_bit_q}});
    wire                   special_p1     = p1_is_zero_q | p1_is_nar_q;
    wire signed [7:0]      finite_regime  = {{2{regime[5]}}, regime};

    dyn_left_shifter u_align_payload (
        .in  (p1_payload_seed_q),
        .b   (p1_cnt_q),
        .out (payload)
    );

    wire [ES-1:0]           exponent  = payload[NB-4 -: ES];
    wire signed [SF_W-1:0]  sf_d      = $signed({special_p1 ? 8'd0 : finite_regime, exponent});
    wire [FRAC_OUT_W-1:0]   frac_d    = payload[FRAC_MAX-1 -: FRAC_OUT_W];
    wire [TAIL_W-1:0]       frac_lo_d = payload[TAIL_W-1:0];

    // Bit k of p1_payload_seed_q[13:0] enters payload[13:0] iff k + p1_cnt_q <= 13.
    wire [TAIL_W-1:0] tail_masked;
    for (genvar k = 0; k < TAIL_W; k = k + 1) begin : g_tail_cut
        assign tail_masked[k] = p1_payload_seed_q[k] & (p1_cnt_q <= (5'd13 - 5'(k)));
    end
    wire tail_cut_d = |tail_masked;

    //-------------------------------------------------------------------------
    // Sequential Control (Async Reset ONLY on valid FFs) & Datapath
    //-------------------------------------------------------------------------
    always_ff @(posedge clk or negedge reset_b_sync_clk) begin
        if (!reset_b_sync_clk) begin
            p1_valid_q <= 1'b0;
            p2_valid_q <= 1'b0;
        end else begin
            if (p1_ready) p1_valid_q <= `CK2Q in_valid;
            if (p2_ready) p2_valid_q <= `CK2Q p1_valid_q;
        end
    end

    always_ff @(posedge clk) begin
        if (p1_ready) begin
            p1_s_q                <= `CK2Q s_d;
            p1_is_zero_q          <= `CK2Q is_zero_d;
            p1_is_nar_q           <= `CK2Q is_nar_d;
            p1_cnt_q              <= `CK2Q cnt_d;
            p1_first_regime_bit_q <= `CK2Q first_regime_bit;
            p1_payload_seed_q     <= `CK2Q payload_seed;
        end
        if (p2_ready) begin
            p2_s_q        <= `CK2Q p1_s_q;
            p2_is_zero_q  <= `CK2Q p1_is_zero_q;
            p2_is_nar_q   <= `CK2Q p1_is_nar_q;
            p2_sf_q       <= `CK2Q sf_d;
            p2_frac_q     <= `CK2Q frac_d;
            p2_frac_lo_q  <= `CK2Q frac_lo_d;
            p2_tail_cut_q <= `CK2Q tail_cut_d;
        end
    end

    assign s        = p2_s_q;
    assign is_zero  = p2_is_zero_q;
    assign is_nar   = p2_is_nar_q;
    assign sf       = p2_sf_q;
    assign frac     = p2_frac_q;
    assign frac_lo  = p2_frac_lo_q;
    assign tail_cut = p2_tail_cut_q;

endmodule
// End of posit_parser_mul_mo.sv
