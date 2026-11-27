`timescale 1ns/1ps

module power_saif_tb;
    localparam int MAX_N = 32768;

    logic        clk;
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

    initial clk = 1'b0;
    always #5 clk = ~clk;

`ifdef POWER_TOP_F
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
    string variant_str;
    string wl_str;
    int    n_tx;
    int    vec_fd;
    int    out_fd;
    int    scan_rc;
    reg [31:0] tmp_a, tmp_b, tmp_c;
    reg [3:0]  tmp_n;

    int    n_in;
    int    n_out;
    int    window_cycles;
    int    max_window_cycles;
    bit    in_hs;
    bit    out_hs;

    initial begin
        n_tx = 20000;
        variant_str = "unknown";
        wl_str = "W1";
        if (!$value$plusargs("VEC=%s", vec_path)) $fatal(1, "Missing +VEC");
        if (!$value$plusargs("OUT=%s", out_path)) $fatal(1, "Missing +OUT");
        void'($value$plusargs("N=%d", n_tx));
        void'($value$plusargs("VARIANT=%s", variant_str));
        void'($value$plusargs("WL=%s", wl_str));
        if (n_tx <= 0 || n_tx > MAX_N) $fatal(1, "Invalid N=%0d", n_tx);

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

        rst_n = 1'b0;
        in_valid = 1'b0;
        out_ready = 1'b1;
        a = 32'd0;
        b = 32'd0;
        c = 32'd0;
        cfg_n = 4'd0;
        n_in = 0;
        n_out = 0;
        window_cycles = 0;
        max_window_cycles = n_tx * 40 + 1000;

        // 20 reset cycles -> rst_n = 1 -> 10 idle cycles -> lands at t = 295 ns
        repeat (20) @(posedge clk);
        #2;
        rst_n = 1'b1;
        repeat (10) @(posedge clk);

        // Step past t = 300 ns (SAIF opens at 300 ns) before driving vector 0 for posedge #31 at 305 ns
        #7;
        in_valid = 1'b1;
        a        = vec_a[0];
        b        = vec_b[0];
        c        = vec_c[0];
        cfg_n    = vec_n[0];

        forever begin
            @(posedge clk);
            window_cycles++;
            in_hs  = (in_valid === 1'b1) && (in_ready === 1'b1);
            out_hs = (out_valid === 1'b1) && (out_ready === 1'b1);

            if (out_hs) begin
                $fwrite(out_fd, "%08x %02x\n", d, flags);
                n_out++;
                if (n_out == n_tx) begin
                    $fclose(out_fd);
                    #5;
                    $display("POWER_TB variant=%s workload=%s n_in=%0d n_out=%0d window_cycles=%0d",
                             variant_str, wl_str, n_in + (in_hs ? 1 : 0), n_out, window_cycles);
                    $finish;
                end
            end

            if (window_cycles > max_window_cycles) begin
                $fclose(out_fd);
                $display("POWER_TB_TIMEOUT variant=%s workload=%s n_in=%0d n_out=%0d window_cycles=%0d",
                         variant_str, wl_str, n_in, n_out, window_cycles);
                $fatal(1, "POWER_TB_TIMEOUT");
            end

            #2;
            if (in_hs) begin
                n_in++;
                if (n_in < n_tx) begin
                    a     = vec_a[n_in];
                    b     = vec_b[n_in];
                    c     = vec_c[n_in];
                    cfg_n = vec_n[n_in];
                end else begin
                    in_valid = 1'b0;
                end
            end
        end
    end
endmodule
