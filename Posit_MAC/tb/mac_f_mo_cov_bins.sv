//-----------------------------------------------------------------------------
// File          : mac_f_mo_cov_bins.sv
// Project       : Posit MAC IP (Plan 10 M2 Functional + Verilator Coverage Hook)
// Description   : Sidecar monitor bound to mac_f_mo_wrapper (read-only) to
//                 track all 10 multi-lane functional coverage bin groups (M2-F)
//                 and trigger Verilator coveragep()->write() via DPI-C at final.
//                 Wrapped in verilator coverage_off so testbench logic does not
//                 pollute DUT RTL coverage metrics.
//-----------------------------------------------------------------------------
// verilator coverage_off
`include "posit_mac.vh"

import "DPI-C" function void cov_dump_dat(input string path);

module mac_f_mo_cov_bins #(
    parameter int LANES = 4
) (
    input  logic             clk,
    input  logic             rst_n,
    input  logic             meta_sync2,
    input  logic             in_valid,
    input  logic             in_ready,
    input  logic [3:0]       cfg_n,
    input  logic             ops_ready,
    input  logic             ops_valid_q,
    input  logic [3:0]       ops_cfg_n_q,
    input  logic             ops_zero_q,
    input  logic             ops_nar_q,
    input  logic [LANES-1:0] core_ready,
    input  logic [LANES-1:0] core_done,
    input  logic [LANES-1:0] hold_valid_q,
    input  logic [LANES-1:0] lane_launch,
    input  logic [LANES-1:0] lane_pop,
    input  logic [LANES-1:0] lane_done_vld,
    input  logic             merge_valid_q,
    input  logic             add_ready,
    input  int               in_flight_q,
    input  logic [5:0]       add_valid_q,
    input  logic             pack_p1_main_valid_q,
    input  logic             pack_p1_skid_valid_q,
    input  logic             pack_p2_valid_q
);
    localparam int PTR_W = (LANES > 1) ? $clog2(LANES) : 1;

    // Shadow round-robin pointers mirroring mac_f_mo_wrapper for uniform L=1/2/4 indexing
    logic [PTR_W-1:0] wr_ptr;
    logic [PTR_W-1:0] rd_ptr;

    always_ff @(posedge clk or negedge meta_sync2) begin
        if (!meta_sync2) begin
            wr_ptr <= '0;
            rd_ptr <= '0;
        end else if (LANES > 1) begin
            if (|lane_launch) wr_ptr <= `CK2Q (wr_ptr + PTR_W'(1));
            if (|lane_pop)    rd_ptr <= `CK2Q (rd_ptr + PTR_W'(1));
        end
    end

    // Bin counters
    longint unsigned bin_mul_occ [0:LANES];
    longint unsigned bin_ooo_hold_wait [0:LANES-1];
    longint unsigned bin_hold_ge1 [0:LANES-1];
    longint unsigned bin_hold_ge4 [0:LANES-1];
    longint unsigned bin_hold_ge12 [0:LANES-1];
    longint unsigned bin_wr_dispatch [0:LANES-1];
    longint unsigned bin_wr_wrap;
    longint unsigned bin_wr_ops_stall [0:LANES-1];
    longint unsigned bin_merge_stall;
    longint unsigned bin_pack_skid_full;
    longint unsigned bin_rst_k [1:LANES];
    longint unsigned bin_rst_ge_lp2;
    longint unsigned bin_cfg_n [0:LANES-1][0:12];
    longint unsigned bin_bypass_zero [0:LANES-1];
    longint unsigned bin_bypass_nar [0:LANES-1];
    longint unsigned bin_cfg_reject [13:15];

    int hold_age [0:LANES-1];

    initial begin
        for (int i = 0; i <= LANES; i++) bin_mul_occ[i] = 0;
        for (int i = 0; i < LANES; i++) begin
            bin_ooo_hold_wait[i] = 0;
            bin_hold_ge1[i] = 0;
            bin_hold_ge4[i] = 0;
            bin_hold_ge12[i] = 0;
            bin_wr_dispatch[i] = 0;
            bin_wr_ops_stall[i] = 0;
            bin_bypass_zero[i] = 0;
            bin_bypass_nar[i] = 0;
            hold_age[i] = 0;
            for (int n = 0; n <= 12; n++) bin_cfg_n[i][n] = 0;
        end
        bin_wr_wrap = 0;
        bin_merge_stall = 0;
        bin_pack_skid_full = 0;
        for (int k = 1; k <= LANES; k++) bin_rst_k[k] = 0;
        bin_rst_ge_lp2 = 0;
        for (int r = 13; r <= 15; r++) bin_cfg_reject[r] = 0;
    end

    always_ff @(posedge clk) begin
        /* verilator lint_off SYNCASYNCNET */
        // Group 7 triggers on the posedge where rst_n goes low while meta_sync2 is still 1
        // (reset_bridge_q clears on this posedge, resetting meta_sync2 asynchronously on #CK2Q)
        if (meta_sync2 && !rst_n) begin
            for (int k = 1; k <= LANES; k++) begin
                if (in_flight_q == k) bin_rst_k[k] <= bin_rst_k[k] + 64'd1;
            end
            if ((in_flight_q >= (LANES + 2)) &&
                ((|add_valid_q) || pack_p1_main_valid_q || pack_p1_skid_valid_q || pack_p2_valid_q)) begin
                bin_rst_ge_lp2 <= bin_rst_ge_lp2 + 64'd1;
            end
        end

        if (!meta_sync2) begin
            for (int l = 0; l < LANES; l++) hold_age[l] <= 0;
        end else begin
            // Sanity: shadow pointers agree with wrapper 1-hot signals
            assert (lane_launch == (|lane_launch ? (LANES'(1) << wr_ptr) : LANES'(0)))
                else $fatal(1, "cov_bins: wr_ptr mismatch with lane_launch");
            assert (lane_pop == (|lane_pop ? (LANES'(1) << rd_ptr) : LANES'(0)))
                else $fatal(1, "cov_bins: rd_ptr mismatch with lane_pop");

            // Group 1: active multiplier lane occupancy 0..LANES
            begin
                int busy_cnt;
                busy_cnt = 0;
                for (int l = 0; l < LANES; l++) begin
                    if (!core_ready[l]) busy_cnt++;
                end
                bin_mul_occ[busy_cnt] <= bin_mul_occ[busy_cnt] + 64'd1;
            end

            // Groups 2, 3, 4, 8, 9 (per lane)
            for (int l = 0; l < LANES; l++) begin
                // Group 2: multi-lane out-of-order completion forced into hold register
                if (LANES > 1) begin
                    if (core_done[l] && !lane_pop[l] && (PTR_W'(l) != rd_ptr) && !lane_done_vld[rd_ptr]) begin
                        bin_ooo_hold_wait[l] <= bin_ooo_hold_wait[l] + 64'd1;
                    end
                end

                // Group 3: hold duration >= 1, >= 4, >= 12 cycles (counted once per episode at threshold crossing)
                if (hold_valid_q[l]) begin
                    int next_age;
                    next_age = hold_age[l] + 1;
                    hold_age[l] <= next_age;
                    if (next_age == 1)  bin_hold_ge1[l]  <= bin_hold_ge1[l]  + 64'd1;
                    if (next_age == 4)  bin_hold_ge4[l]  <= bin_hold_ge4[l]  + 64'd1;
                    if (next_age == 12) bin_hold_ge12[l] <= bin_hold_ge12[l] + 64'd1;
                end else begin
                    hold_age[l] <= 0;
                end

                // Group 4: wr_ptr dispatch & ops_ready == 0 per lane
                if (lane_launch[l]) begin
                    bin_wr_dispatch[l] <= bin_wr_dispatch[l] + 64'd1;
                    if (LANES > 1 && (l == LANES - 1)) begin
                        bin_wr_wrap <= bin_wr_wrap + 64'd1;
                    end
                end
                if (!ops_ready && (PTR_W'(l) == wr_ptr)) begin
                    bin_wr_ops_stall[l] <= bin_wr_ops_stall[l] + 64'd1;
                end

                // Group 8: cfg_n 0..12 in each lane
                if (lane_launch[l] && (ops_cfg_n_q <= 4'd12)) begin
                    bin_cfg_n[l][ops_cfg_n_q] <= bin_cfg_n[l][ops_cfg_n_q] + 64'd1;
                end

                // Group 9: zero / NaR bypass in each lane
                if (lane_launch[l] && ops_zero_q) bin_bypass_zero[l] <= bin_bypass_zero[l] + 64'd1;
                if (lane_launch[l] && ops_nar_q)  bin_bypass_nar[l]  <= bin_bypass_nar[l]  + 64'd1;
            end

            // Unused-signal suppression for LANES==1 when ops_valid_q is passed as port
            if (ops_valid_q && 1'b0) begin
                bin_merge_stall <= bin_merge_stall;
            end

            // Group 5: merge_reg stall caused by add_ready = 0
            if (merge_valid_q && !add_ready) begin
                bin_merge_stall <= bin_merge_stall + 64'd1;
            end

            // Group 6: posit_pack_mo 2-slot skid (both main and skid valid)
            if (pack_p1_main_valid_q && pack_p1_skid_valid_q) begin
                bin_pack_skid_full <= bin_pack_skid_full + 64'd1;
            end

            // Group 10: invalid cfg_n 13..15 rejected
            if (rst_n && in_valid && !in_ready && (cfg_n >= 4'd13)) begin
                bin_cfg_reject[cfg_n] <= bin_cfg_reject[cfg_n] + 64'd1;
            end
        end
        /* verilator lint_on SYNCASYNCNET */
    end

    final begin
        string dat_path;
        string bins_path;
        if ($value$plusargs("COV_DAT=%s", dat_path)) begin
            cov_dump_dat(dat_path);
        end
        if ($value$plusargs("COV_BINS_OUT=%s", bins_path)) begin
            int fd;
            fd = $fopen(bins_path, "w");
            if (fd == 0) $fatal(1, "cov_bins: cannot open COV_BINS_OUT=%s", bins_path);
            $fwrite(fd, "{\n  \"lanes\": %0d,\n  \"bins\": {\n", LANES);

            for (int k = 0; k <= LANES; k++) begin
                $fwrite(fd, "    \"mul_occ/%0d\": %0d,\n", k, bin_mul_occ[k]);
            end
            if (LANES > 1) begin
                for (int l = 0; l < LANES; l++) begin
                    $fwrite(fd, "    \"ooo_hold_wait/lane_%0d\": %0d,\n", l, bin_ooo_hold_wait[l]);
                end
                $fwrite(fd, "    \"wr_ptr/wrap\": %0d,\n", bin_wr_wrap);
            end
            for (int l = 0; l < LANES; l++) begin
                $fwrite(fd, "    \"hold_dur/lane_%0d_ge1\": %0d,\n", l, bin_hold_ge1[l]);
                $fwrite(fd, "    \"hold_dur/lane_%0d_ge4\": %0d,\n", l, bin_hold_ge4[l]);
                $fwrite(fd, "    \"hold_dur/lane_%0d_ge12\": %0d,\n", l, bin_hold_ge12[l]);
                $fwrite(fd, "    \"wr_ptr/dispatch_lane_%0d\": %0d,\n", l, bin_wr_dispatch[l]);
                $fwrite(fd, "    \"wr_ptr/ops_stall_lane_%0d\": %0d,\n", l, bin_wr_ops_stall[l]);
                $fwrite(fd, "    \"bypass_zero/lane_%0d\": %0d,\n", l, bin_bypass_zero[l]);
                $fwrite(fd, "    \"bypass_nar/lane_%0d\": %0d,\n", l, bin_bypass_nar[l]);
                for (int n = 0; n <= 12; n++) begin
                    $fwrite(fd, "    \"cfg_n/lane_%0d_n_%0d\": %0d,\n", l, n, bin_cfg_n[l][n]);
                end
            end
            $fwrite(fd, "    \"merge_stall/add_not_ready\": %0d,\n", bin_merge_stall);
            $fwrite(fd, "    \"pack_skid/both_full\": %0d,\n", bin_pack_skid_full);
            for (int k = 1; k <= LANES; k++) begin
                $fwrite(fd, "    \"reset_inflight/k_%0d\": %0d,\n", k, bin_rst_k[k]);
            end
            $fwrite(fd, "    \"reset_inflight/ge_lanes_plus2_in_add_pack\": %0d,\n", bin_rst_ge_lp2);
            for (int r = 13; r <= 15; r++) begin
                $fwrite(fd, "    \"cfg_n_reject/n_%0d\": %0d%s\n", r, bin_cfg_reject[r], (r == 15) ? "" : ",");
            end
            $fwrite(fd, "  }\n}\n");
            $fclose(fd);
        end
    end
endmodule

bind mac_f_mo_wrapper mac_f_mo_cov_bins #(
    .LANES (LANES)
) u_cov_bins (
    .clk                  (clk),
    .rst_n                (rst_n),
    .meta_sync2           (meta_sync2),
    .in_valid             (in_valid),
    .in_ready             (in_ready),
    .cfg_n                (cfg_n),
    .ops_ready            (ops_ready),
    .ops_valid_q          (ops_valid_q),
    .ops_cfg_n_q          (ops_cfg_n_q),
    .ops_zero_q           (ops_zero_q),
    .ops_nar_q            (ops_nar_q),
    .core_ready           (core_ready),
    .core_done            (core_done),
    .hold_valid_q         (hold_valid_q),
    .lane_launch          (lane_launch),
    .lane_pop             (lane_pop),
    .lane_done_vld        (lane_done_vld),
    .merge_valid_q        (merge_valid_q),
    .add_ready            (add_ready),
    .in_flight_q          (in_flight_q),
    .add_valid_q          (u_add.valid_q),
    .pack_p1_main_valid_q (u_pack.p1_main_valid_q),
    .pack_p1_skid_valid_q (u_pack.p1_skid_valid_q),
    .pack_p2_valid_q      (u_pack.p2_valid_q)
);
// verilator coverage_on
