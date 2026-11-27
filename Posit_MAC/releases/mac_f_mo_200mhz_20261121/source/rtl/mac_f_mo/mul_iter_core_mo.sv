//-----------------------------------------------------------------------------
// File          : mul_iter_core_mo.sv
// Author(s)     : Dan Huy
// Project       : Posit MAC IP
// Creation Date : 2026-11-20
// Description   : Area- and timing-optimized approximate12 FULL_TERM26/Q24
//                 iterative multiplier lane for posit_mac_f_mo.
//                 Replaces L1 barrel-shifter + scale accumulator + carry-based
//                 single_one with in-place leading-1 prefix-OR clearer,
//                 direct clz[3:0] encoder, down-counter rem_q, and 2-LUT-level
//                 24-bit L2 term shifter. Async reset kept strictly on control.
//-----------------------------------------------------------------------------
`include "posit_mac.vh"

module mul_iter_core_mo (
    input  logic               clk,
    input  logic               reset_n,
    input  logic               launch_valid,
    output wire                launch_ready,
    input  logic               release_result,
    input  logic [11:0]        x_frac,
    input  logic [12:0]        y_mant,
    input  logic [3:0]         cfg_n,
    input  logic               sign_i,
    input  logic signed [10:0] sf_i,
    input  logic               input_cut_i,
    output wire                run_ready,
    output wire                core_done,
    output wire  [25:0]        acc,
    output wire                approx_cut,
    output logic               sign_o,
    output logic signed [10:0] sf_o,
    output logic               input_cut_o,
    output wire                state_error
);
    localparam int FRAC_MAX = 12;
    localparam int I_W      = 4;
    localparam int ACC_W    = 26;

    // Local 2-stage reset synchronizer (keeps CLR net short per lane)
    (* ASYNC_REG = "TRUE" *) logic meta_sync1, meta_sync2;
    assign run_ready = meta_sync2;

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
    // L0 Context & Handshake Control
    //-------------------------------------------------------------------------
    (* max_fanout = 8 *) logic busy_q;
    logic [12:0] y_q;

    (* max_fanout = 16 *) wire launch = launch_valid && launch_ready;
    assign launch_ready = !busy_q;

    //-------------------------------------------------------------------------
    // L1: In-Place Leading-1 Clear, Direct CLZ[3:0], and Down-Counter rem_q
    //-------------------------------------------------------------------------
    logic                emitting_q;
    logic [FRAC_MAX-1:0] fx_q;
    logic [I_W-1:0]      rem_q;
    logic                first_q;

    // In-place clear of highest '1' bit via MSB prefix-OR (independent of CLZ)
    wire hi6_any = |fx_q[11:6];
    wire mid_any = |fx_q[5:1];
    wire [11:0] fx_next;
    assign fx_next[11] = 1'b0;
    assign fx_next[10] = fx_q[10] & fx_q[11];
    assign fx_next[9]  = fx_q[9]  & (|fx_q[11:10]);
    assign fx_next[8]  = fx_q[8]  & (|fx_q[11:9]);
    assign fx_next[7]  = fx_q[7]  & (|fx_q[11:8]);
    assign fx_next[6]  = fx_q[6]  & (|fx_q[11:7]);
    assign fx_next[5]  = fx_q[5]  & hi6_any;
    assign fx_next[4]  = fx_q[4]  & (hi6_any | fx_q[5]);
    assign fx_next[3]  = fx_q[3]  & (hi6_any | (|fx_q[5:4]));
    assign fx_next[2]  = fx_q[2]  & (hi6_any | (|fx_q[5:3]));
    assign fx_next[1]  = fx_q[1]  & (hi6_any | (|fx_q[5:2]));
    assign fx_next[0]  = fx_q[0]  & (hi6_any | mid_any);

    // Direct 12-bit CLZ (0..11) for L2 shift
    wire n2_vld = |fx_q[11:8];
    wire n1_vld = |fx_q[7:4];
    wire [1:0] n2_pos = fx_q[11] ? 2'd0 : (fx_q[10] ? 2'd1 : (fx_q[9] ? 2'd2 : 2'd3));
    wire [1:0] n1_pos = fx_q[7]  ? 2'd0 : (fx_q[6]  ? 2'd1 : (fx_q[5] ? 2'd2 : 2'd3));
    wire [1:0] n0_pos = fx_q[3]  ? 2'd0 : (fx_q[2]  ? 2'd1 : (fx_q[1] ? 2'd2 : 2'd3));
    wire [3:0] clz = n2_vld ? {2'd0, n2_pos} : (n1_vld ? {2'd1, n1_pos} : {2'd2, n0_pos});

    wire fx_zero_lo  = ~(|fx_q[5:0]);
    wire fx_zero_hi  = ~(|fx_q[11:6]);
    wire fx_le1_lo   = ((fx_q[5:0]  & (fx_q[5:0]  - 6'd1)) == 6'd0);
    wire fx_le1_hi   = ((fx_q[11:6] & (fx_q[11:6] - 6'd1)) == 6'd0);
    wire rem_is_zero = ~(|rem_q);
    wire rem_is_one  = (rem_q == 4'd1);
    wire rem_le1     = ~(|rem_q[3:1]);
    wire fx_is_zero  = fx_zero_lo && fx_zero_hi;
    wire is_init     = fx_is_zero || rem_is_zero;
    wire exhausted   = (fx_zero_hi && fx_le1_lo) || (fx_zero_lo && fx_le1_hi);
    wire is_last     = (fx_zero_hi && fx_le1_lo) || (fx_zero_lo && fx_le1_hi) || rem_le1;
    wire t1_cut_d    = (!fx_is_zero && rem_is_zero) || (!exhausted && rem_is_one);

    // L1 -> L2 pipeline token registers
    logic       t1_valid;
    logic       t1_first;
    logic       t1_last;
    logic       t1_init;
    logic [3:0] t1_clz;
    logic       t1_cut;

    //-------------------------------------------------------------------------
    // L2: 2-Level 24-Bit Term Shifter (y_q >> (t1_clz + 1) inside 26-bit Q24)
    //-------------------------------------------------------------------------
    wire [15:0] y_s1 = (t1_clz[1:0] == 2'd0) ? {y_q, 3'b000} :
                       (t1_clz[1:0] == 2'd1) ? {1'b0, y_q, 2'b00} :
                       (t1_clz[1:0] == 2'd2) ? {2'b00, y_q, 1'b0} :
                                               {3'b000, y_q};

    wire [23:0] term_d = t1_init               ? 24'd0 :
                         (t1_clz[3:2] == 2'd0) ? {y_s1, 8'b0} :
                         (t1_clz[3:2] == 2'd1) ? {4'b0, y_s1, 4'b0} :
                                                 {8'b0, y_s1};

    // L2 -> L3 pipeline token registers (upper 2 bits [25:24] are always 2'b00)
    logic        t2_valid;
    logic        t2_first;
    logic        t2_last;
    logic        t2_cut;
    logic [23:0] t2_term;

    //-------------------------------------------------------------------------
    // L3: 26-Bit Unsigned Accumulator
    //-------------------------------------------------------------------------
    wire [ACC_W-1:0] y_base = {1'b0, y_q, 12'b0};
    wire [ACC_W-1:0] acc_next;
    wire             carry_raw;

    logic [ACC_W-1:0] acc_q;
    logic             approx_cut_q;
    logic             done_q;

    sbm_accum_comb u_accum (
        .first       (t2_first),
        .y_base      (y_base),
        .term        ({2'b00, t2_term}),
        .acc         (acc_q),
        .acc_next    (acc_next),
        .carry_error (carry_raw)
    );

    assign state_error = t2_valid && carry_raw;
    assign core_done   = done_q;
    assign acc         = acc_q;
    assign approx_cut  = approx_cut_q;

    //-------------------------------------------------------------------------
    // Sequential Control (Async Reset ONLY on valid/busy/done FFs)
    //-------------------------------------------------------------------------
    always_ff @(posedge clk or negedge meta_sync2) begin
        if (!meta_sync2) begin
            busy_q     <= 1'b0;
            emitting_q <= 1'b0;
            t1_valid   <= 1'b0;
            t2_valid   <= 1'b0;
            done_q     <= 1'b0;
        end else begin
            if (release_result) busy_q <= `CK2Q 1'b0;
            if (launch)         busy_q <= `CK2Q 1'b1;

            t1_valid <= `CK2Q emitting_q;
            if (launch) begin
                emitting_q <= `CK2Q 1'b1;
            end else if (emitting_q && is_last) begin
                emitting_q <= `CK2Q 1'b0;
            end

            t2_valid <= `CK2Q t1_valid;
            done_q   <= `CK2Q (t2_valid && t2_last);
        end
    end

    //-------------------------------------------------------------------------
    // Sequential Datapath (No async CLR to keep reset fanout short)
    //-------------------------------------------------------------------------
    always_ff @(posedge clk) begin
        if (launch) begin
            y_q         <= `CK2Q y_mant;
            sign_o      <= `CK2Q sign_i;
            sf_o        <= `CK2Q sf_i;
            input_cut_o <= `CK2Q input_cut_i;
            fx_q        <= `CK2Q x_frac;
            rem_q       <= `CK2Q cfg_n;
            first_q     <= `CK2Q 1'b1;
        end else if (emitting_q) begin
            t1_first <= `CK2Q first_q;
            t1_last  <= `CK2Q is_last;
            t1_init  <= `CK2Q is_init;
            t1_clz   <= `CK2Q clz;
            t1_cut   <= `CK2Q t1_cut_d;
            fx_q     <= `CK2Q fx_next;
            rem_q    <= `CK2Q (rem_q - 4'd1);
            first_q  <= `CK2Q 1'b0;
        end

        if (t1_valid) begin
            t2_first <= `CK2Q t1_first;
            t2_last  <= `CK2Q t1_last;
            t2_cut   <= `CK2Q t1_cut;
            t2_term  <= `CK2Q term_d;
        end

        if (t2_valid) begin
            acc_q        <= `CK2Q acc_next;
            approx_cut_q <= `CK2Q t2_cut;
        end
    end

    // synthesis translate_off
    always @(posedge clk or negedge meta_sync2) begin
        if (!meta_sync2) begin
        end else if (launch) begin
            assert (cfg_n <= 4'd12)
                else $fatal(1, "mul_iter_core_mo: cfg_n=%0d exceeds 12", cfg_n);
            assert (y_mant[12] || (y_mant == 13'd0))
                else $fatal(1, "mul_iter_core_mo: non-zero y_mant missing hidden 1: %04x", y_mant);
            assert (y_mant[12] || ((sign_i == 1'b0) && (sf_i == 11'sd0) && (input_cut_i == 1'b0)))
                else $fatal(1, "mul_iter_core_mo: non-zero meta when y_mant[12]=0");
        end
    end
    // synthesis translate_on

endmodule
// End of mul_iter_core_mo.sv
