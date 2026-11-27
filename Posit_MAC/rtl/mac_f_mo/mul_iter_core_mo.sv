//-----------------------------------------------------------------------------
// File          : mul_iter_core_mo.sv
// Author(s)     : Dan Huy
// Project       : Posit MAC IP
// Creation Date : 2026-11-20
// Description   : Area- and timing-optimized approximate12 FULL_TERM26/Q24
//                 iterative multiplier lane for posit_mac_f_mo.
//                 Directly encloses L0 context, L1 prefix-OR/CLZ FSM (u_sac),
//                 L2 2-level 24-bit term shift (u_shift), and L3 26-bit
//                 accumulator (u_accum) with all pipeline and control FFs.
//                 Async reset kept strictly on control.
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
    // L1: Control & Prefix-OR/CLZ FSM (u_sac)
    //-------------------------------------------------------------------------
    logic                emitting_q;
    logic [FRAC_MAX-1:0] fx_q;
    logic [I_W-1:0]      rem_q;
    logic                first_q;

    wire [FRAC_MAX-1:0] fx_next;
    wire [3:0]          clz;
    wire                is_init;
    wire                is_last;
    wire                t1_cut_d;

    sac_step_mo u_sac (
        .fx      (fx_q),
        .rem     (rem_q),
        .fx_next (fx_next),
        .clz     (clz),
        .is_init (is_init),
        .is_last (is_last),
        .cut_d   (t1_cut_d)
    );

    // L1 -> L2 pipeline token registers
    logic       t1_valid;
    logic       t1_first;
    logic       t1_last;
    logic       t1_init;
    logic [3:0] t1_clz;
    logic       t1_cut;

    //-------------------------------------------------------------------------
    // L2: 2-Level 24-Bit Term Shifter (u_shift)
    //-------------------------------------------------------------------------
    wire [ACC_W-1:0] y_base;
    wire [23:0]      term_d;

    sbm_shift_mo u_shift (
        .y_mant    (y_q),
        .clz       (t1_clz),
        .init_only (t1_init),
        .y_base    (y_base),
        .term      (term_d)
    );

    // L2 -> L3 pipeline token registers (upper 2 bits [25:24] are always 2'b00)
    logic        t2_valid;
    logic        t2_first;
    logic        t2_last;
    logic        t2_cut;
    logic [23:0] t2_term;

    //-------------------------------------------------------------------------
    // L3: 26-Bit Unsigned Accumulator (u_accum)
    //-------------------------------------------------------------------------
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
