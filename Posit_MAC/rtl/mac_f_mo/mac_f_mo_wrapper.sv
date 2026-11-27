//-----------------------------------------------------------------------------
// File          : mac_f_mo_wrapper.sv
// Author(s)     : Dan Huy
// Project       : Posit MAC IP
// Creation Date : 2026-11-20
// Description   : Multi-outstanding FULL_TERM26/Q24 fused Posit(32,3) MAC
//                 wrapper (Option 1B, 200 MHz target):
//                   - Shared 3x posit_parser_mul_mo + lockstep cfg_n
//                   - Direct ops_sel_mo + 1-stage ops_reg (decoupled CE)
//                   - 1-hot registered wr_oh_q/rd_oh_q dispatch & pop
//                   - LANES x mul_iter_core_mo with local launch check
//                   - CARRY4-friendly merge normalization + merge_reg
//                   - 6-stage posit_add_mo + 2-stage posit_pack_mo (post-P1 skid)
//-----------------------------------------------------------------------------
`include "posit_mac.vh"

module mac_f_mo_wrapper #(
    parameter int LANES = 4
) (
    input  logic        clk,
    input  logic        rst_n,
    input  logic        in_valid,
    output wire         in_ready,
    input  logic [31:0] a,
    input  logic [31:0] b,
    input  logic [31:0] c,
    input  logic [3:0]  cfg_n,
    output wire         out_valid,
    input  logic        out_ready,
    output wire  [31:0] d,
    output wire  [4:0]  flags
);
    // Elaboration guard: only 1, 2, or 4 multiplier lanes are supported.
    generate
        if ((LANES != 1) && (LANES != 2) && (LANES != 4)) begin : g_bad_lanes
            // synthesis translate_off
            initial begin
                $fatal(1, "mac_f_mo_wrapper: LANES must be 1, 2, or 4 (got %0d)", LANES);
            end
            // synthesis translate_on
        end
    endgenerate

    // Fixed posit32/ES3 geometry matching mac_f_wrapper.
    localparam int N_W   = 4;
    localparam int F     = 26; // NB - 3 - ES
    localparam int SF_W  = 11;
    localparam int ACC_W = 26;
    localparam int PTR_W = (LANES > 1) ? $clog2(LANES) : 1;

    //-------------------------------------------------------------------------
    // Synchronous top reset bridge & 2-stage reset release synchronizer
    //-------------------------------------------------------------------------
    logic reset_bridge_q;
    (* ASYNC_REG = "TRUE" *) logic meta_sync1;
    (* ASYNC_REG = "TRUE" *) logic meta_sync2;
    wire reset_n = reset_bridge_q;

    always_ff @(posedge clk) begin
        reset_bridge_q <= `CK2Q rst_n;
    end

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
    // Shared 3 x 2-stage Posit parsers (A, B, C) & lockstep cfg_n pipeline
    //-------------------------------------------------------------------------
    wire ready_a, ready_b, ready_c;
    wire valid_a, valid_b, valid_c;
    wire pair_accept;

    wire s_a, z_a, nar_a;
    wire signed [SF_W-1:0] sf_a;
    wire [11:0] frac_a;
    wire cut_a;

    wire s_b, z_b, nar_b;
    wire signed [SF_W-1:0] sf_b;
    wire [11:0] frac_b;
    wire cut_b;

    wire s_c, z_c, nar_c;
    wire signed [SF_W-1:0] sf_c;
    wire [F-1:0] frac_c;

    /* verilator lint_off UNUSEDSIGNAL */
    wire [13:0] frac_a_lo_discarded;
    wire [13:0] frac_b_lo_discarded;
    wire cut_c_discarded;
    /* verilator lint_on UNUSEDSIGNAL */

    wire ops_ready;

    logic           cfg_p1_valid_q, cfg_p2_valid_q;
    logic [N_W-1:0] cfg_n_p1_q, cfg_n_p2_q;
    wire cfg_p2_ready = !cfg_p2_valid_q || ops_ready;
    wire cfg_p1_ready = !cfg_p1_valid_q || cfg_p2_ready;

    wire cfg_valid = (cfg_n <= 4'd12);

    assign in_ready    = rst_n && meta_sync2 && ready_a && cfg_valid;
    assign pair_accept = in_valid && in_ready;

    posit_parser_mul_mo u_a (
        .clk       (clk),
        .reset_n   (reset_n),
        .in_valid  (pair_accept),
        .in_ready  (ready_a),
        .p         (a),
        .out_valid (valid_a),
        .out_ready (ops_ready),
        .s         (s_a),
        .is_zero   (z_a),
        .is_nar    (nar_a),
        .sf        (sf_a),
        .frac      (frac_a),
        .frac_lo   (frac_a_lo_discarded),
        .tail_cut  (cut_a)
    );

    posit_parser_mul_mo u_b (
        .clk       (clk),
        .reset_n   (reset_n),
        .in_valid  (pair_accept),
        .in_ready  (ready_b),
        .p         (b),
        .out_valid (valid_b),
        .out_ready (ops_ready),
        .s         (s_b),
        .is_zero   (z_b),
        .is_nar    (nar_b),
        .sf        (sf_b),
        .frac      (frac_b),
        .frac_lo   (frac_b_lo_discarded),
        .tail_cut  (cut_b)
    );

    posit_parser_mul_mo u_c (
        .clk       (clk),
        .reset_n   (reset_n),
        .in_valid  (pair_accept),
        .in_ready  (ready_c),
        .p         (c),
        .out_valid (valid_c),
        .out_ready (ops_ready),
        .s         (s_c),
        .is_zero   (z_c),
        .is_nar    (nar_c),
        .sf        (sf_c),
        .frac      (frac_c[25:14]),
        .frac_lo   (frac_c[13:0]),
        .tail_cut  (cut_c_discarded)
    );

    always_ff @(posedge clk or negedge meta_sync2) begin
        if (!meta_sync2) begin
            cfg_p1_valid_q <= 1'b0;
            cfg_p2_valid_q <= 1'b0;
            cfg_n_p1_q     <= 4'd12;
            cfg_n_p2_q     <= 4'd12;
        end else begin
            if (cfg_p1_ready) begin
                cfg_p1_valid_q <= `CK2Q pair_accept;
                if (pair_accept) cfg_n_p1_q <= `CK2Q cfg_n;
            end
            if (cfg_p2_ready) begin
                cfg_p2_valid_q <= `CK2Q cfg_p1_valid_q;
                if (cfg_p1_valid_q) cfg_n_p2_q <= `CK2Q cfg_n_p1_q;
            end
        end
    end

    //-------------------------------------------------------------------------
    // Shared operand-swap (fixed OPS=1, ops_sel_mo) + 1-stage elastic ops_reg
    //-------------------------------------------------------------------------
    wire        bypass = nar_a || nar_b || nar_c || z_a || z_b;
    wire [11:0] x_disp;
    wire [12:0] y_disp;
    wire        ops_sign;
    wire signed [SF_W-1:0] ops_sf;
    wire        ops_cut = bypass ? 1'b0 : (cut_a | cut_b);

    ops_sel_mo u_ops (
        .frac_a (frac_a),
        .frac_b (frac_b),
        .s_a    (s_a),
        .s_b    (s_b),
        .sf_a   (sf_a),
        .sf_b   (sf_b),
        .bypass (bypass),
        .x_disp (x_disp),
        .y_disp (y_disp),
        .sign_o (ops_sign),
        .sf_o   (ops_sf)
    );

    (* max_fanout = 12 *) logic                   ops_valid_q;
    (* max_fanout = 16 *) logic [N_W-1:0]         ops_cfg_n_q;
    (* extract_reset = "no" *) logic [11:0]       ops_x_q;
    (* extract_reset = "no" *) logic [12:0]       ops_y_q;
    (* extract_reset = "no" *) logic              ops_sign_q;
    (* extract_reset = "no" *) logic signed [SF_W-1:0] ops_sf_q;
    (* extract_reset = "no" *) logic              ops_cut_q;
    logic                                         ops_zero_q;
    logic                                         ops_nar_q;
    logic                                         ops_c_sign_q;
    logic                                         ops_c_zero_q;
    logic signed [SF_W-1:0]                       ops_c_sf_q;
    logic [F-1:0]                                 ops_c_frac_q;

    wire wr_lane_free;
    assign ops_ready = !ops_valid_q || wr_lane_free;

    always_ff @(posedge clk or negedge meta_sync2) begin
        if (!meta_sync2) begin
            ops_valid_q <= 1'b0;
            ops_cfg_n_q <= 4'd12;
        end else if (ops_ready) begin
            ops_valid_q <= `CK2Q valid_a;
            ops_cfg_n_q <= `CK2Q cfg_n_p2_q;
        end
    end

    always_ff @(posedge clk) begin
        if (ops_ready) begin
            ops_x_q      <= `CK2Q x_disp;
            ops_y_q      <= `CK2Q y_disp;
            ops_sign_q   <= `CK2Q ops_sign;
            ops_sf_q     <= `CK2Q ops_sf;
            ops_cut_q    <= `CK2Q ops_cut;
            ops_zero_q   <= `CK2Q (z_a || z_b);
            ops_nar_q    <= `CK2Q (nar_a || nar_b || nar_c);
            ops_c_sign_q <= `CK2Q s_c;
            ops_c_zero_q <= `CK2Q z_c;
            ops_c_sf_q   <= `CK2Q sf_c;
            ops_c_frac_q <= `CK2Q frac_c;
        end
    end

    //-------------------------------------------------------------------------
    // Per-lane multiplier cores (mul_iter_core_mo) & C context + 1-FF hold
    //-------------------------------------------------------------------------
    wire [LANES-1:0] core_ready;
    wire [LANES-1:0] core_run;
    wire [LANES-1:0] core_done;
    wire [LANES-1:0] core_error /* verilator public_flat_rd */;
    wire [LANES-1:0] approx_cut;
    wire [LANES-1:0] core_sign;
    wire [LANES-1:0] core_cut;
    wire [LANES-1:0] lane_free;
    wire [LANES-1:0] lane_launch_req;
    (* max_fanout = 16 *) wire [LANES-1:0] lane_launch;
    wire [LANES-1:0] lane_pop;
    wire [LANES-1:0] lane_done_vld;

    wire [ACC_W-1:0]       acc     [0:LANES-1];
    wire signed [SF_W-1:0] core_sf [0:LANES-1];

    logic [LANES-1:0]      hold_valid_q;
    logic [LANES-1:0]      zero_q;
    logic [LANES-1:0]      nar_q;
    logic [LANES-1:0]      c_sign_q;
    logic [LANES-1:0]      c_zero_q;
    logic signed [SF_W-1:0] c_sf_q  [0:LANES-1];
    logic [F-1:0]          c_frac_q [0:LANES-1];

    wire add_ready;
    (* max_fanout = 16 *) logic merge_valid_q;
    wire merge_ready = !merge_valid_q || add_ready;
    wire merge_in_valid;
    wire merge_fire = merge_in_valid && merge_ready;

    for (genvar l = 0; l < LANES; l++) begin : g_lane
        assign lane_free[l]     = core_ready[l];
        assign lane_done_vld[l] = core_done[l] || hold_valid_q[l];

        mul_iter_core_mo u_core (
            .clk            (clk),
            .reset_n        (reset_n),
            .launch_valid   (lane_launch_req[l]),
            .launch_ready   (core_ready[l]),
            .release_result (lane_pop[l]),
            .x_frac         (ops_x_q),
            .y_mant         (ops_y_q),
            .cfg_n          (ops_cfg_n_q),
            .sign_i         (ops_sign_q),
            .sf_i           (ops_sf_q),
            .input_cut_i    (ops_cut_q),
            .run_ready      (core_run[l]),
            .core_done      (core_done[l]),
            .acc            (acc[l]),
            .approx_cut     (approx_cut[l]),
            .sign_o         (core_sign[l]),
            .sf_o           (core_sf[l]),
            .input_cut_o    (core_cut[l]),
            .state_error    (core_error[l])
        );

        always_ff @(posedge clk or negedge meta_sync2) begin
            if (!meta_sync2) begin
                hold_valid_q[l] <= 1'b0;
            end else begin
                if (lane_pop[l]) begin
                    hold_valid_q[l] <= `CK2Q 1'b0;
                end else if (core_done[l]) begin
                    hold_valid_q[l] <= `CK2Q 1'b1;
                end
            end
        end

        always_ff @(posedge clk) begin
            if (lane_launch[l]) begin
                zero_q[l]   <= `CK2Q ops_zero_q;
                nar_q[l]    <= `CK2Q ops_nar_q;
                c_sign_q[l] <= `CK2Q ops_c_sign_q;
                c_zero_q[l] <= `CK2Q ops_c_zero_q;
                c_sf_q[l]   <= `CK2Q ops_c_sf_q;
                c_frac_q[l] <= `CK2Q ops_c_frac_q;
            end
        end
    end : g_lane

    //-------------------------------------------------------------------------
    // Round-robin dispatch & in-order merge selection + shared norm/merge_reg
    //-------------------------------------------------------------------------
    wire [ACC_W-1:0]       sel_acc;
    wire signed [SF_W-1:0] sel_sf;
    wire                   sel_sign;
    wire                   sel_cut;
    wire                   sel_approx_cut;
    wire                   sel_zero;
    wire                   sel_nar;
    wire                   sel_c_sign;
    wire                   sel_c_zero;
    wire signed [SF_W-1:0] sel_c_sf;
    wire [F-1:0]           sel_c_frac;

    generate
        if (LANES == 1) begin : g_single
            assign wr_lane_free       = lane_free[0];
            assign lane_launch_req[0] = ops_valid_q;
            assign lane_launch[0]     = ops_valid_q && core_ready[0];
            assign merge_in_valid     = lane_done_vld[0];
            assign lane_pop[0]        = merge_fire;

            assign sel_acc        = acc[0];
            assign sel_sf         = core_sf[0];
            assign sel_sign       = core_sign[0];
            assign sel_cut        = core_cut[0];
            assign sel_approx_cut = approx_cut[0];
            assign sel_zero       = zero_q[0];
            assign sel_nar        = nar_q[0];
            assign sel_c_sign     = c_sign_q[0];
            assign sel_c_zero     = c_zero_q[0];
            assign sel_c_sf       = c_sf_q[0];
            assign sel_c_frac     = c_frac_q[0];
        end else begin : g_multi
            (* max_fanout = 12 *) logic [PTR_W-1:0] wr_ptr_q;
            (* max_fanout = 12 *) logic [PTR_W-1:0] rd_ptr_q;
            (* max_fanout = 8 *)  logic [LANES-1:0] wr_oh_q;
            (* max_fanout = 8 *)  logic [LANES-1:0] rd_oh_q;
            wire ops_fire = ops_valid_q && wr_lane_free;

            always_ff @(posedge clk or negedge meta_sync2) begin
                if (!meta_sync2) begin
                    wr_ptr_q <= '0;
                    rd_ptr_q <= '0;
                    wr_oh_q  <= {{(LANES-1){1'b0}}, 1'b1};
                    rd_oh_q  <= {{(LANES-1){1'b0}}, 1'b1};
                end else begin
                    if (ops_fire) begin
                        wr_ptr_q <= `CK2Q (wr_ptr_q + PTR_W'(1));
                        wr_oh_q  <= `CK2Q {wr_oh_q[LANES-2:0], wr_oh_q[LANES-1]};
                    end
                    if (merge_fire) begin
                        rd_ptr_q <= `CK2Q (rd_ptr_q + PTR_W'(1));
                        rd_oh_q  <= `CK2Q {rd_oh_q[LANES-2:0], rd_oh_q[LANES-1]};
                    end
                end
            end

            (* keep = "true" *) wire wr_lane_free_k = lane_free[wr_ptr_q];
            assign wr_lane_free   = wr_lane_free_k;
            assign merge_in_valid = lane_done_vld[rd_ptr_q];

            for (genvar k = 0; k < LANES; k++) begin : g_ptr_dec
                assign lane_launch_req[k] = ops_valid_q && wr_oh_q[k];
                assign lane_launch[k]     = ops_valid_q && wr_oh_q[k] && core_ready[k];
                assign lane_pop[k]        = merge_fire  && rd_oh_q[k];
            end : g_ptr_dec

            assign sel_acc        = acc[rd_ptr_q];
            assign sel_sf         = core_sf[rd_ptr_q];
            assign sel_sign       = core_sign[rd_ptr_q];
            assign sel_cut        = core_cut[rd_ptr_q];
            assign sel_approx_cut = approx_cut[rd_ptr_q];
            assign sel_zero       = zero_q[rd_ptr_q];
            assign sel_nar        = nar_q[rd_ptr_q];
            assign sel_c_sign     = c_sign_q[rd_ptr_q];
            assign sel_c_zero     = c_zero_q[rd_ptr_q];
            assign sel_c_sf       = c_sf_q[rd_ptr_q];
            assign sel_c_frac     = c_frac_q[rd_ptr_q];
        end
    endgenerate

    // CARRY4-friendly shared pre-pack normalizer + elastic merge_reg before u_add
    (* keep = "true" *)  wire signed [SF_W-1:0] sel_sf_k    = sel_sf;
    (* max_fanout = 8 *) wire                   sel_acc_msb = sel_acc[25];
    wire signed [SF_W-1:0] norm_sf   = sel_sf_k + $signed({{(SF_W-1){1'b0}}, sel_acc_msb});
    wire [F-1:0]           norm_frac = sel_acc_msb ? {sel_acc[24:0], 1'b0}
                                                   : {sel_acc[23:0], 2'b0};

    wire [1:0] norm_flags_lo = (sel_zero || sel_nar)
                             ? 2'b00
                             : {(sel_cut || sel_approx_cut), sel_approx_cut};

    logic                   merge_a_sign_q;
    logic                   merge_a_zero_q;
    logic                   merge_a_nar_q;
    logic signed [SF_W-1:0] merge_a_sf_q;
    logic [F-1:0]           merge_a_frac_q;
    logic                   merge_b_sign_q;
    logic                   merge_b_zero_q;
    logic signed [SF_W-1:0] merge_b_sf_q;
    logic [F-1:0]           merge_b_frac_q;
    logic [1:0]             merge_flags_lo_q;

    always_ff @(posedge clk or negedge meta_sync2) begin
        if (!meta_sync2) begin
            merge_valid_q <= 1'b0;
        end else if (merge_ready) begin
            merge_valid_q <= `CK2Q merge_in_valid;
        end
    end

    always_ff @(posedge clk) begin
        if (merge_ready) begin
            merge_a_sign_q   <= `CK2Q sel_sign;
            merge_a_zero_q   <= `CK2Q sel_zero;
            merge_a_nar_q    <= `CK2Q sel_nar;
            merge_a_sf_q     <= `CK2Q norm_sf;
            merge_a_frac_q   <= `CK2Q norm_frac;
            merge_flags_lo_q <= `CK2Q norm_flags_lo;
            merge_b_sign_q   <= `CK2Q sel_c_sign;
            merge_b_zero_q   <= `CK2Q sel_c_zero;
            merge_b_sf_q     <= `CK2Q sel_c_sf;
            merge_b_frac_q   <= `CK2Q sel_c_frac;
        end
    end

    //-------------------------------------------------------------------------
    // Shared 6-stage Posit adder & 2-stage RNE packer (Option 1B, 200 MHz opt)
    //-------------------------------------------------------------------------
    wire        add_valid;
    wire        sum_sign;
    wire        sum_zero;
    wire        sum_nar;
    wire        sum_first_reg;
    wire [4:0]  sum_offset;
    wire [2:0]  sum_sf_lo;
    wire        sum_sf_ge_max;
    wire        sum_sf_gt_max;
    wire        sum_sf_lt_min;
    wire [28:0] sum_frac_hi;
    wire        sum_sticky;
    wire [4:0]  sum_flags;
    wire        pack_ready;
    wire        pack_out_valid;
    wire        retire;

    posit_add_mo u_add (
        .clk       (clk),
        .reset_n   (reset_n),
        .in_valid  (merge_valid_q),
        .in_ready  (add_ready),
        .out_valid (add_valid),
        .out_ready (pack_ready),
        .a_sign    (merge_a_sign_q),
        .a_is_zero (merge_a_zero_q),
        .a_is_nar  (merge_a_nar_q),
        .a_sf      (merge_a_sf_q),
        .a_frac    (merge_a_frac_q),
        .b_sign    (merge_b_sign_q),
        .b_is_zero (merge_b_zero_q),
        .b_is_nar  (1'b0),
        .b_sf      (merge_b_sf_q),
        .b_frac    (merge_b_frac_q),
        .flags_in  ({3'b000, merge_flags_lo_q}),
        .sign      (sum_sign),
        .is_zero   (sum_zero),
        .is_nar    (sum_nar),
        .first_reg (sum_first_reg),
        .offset    (sum_offset),
        .sf_lo     (sum_sf_lo),
        .sf_ge_max (sum_sf_ge_max),
        .sf_gt_max (sum_sf_gt_max),
        .sf_lt_min (sum_sf_lt_min),
        .frac_hi   (sum_frac_hi),
        .sticky    (sum_sticky),
        .flags_out (sum_flags)
    );

    posit_pack_mo u_pack (
        .clk       (clk),
        .reset_n   (reset_n),
        .in_valid  (add_valid),
        .in_ready  (pack_ready),
        .sign      (sum_sign),
        .is_zero   (sum_zero),
        .is_nar    (sum_nar),
        .first_reg (sum_first_reg),
        .offset    (sum_offset),
        .sf_lo     (sum_sf_lo),
        .sf_ge_max (sum_sf_ge_max),
        .sf_gt_max (sum_sf_gt_max),
        .sf_lt_min (sum_sf_lt_min),
        .frac_hi   (sum_frac_hi),
        .sticky    (sum_sticky),
        .flags_in  (sum_flags),
        .out_valid (pack_out_valid),
        .out_ready (out_ready),
        .d         (d),
        .flags     (flags)
    );

    assign out_valid = rst_n && meta_sync2 && pack_out_valid;
    assign retire    = out_valid && out_ready;

    //-------------------------------------------------------------------------
    // Simulation hypothesis & invariant assertions (not synthesized)
    //-------------------------------------------------------------------------
    // synthesis translate_off
    int in_flight_q;

    always_ff @(posedge clk or negedge meta_sync2) begin
        if (!meta_sync2) begin
            in_flight_q <= 0;
        end else begin
            in_flight_q <= `CK2Q (in_flight_q
                                  + (pair_accept ? 1 : 0)
                                  - (retire ? 1 : 0));
        end
    end

    always @(posedge clk or negedge meta_sync2) begin
        if (!meta_sync2) begin
        end else if (meta_sync2) begin
            // H2: lockstep cfg_n pipeline matches posit_parser_mul_mo handshake/valid
            assert (cfg_p1_ready == ready_a)
                else $fatal(1, "F-MO H2: cfg_p1_ready (%0b) != ready_a (%0b)", cfg_p1_ready, ready_a);
            assert (cfg_p2_valid_q == valid_a)
                else $fatal(1, "F-MO H2: cfg_p2_valid_q (%0b) != valid_a (%0b)", cfg_p2_valid_q, valid_a);
            assert (cfg_n_p2_q <= 4'd12)
                else $fatal(1, "F-MO H2: cfg_n_p2_q=%0d out of range", cfg_n_p2_q);
            assert (ops_cfg_n_q <= 4'd12)
                else $fatal(1, "F-MO H2: ops_cfg_n_q=%0d out of range", ops_cfg_n_q);

            // H3: all three parsers and all lane reset synchronizers stay in lockstep
            assert ((ready_b == ready_a) && (ready_c == ready_a))
                else $fatal(1, "F-MO H3: parser in_ready skew (%0b/%0b/%0b)", ready_a, ready_b, ready_c);
            assert ((valid_b == valid_a) && (valid_c == valid_a))
                else $fatal(1, "F-MO H3: parser out_valid skew (%0b/%0b/%0b)", valid_a, valid_b, valid_c);
            /* verilator lint_off SYNCASYNCNET */
            assert (core_run == {LANES{1'b1}})
                else $fatal(1, "F-MO H3: core_run=%0b != all 1s when meta_sync2=1", core_run);
            /* verilator lint_on SYNCASYNCNET */

            // Structural & multiplier invariants (H1/H6 + 6-stage add + post-P1 skid capacity)
            assert ((in_flight_q >= 0) && (in_flight_q <= (LANES + 13)))
                else $fatal(1, "F-MO: in_flight_q=%0d exceeds bound LANES+13=%0d", in_flight_q, LANES + 13);
            assert (!(|core_error))
                else $fatal(1, "F-MO: shared multiplier invariant core_error=%0b", core_error);

            for (int i = 0; i < LANES; i++) begin
                assert (!(core_done[i] && hold_valid_q[i]))
                    else $fatal(1, "F-MO H6: holding register overwrite on lane %0d", i);
                assert (!(lane_launch[i] && hold_valid_q[i]))
                    else $fatal(1, "F-MO H1: lane %0d launched while hold_valid_q=1", i);
                assert (!(hold_valid_q[i] && core_ready[i]))
                    else $fatal(1, "F-MO H1: lane %0d core_ready=1 while hold_valid_q=1", i);
            end
        end
    end
    // synthesis translate_on

endmodule
// End of mac_f_mo_wrapper.sv
