`timescale 1ns/1ps

module timesim_mo_tb;
    localparam int MAX_N = 32768;
`ifdef HALF_PERIOD_NS_OVERRIDE
    localparam real HALF_PERIOD_NS = `HALF_PERIOD_NS_OVERRIDE;
`elsif TIMESIM_REF_F
    localparam real HALF_PERIOD_NS = 5.000;
`else
    localparam real HALF_PERIOD_NS = 2.500;
`endif

    logic        clk;
    logic        sample_clk;
    logic        rst_n;
    logic        in_valid;
    wire         in_ready;
    logic [31:0] a;
    logic [31:0] b;
    logic [31:0] c;
    logic [3:0]  cfg_n;
    wire         out_valid;
    logic        out_ready;
    wire  [31:0] d;
    wire  [4:0]  flags;

    int  sample_shift_ps;
    int  drive_shift_ps;
    int  legacy_io_shift_ps;
    real sample_shift_ns;
    real drive_delay_ns;

    initial begin
        clk = 1'b0;
        forever #(HALF_PERIOD_NS) clk = ~clk;
    end

    always @(clk) begin
        sample_clk <= #(sample_shift_ns) clk;
    end

`ifdef TIMESIM_REF_F
    week13_fused_ppa_top u_top (
        .clk       (clk),
        .rst_n     (rst_n),
        .in_valid  (in_valid),
        .in_ready  (in_ready),
        .a         (a),
        .b         (b),
        .c         (c),
        .cfg_n     (cfg_n),
        .cfg_ops   (2'd1),
        .out_valid (out_valid),
        .out_ready (out_ready),
        .d         (d),
        .flags     (flags)
    );
`else
    mac_f_mo_ppa_top u_top (
        .clk       (clk),
        .rst_n     (rst_n),
        .in_valid  (in_valid),
        .in_ready  (in_ready),
        .a         (a),
        .b         (b),
        .c         (c),
        .cfg_n     (cfg_n),
        .out_valid (out_valid),
        .out_ready (out_ready),
        .d         (d),
        .flags     (flags)
    );
