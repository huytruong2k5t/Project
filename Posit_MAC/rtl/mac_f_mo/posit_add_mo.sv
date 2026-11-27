//-----------------------------------------------------------------------------
// File          : posit_add_mo.sv
// Author(s)     : Dan Huy
// Project       : Posit MAC IP
// Creation Date : 2026-11-20
// Description   : Timing-optimized 6-stage elastic Posit(32,3) adder
//                 (Option 1B, 200 MHz target):
//                   - Stage S1a: scale/frac compare & shift delta (posit_add_prepare_mo)
//                   - Stage S1b: 1-LUT3 operand swap (X >= Y)
//                   - Stage S2:  3-level Radix-4/4/2 shifter + 3-level Block-OR
//                                tail (posit_add_align_mo)
//                   - Stages S3-S5: arith, LOD, norm + packer pre-decode
//                   - Internal in_ready decoupled from meta_sync2; datapath FFs
//                     annotated with extract_reset="no" to prevent FDRE/R paths.
//-----------------------------------------------------------------------------
`include "posit_mac.vh"

module posit_add_mo (
    input  logic               clk,
    input  logic               reset_n,
    input  logic               in_valid,
    output wire                in_ready,
    output wire                out_valid,
    input  logic               out_ready,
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
    output logic               sign,
    output logic               is_zero,
    output logic               is_nar,
    output logic               first_reg,
    output logic [4:0]         offset,
    output logic [2:0]         sf_lo,
    output logic               sf_ge_max,
    output logic               sf_gt_max,
    output logic               sf_lt_min,
    output logic [28:0]        frac_hi,
    output logic               sticky,
    output logic [4:0]         flags_out
);
    // 2-Stage Reset Synchronizer
    (* ASYNC_REG = "TRUE" *) logic meta_sync1, meta_sync2;

    always_ff @(posedge clk or negedge reset_n) begin
        if (!reset_n) begin
            meta_sync1 <= 1'b0;
            meta_sync2 <= 1'b0;
        end else begin
            meta_sync1 <= `CK2Q 1'b1;
            meta_sync2 <= `CK2Q meta_sync1;
        end
    end

    // Elastic 6-Stage Handshake Control (in_ready decoupled from meta_sync2)
    (* max_fanout = 16 *) logic [5:0] valid_q;
    wire ready5 = !valid_q[5] || out_ready;
    wire ready4 = !valid_q[4] || ready5;
    wire ready3 = !valid_q[3] || ready4;
    wire ready2 = !valid_q[2] || ready3;
    wire ready1 = !valid_q[1] || ready2;
    wire ready0 = !valid_q[0] || ready1;

    assign in_ready  = ready0;
    assign out_valid = meta_sync2 && valid_q[5];

    //-------------------------------------------------------------------------
    // Stage S1a: Compare & Alignment Delta
    //-------------------------------------------------------------------------
    wire               s1a_choose_a_d;
    wire [4:0]         s1a_shift_d;
    wire               s1a_clamped_d, s1a_both_nz_d, s1a_sub_d;
    wire signed [10:0] s1a_sf_d;
    wire               s1a_both_zero_d, s1a_nar_d;
    wire [3:0]         s1a_flags_d;

    (* extract_reset = "no" *) logic [25:0] s1a_a_frac_q, s1a_b_frac_q;
    logic                                    s1a_a_sign_q, s1a_b_sign_q;
    (* max_fanout = 16 *)      logic        s1a_choose_a_q;
    (* max_fanout = 12 *)      logic [4:0]  s1a_shift_q;
    logic                                    s1a_clamped_q, s1a_both_nz_q, s1a_sub_q;
    logic signed [10:0]                      s1a_sf_q;
    logic                                    s1a_both_zero_q, s1a_nar_q;
    logic [3:0]                              s1a_flags_q;

    posit_add_prepare_mo u_s1a_prepare (
        .a_sign       (a_sign),
        .a_is_zero    (a_is_zero),
        .a_is_nar     (a_is_nar),
        .a_sf         (a_sf),
        .a_frac       (a_frac),
        .b_sign       (b_sign),
        .b_is_zero    (b_is_zero),
        .b_is_nar     (b_is_nar),
        .b_sf         (b_sf),
        .b_frac       (b_frac),
        .flags_in     (flags_in),
        .choose_a     (s1a_choose_a_d),
        .shift_amount (s1a_shift_d),
        .clamped      (s1a_clamped_d),
        .both_nonzero (s1a_both_nz_d),
        .subtract     (s1a_sub_d),
        .sf_base      (s1a_sf_d),
        .both_zero    (s1a_both_zero_d),
        .is_nar       (s1a_nar_d),
        .flags_lo     (s1a_flags_d)
    );

    //-------------------------------------------------------------------------
    // Stage S1b: Pure 1-LUT3 Operand Swap (X >= Y) + Coarse Align Pre-Shift
    //-------------------------------------------------------------------------
    wire [25:0] s1b_x_frac_d = s1a_choose_a_q ? s1a_a_frac_q : s1a_b_frac_q;
    wire [25:0] s1b_y_frac_w = s1a_choose_a_q ? s1a_b_frac_q : s1a_a_frac_q;
    wire        s1b_sign_d   = s1a_choose_a_q ? s1a_a_sign_q : s1a_b_sign_q;

    wire [29:0] s1b_y_seed = {1'b1, s1b_y_frac_w, 3'b000};
    wire [1:0]  s1a_hi     = s1a_shift_q[4:3];

    wire [29:0] s1b_y_coarse_d = (s1a_hi == 2'd0) ? s1b_y_seed :
                                 (s1a_hi == 2'd1) ? {8'd0,  s1b_y_seed[29:8]}  :
                                 (s1a_hi == 2'd2) ? {16'd0, s1b_y_seed[29:16]} :
                                                    {24'd0, s1b_y_seed[29:24]};

    wire [30:0] s1b_y_pad   = {3'b000, s1b_y_frac_w[24:0], 3'b000};
    wire        s1b_g0_any  = |s1b_y_pad[7:3];
    wire        s1b_g1a     = |s1b_y_pad[11:8];
    wire        s1b_g1b     = |s1b_y_pad[15:12];
    wire        s1b_g2a     = |s1b_y_pad[19:16];
    wire        s1b_g2b     = |s1b_y_pad[23:20];
    wire        s1b_c_lo    = ((s1a_hi >= 2'd1) && s1b_g0_any) || ((s1a_hi >= 2'd2) && s1b_g1a);
    wire        s1b_c_hi    = ((s1a_hi >= 2'd2) && s1b_g1b)    || ((s1a_hi == 2'd3) && (s1b_g2a || s1b_g2b));
    wire        s1b_ctail_d = s1b_c_lo || s1b_c_hi;
    wire [6:0]  s1b_sel_g_d = (s1a_hi == 2'd0) ? s1b_y_pad[6:0]   :
                              (s1a_hi == 2'd1) ? s1b_y_pad[14:8]  :
                              (s1a_hi == 2'd2) ? s1b_y_pad[22:16] :
                                                 s1b_y_pad[30:24];

    (* extract_reset = "no" *) logic [25:0] s1b_x_frac_q;
    (* extract_reset = "no" *) logic [29:0] s1b_y_coarse_q;
    logic                                    s1b_ctail_q;
    logic [6:0]                              s1b_sel_g_q;
    (* max_fanout = 10 *)      logic [2:0]  s1b_shift_lo_q;
    logic                                    s1b_clamped_q, s1b_both_nz_q, s1b_sub_q, s1b_sign_q;
    logic signed [10:0]                      s1b_sf_q;
    logic                                    s1b_both_zero_q, s1b_nar_q;
    logic [3:0]                              s1b_flags_q;

    //-------------------------------------------------------------------------
    // Stage S2: Fine Right Shift (2-Level LUT) & Jam/Sticky Completion
    //-------------------------------------------------------------------------
    wire [30:0] s2_y_d;
    wire        s2_tail_d;

    logic [25:0]                       s2_x_frac_q;
    (* extract_reset = "no" *) logic [30:0] s2_y_q;
    (* max_fanout = 6 *)       logic        s2_sub_q;
    logic                              s2_tail_q, s2_sign_q;
    logic signed [10:0]                s2_sf_q;
    logic                              s2_both_zero_q, s2_nar_q;
    logic [3:0]                        s2_flags_q;

    posit_add_align_mo u_s2_align (
        .y_coarse       (s1b_y_coarse_q),
        .coarse_tail    (s1b_ctail_q),
        .sel_g          (s1b_sel_g_q),
        .shift_lo       (s1b_shift_lo_q),
        .clamped        (s1b_clamped_q),
        .both_nonzero   (s1b_both_nz_q),
        .y              (s2_y_d),
        .alignment_tail (s2_tail_d)
    );

    //-------------------------------------------------------------------------
    // Stage S3: Unsigned 31-bit Add/Subtract & Parallel Scale Pre-Increment
    //-------------------------------------------------------------------------
    wire [30:0]        s3_mag_d;
    wire signed [10:0] s3_sf_inc_d;

    logic [30:0]        s3_mag_q;
    logic signed [10:0] s3_sf_inc_q;
    logic               s3_tail_q, s3_sign_q;
    logic               s3_both_zero_q, s3_nar_q;
    logic [3:0]         s3_flags_q;

    posit_add_arith_comb u_s3_arith (
        .x_frac    (s2_x_frac_q),
        .y         (s2_y_q),
        .subtract  (s2_sub_q),
        .sf_base   (s2_sf_q),
        .magnitude (s3_mag_d),
        .sf_inc    (s3_sf_inc_d)
    );

    //-------------------------------------------------------------------------
    // Stage S4: Unified 31-bit Radix-4 LOD & Carry-Jam Seed
    //-------------------------------------------------------------------------
    wire [29:0] s4_seed_d;
    wire [4:0]  s4_count_d;
    wire        s4_nz_d;
    wire        s4_sticky_d;

    logic [29:0]        s4_seed_q;
    logic [4:0]         s4_count_q;
    logic               s4_nz_q, s4_sticky_q, s4_sign_q;
    logic signed [10:0] s4_sf_inc_q;
    logic               s4_both_zero_q, s4_nar_q;
    logic [3:0]         s4_flags_q;

    posit_add_lod_comb u_s4_lod (
        .magnitude      (s3_mag_q),
        .alignment_tail (s3_tail_q),
        .norm_seed      (s4_seed_d),
        .leading_count  (s4_count_d),
        .nonzero        (s4_nz_d),
        .sticky_raw     (s4_sticky_d)
    );

    //-------------------------------------------------------------------------
    // Stage S5: Parallel Left Shift, Scale Update, & Packer Pre-Decode
    //-------------------------------------------------------------------------
    wire               s5_sign_d, s5_zero_d, s5_nar_d, s5_sticky_d;
    wire signed [10:0] s5_sf_d;
    wire [28:0]        s5_frac_hi_d;
    wire [4:0]         s5_flags_d;

    (* extract_reset = "no" *) logic [28:0] frac_hi_q;
    (* max_fanout = 12 *)      logic        first_reg_q;
    (* max_fanout = 12 *)      logic [4:0]  offset_q;

    assign frac_hi   = frac_hi_q;
    assign first_reg = first_reg_q;
    assign offset    = offset_q;

    posit_add_norm_comb u_s5_norm (
        .norm_seed     (s4_seed_q),
        .leading_count (s4_count_q),
        .nonzero       (s4_nz_q),
        .sign_base     (s4_sign_q),
        .sf_inc        (s4_sf_inc_q),
        .sticky_raw    (s4_sticky_q),
        .both_zero     (s4_both_zero_q),
        .is_nar_in     (s4_nar_q),
        .flags_lo      (s4_flags_q),
        .sign          (s5_sign_d),
        .is_zero       (s5_zero_d),
        .is_nar        (s5_nar_d),
        .sf            (s5_sf_d),
        .frac_hi       (s5_frac_hi_d),
        .sticky        (s5_sticky_d),
        .flags_out     (s5_flags_d)
    );

    // Pre-decode regime offset & range flags using S5's surplus slack on sf.
    wire        s5_first_reg_d = ~s5_sf_d[10];
    wire [4:0]  s5_offset_d    = s5_sf_d[7:3] ^ {5{s5_sf_d[10]}};
    wire [2:0]  s5_sf_lo_d     = s5_sf_d[2:0];
    wire        s5_sf_ge_max_d = (s5_sf_d >= 11'sd240);
    wire        s5_sf_gt_max_d = (s5_sf_d >  11'sd240);
    wire        s5_sf_lt_min_d = (s5_sf_d < -11'sd240);

    //-------------------------------------------------------------------------
    // Unified Sequential Control (Async Reset ONLY on valid_q[5:0]) & Datapath
    //-------------------------------------------------------------------------
    always_ff @(posedge clk or negedge meta_sync2) begin
        if (!meta_sync2) begin
            valid_q <= 6'b000000;
        end else begin
            if (ready0) valid_q[0] <= `CK2Q in_valid;
            if (ready1) valid_q[1] <= `CK2Q valid_q[0];
            if (ready2) valid_q[2] <= `CK2Q valid_q[1];
            if (ready3) valid_q[3] <= `CK2Q valid_q[2];
            if (ready4) valid_q[4] <= `CK2Q valid_q[3];
            if (ready5) valid_q[5] <= `CK2Q valid_q[4];
        end
    end

    always_ff @(posedge clk) begin
        if (ready0 && in_valid) begin
            s1a_a_frac_q    <= `CK2Q a_frac;
            s1a_b_frac_q    <= `CK2Q b_frac;
            s1a_a_sign_q    <= `CK2Q a_sign;
            s1a_b_sign_q    <= `CK2Q b_sign;
            s1a_choose_a_q  <= `CK2Q s1a_choose_a_d;
            s1a_shift_q     <= `CK2Q s1a_shift_d;
            s1a_clamped_q   <= `CK2Q s1a_clamped_d;
            s1a_both_nz_q   <= `CK2Q s1a_both_nz_d;
            s1a_sub_q       <= `CK2Q s1a_sub_d;
            s1a_sf_q        <= `CK2Q s1a_sf_d;
            s1a_both_zero_q <= `CK2Q s1a_both_zero_d;
            s1a_nar_q       <= `CK2Q s1a_nar_d;
            s1a_flags_q     <= `CK2Q s1a_flags_d;
        end

        if (ready1 && valid_q[0]) begin
            s1b_x_frac_q    <= `CK2Q s1b_x_frac_d;
            s1b_y_coarse_q  <= `CK2Q s1b_y_coarse_d;
            s1b_ctail_q     <= `CK2Q s1b_ctail_d;
            s1b_sel_g_q     <= `CK2Q s1b_sel_g_d;
            s1b_shift_lo_q  <= `CK2Q s1a_shift_q[2:0];
            s1b_clamped_q   <= `CK2Q s1a_clamped_q;
            s1b_both_nz_q   <= `CK2Q s1a_both_nz_q;
            s1b_sub_q       <= `CK2Q s1a_sub_q;
            s1b_sign_q      <= `CK2Q s1b_sign_d;
            s1b_sf_q        <= `CK2Q s1a_sf_q;
            s1b_both_zero_q <= `CK2Q s1a_both_zero_q;
            s1b_nar_q       <= `CK2Q s1a_nar_q;
            s1b_flags_q     <= `CK2Q s1a_flags_q;
        end

        if (ready2 && valid_q[1]) begin
            s2_x_frac_q    <= `CK2Q s1b_x_frac_q;
            s2_y_q         <= `CK2Q s2_y_d;
            s2_tail_q      <= `CK2Q s2_tail_d;
            s2_sub_q       <= `CK2Q s1b_sub_q;
            s2_sign_q      <= `CK2Q s1b_sign_q;
            s2_sf_q        <= `CK2Q s1b_sf_q;
            s2_both_zero_q <= `CK2Q s1b_both_zero_q;
            s2_nar_q       <= `CK2Q s1b_nar_q;
            s2_flags_q     <= `CK2Q s1b_flags_q;
        end

        if (ready3 && valid_q[2]) begin
            s3_mag_q       <= `CK2Q s3_mag_d;
            s3_sf_inc_q    <= `CK2Q s3_sf_inc_d;
            s3_tail_q      <= `CK2Q s2_tail_q;
            s3_sign_q      <= `CK2Q s2_sign_q;
            s3_both_zero_q <= `CK2Q s2_both_zero_q;
            s3_nar_q       <= `CK2Q s2_nar_q;
            s3_flags_q     <= `CK2Q s2_flags_q;
        end

        if (ready4 && valid_q[3]) begin
            s4_seed_q      <= `CK2Q s4_seed_d;
            s4_count_q     <= `CK2Q s4_count_d;
            s4_nz_q        <= `CK2Q s4_nz_d;
            s4_sticky_q    <= `CK2Q s4_sticky_d;
            s4_sf_inc_q    <= `CK2Q s3_sf_inc_q;
            s4_sign_q      <= `CK2Q s3_sign_q;
            s4_both_zero_q <= `CK2Q s3_both_zero_q;
            s4_nar_q       <= `CK2Q s3_nar_q;
            s4_flags_q     <= `CK2Q s3_flags_q;
        end

        if (ready5) begin
            sign        <= `CK2Q s5_sign_d;
            is_zero     <= `CK2Q s5_zero_d;
            is_nar      <= `CK2Q s5_nar_d;
            first_reg_q <= `CK2Q s5_first_reg_d;
            offset_q    <= `CK2Q s5_offset_d;
            sf_lo       <= `CK2Q s5_sf_lo_d;
            sf_ge_max   <= `CK2Q s5_sf_ge_max_d;
            sf_gt_max   <= `CK2Q s5_sf_gt_max_d;
            sf_lt_min   <= `CK2Q s5_sf_lt_min_d;
            frac_hi_q   <= `CK2Q s5_frac_hi_d;
            sticky      <= `CK2Q s5_sticky_d;
            flags_out   <= `CK2Q s5_flags_d;
        end
    end

endmodule
// End of posit_add_mo.sv