`endif

    reg [31:0] vec_a [0:MAX_N-1];
    reg [31:0] vec_b [0:MAX_N-1];
    reg [31:0] vec_c [0:MAX_N-1];
    reg [3:0]  vec_n [0:MAX_N-1];

    string vec_path;
    string out_path;
    string ckpt_str;
    string wl_str;
    int    n_tx;
    int    bp_pct;
    int    bp_seed;
    int    vec_fd;
    int    out_fd;
    int    scan_rc;
    bit    has_sample_arg;
    bit    has_drive_arg;
    bit    has_legacy_arg;
    reg [31:0] tmp_a, tmp_b, tmp_c;
    reg [3:0]  tmp_n;

    int          n_in;
    int          n_out;
    int          window_cycles;
    int          max_window_cycles;
    int          xz_violations;
    int unsigned bp_rng;
    bit          in_hs;
    bit          out_hs;
    bit          next_ready_v;

    function automatic int unsigned next_lcg(inout int unsigned s);
        s = s * 32'd1664525 + 32'd1013904223;
        return s;
    endfunction

    initial begin
        n_tx               = 20000;
        bp_pct             = 100;
        bp_seed            = 1511497731; // 0x5A17B003
        sample_shift_ps    = 0;
        drive_shift_ps     = 200;
        legacy_io_shift_ps = 0;
        ckpt_str           = "unknown";
        wl_str             = "W1";

        if (!$value$plusargs("VEC=%s", vec_path)) $fatal(1, "Missing +VEC");
        if (!$value$plusargs("OUT=%s", out_path)) $fatal(1, "Missing +OUT");
        void'($value$plusargs("N=%d", n_tx));
        void'($value$plusargs("CKPT=%s", ckpt_str));
        void'($value$plusargs("WL=%s", wl_str));
        void'($value$plusargs("BP_PCT=%d", bp_pct));
        void'($value$plusargs("BP_SEED=%d", bp_seed));
        has_sample_arg = ($value$plusargs("SAMPLE_SHIFT_PS=%d", sample_shift_ps) != 0);
        has_drive_arg  = ($value$plusargs("DRIVE_SHIFT_PS=%d", drive_shift_ps) != 0);
        has_legacy_arg = ($value$plusargs("IO_SHIFT_PS=%d", legacy_io_shift_ps) != 0);
        if (!has_sample_arg && !has_drive_arg && has_legacy_arg) begin
            sample_shift_ps = legacy_io_shift_ps;
            drive_shift_ps  = legacy_io_shift_ps + 200;
        end

        if (n_tx <= 0 || n_tx > MAX_N) $fatal(1, "Invalid N=%0d", n_tx);
        if (sample_shift_ps < 0 || drive_shift_ps <= sample_shift_ps) begin
            $fatal(1, "Invalid SAMPLE_SHIFT_PS=%0d DRIVE_SHIFT_PS=%0d", sample_shift_ps, drive_shift_ps);
        end
        sample_shift_ns = real'(sample_shift_ps) / 1000.0;
        drive_delay_ns  = real'(drive_shift_ps - sample_shift_ps) / 1000.0;
        sample_clk      = 1'b0;

        vec_fd = $fopen(vec_path, "r");
        if (vec_fd == 0) $fatal(1, "Cannot open VEC file");
        for (int i = 0; i < n_tx; i++) begin
            scan_rc = $fscanf(vec_fd, "%h %h %h %h\n", tmp_a, tmp_b, tmp_c, tmp_n);
            if (scan_rc != 4) $fatal(1, "Unexpected EOF in VEC at index %0d", i);
            vec_a[i] = tmp_a;
            vec_b[i] = tmp_b;
            vec_c[i] = tmp_c;
            vec_n[i] = tmp_n;
        end
        $fclose(vec_fd);

        out_fd = $fopen(out_path, "w");
        if (out_fd == 0) $fatal(1, "Cannot open OUT file");

        rst_n             = 1'b0;
        in_valid          = 1'b0;
        out_ready         = 1'b1;
        a                 = 32'd0;
        b                 = 32'd0;
        c                 = 32'd0;
        cfg_n             = 4'd0;
        n_in              = 0;
        n_out             = 0;
        window_cycles     = 0;
        xz_violations     = 0;
        bp_rng            = bp_seed;
        max_window_cycles = n_tx * 55 + 4000;

        // Hold reset >= 40 cycles (> 100 ns glbl.GSR even at 200 MHz), then release in drive phase
        repeat (40) @(posedge sample_clk);
        #(drive_delay_ns);
        rst_n = 1'b1;
        repeat (20) @(posedge sample_clk);

        if (in_ready !== 1'b1) begin
            $display("TIMESIM_TB_ERROR in_ready=%b after reset wait", in_ready);
            $fatal(1, "in_ready not high after reset sequence");
        end

        #(drive_delay_ns);
        in_valid = 1'b1;
        a        = vec_a[0];
        b        = vec_b[0];
        c        = vec_c[0];
        cfg_n    = vec_n[0];
        if (bp_pct < 100) begin
            out_ready = (((next_lcg(bp_rng) >> 16) % 100) < bp_pct);
        end else begin
            out_ready = 1'b1;
        end

        forever begin
            @(posedge sample_clk);
            window_cycles++;

            if ($isunknown(in_ready) || $isunknown(out_valid) || $isunknown(d) || $isunknown(flags)) begin
                xz_violations++;
                if (xz_violations <= 10) begin
                    $display("TIMESIM_XZ_ERR ckpt=%s wl=%s cyc=%0d in_ready=%b out_valid=%b d=%h flags=%b",
                             ckpt_str, wl_str, window_cycles, in_ready, out_valid, d, flags);
                end
            end

            in_hs  = (in_valid === 1'b1) && (in_ready === 1'b1);
            out_hs = (out_valid === 1'b1) && (out_ready === 1'b1);

            if (in_hs) begin
                n_in++;
            end
            if (out_hs) begin
                $fwrite(out_fd, "%08x %02x\n", d, flags);
                n_out++;
                if (n_out == n_tx) begin
                    $fclose(out_fd);
                    #1.0;
                    $display("TIMESIM_TB ckpt=%s workload=%s n_in=%0d n_out=%0d window_cycles=%0d xz_violations=%0d",
                             ckpt_str, wl_str, n_in, n_out, window_cycles, xz_violations);
                    $finish;
                end
            end

            if (window_cycles > max_window_cycles) begin
                $fclose(out_fd);
                $display("TIMESIM_TB_TIMEOUT ckpt=%s workload=%s n_in=%0d n_out=%0d window_cycles=%0d xz_violations=%0d",
                         ckpt_str, wl_str, n_in, n_out, window_cycles, xz_violations);
                $fatal(1, "TIMESIM_TB_TIMEOUT");
            end

            #(drive_delay_ns);
            if (in_hs) begin
                if (n_in < n_tx) begin
                    a     = vec_a[n_in];
                    b     = vec_b[n_in];
                    c     = vec_c[n_in];
                    cfg_n = vec_n[n_in];
                end else begin
                    in_valid = 1'b0;
                end
            end

            if (bp_pct < 100) begin
                next_ready_v = (((next_lcg(bp_rng) >> 16) % 100) < bp_pct);
                out_ready    = next_ready_v;
            end else begin
                out_ready = 1'b1;
            end
        end
    end
endmodule
