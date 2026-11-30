`timescale 1ns/1ps
`include "test_vectors_meta.svh"

module tb_posit_mac_axi;

    // Register offsets (byte addresses, 32-bit registers)
    localparam logic [5:0] REG_ID        = 6'h00;
    localparam logic [5:0] REG_CTRL      = 6'h04;
    localparam logic [5:0] REG_STATUS    = 6'h08;
    localparam logic [5:0] REG_A         = 6'h0C;
    localparam logic [5:0] REG_B         = 6'h10;
    localparam logic [5:0] REG_C         = 6'h14;
    localparam logic [5:0] REG_CFG_N     = 6'h18;
    localparam logic [5:0] REG_RES_D     = 6'h1C;
    localparam logic [5:0] REG_RES_FLAGS = 6'h20;
    localparam logic [5:0] REG_CNT_IN    = 6'h24;
    localparam logic [5:0] REG_CNT_OUT   = 6'h28;
    localparam logic [5:0] REG_LAT_LAST  = 6'h2C;

    // CTRL bits
    localparam logic [31:0] CTRL_PUSH     = 32'h0000_0001;
    localparam logic [31:0] CTRL_SOFT_RST = 32'h0000_0002;
    localparam logic [31:0] CTRL_POP      = 32'h0000_0004;
    localparam logic [31:0] CTRL_CLR_CNT  = 32'h0000_0008;

    // STATUS bit indices
    localparam int ST_PENDING         = 0;
    localparam int ST_IN_READY        = 1;
    localparam int ST_FIFO_EMPTY      = 2;
    localparam int ST_FIFO_FULL       = 3;
    localparam int ST_PUSH_ERR        = 4;
    localparam int ST_POP_ERR         = 5;
    localparam int ST_CORE_RST_ACTIVE = 6;

    localparam int IDX_CORNER_BASE = 0;
    localparam int IDX_RAND_BASE   = `VEC_CORNER_COUNT;
    localparam int IDX_SWEEP_BASE  = `VEC_CORNER_COUNT + `VEC_RAND_N12_COUNT;

    // DUT signals
    logic        aclk = 1'b0;
    logic        aresetn;

    logic [5:0]  s_axi_awaddr;
    logic [2:0]  s_axi_awprot;
    logic        s_axi_awvalid;
    logic        s_axi_awready;

    logic [31:0] s_axi_wdata;
    logic [3:0]  s_axi_wstrb;
    logic        s_axi_wvalid;
    logic        s_axi_wready;

    logic [1:0]  s_axi_bresp;
    logic        s_axi_bvalid;
    logic        s_axi_bready;

    logic [5:0]  s_axi_araddr;
    logic [2:0]  s_axi_arprot;
    logic        s_axi_arvalid;
    logic        s_axi_arready;

    logic [31:0] s_axi_rdata;
    logic [1:0]  s_axi_rresp;
    logic        s_axi_rvalid;
    logic        s_axi_rready;

    logic [3:0]  led;

    posit_mac_axi #(
        .LANES      (4),
        .FIFO_DEPTH (16)
    ) dut (
        .aclk          (aclk),
        .aresetn       (aresetn),
        .s_axi_awaddr  (s_axi_awaddr),
        .s_axi_awprot  (s_axi_awprot),
        .s_axi_awvalid (s_axi_awvalid),
        .s_axi_awready (s_axi_awready),
        .s_axi_wdata   (s_axi_wdata),
        .s_axi_wstrb   (s_axi_wstrb),
        .s_axi_wvalid  (s_axi_wvalid),
        .s_axi_wready  (s_axi_wready),
        .s_axi_bresp   (s_axi_bresp),
        .s_axi_bvalid  (s_axi_bvalid),
        .s_axi_bready  (s_axi_bready),
        .s_axi_araddr  (s_axi_araddr),
        .s_axi_arprot  (s_axi_arprot),
        .s_axi_arvalid (s_axi_arvalid),
        .s_axi_arready (s_axi_arready),
        .s_axi_rdata   (s_axi_rdata),
        .s_axi_rresp   (s_axi_rresp),
        .s_axi_rvalid  (s_axi_rvalid),
        .s_axi_rready  (s_axi_rready),
        .led           (led)
    );

    // 100 MHz clock (10 ns period, clear of `CK2Q #1)
    always #5 aclk = ~aclk;

    // Vector storage
    logic [31:0] vec_a     [0:`VEC_TOTAL_COUNT-1];
    logic [31:0] vec_b     [0:`VEC_TOTAL_COUNT-1];
    logic [31:0] vec_c     [0:`VEC_TOTAL_COUNT-1];
    logic [3:0]  vec_n     [0:`VEC_TOTAL_COUNT-1];
    logic [31:0] vec_d     [0:`VEC_TOTAL_COUNT-1];
    logic [4:0]  vec_flags [0:`VEC_TOTAL_COUNT-1];

    int total_pass = 0;
    int total_fail = 0;

    function automatic logic [4:0] fifo_cnt(input logic [31:0] status);
        return status[12:8];
    endfunction

    task automatic load_vectors();
        string hex_path;
        int fd;
        int idx;
        int rc;
        logic [31:0] ta, tb, tc, td;
        logic [3:0]  tn;
        logic [7:0]  tf;

        hex_path = "fpga/zynq_mini/sim/build/test_vectors.hex";
        if ($value$plusargs("HEX=%s", hex_path)) begin
            // Using plusarg path
        end

        fd = $fopen(hex_path, "r");
        if (fd == 0) begin
            $display("FATAL: cannot open vector hex file: %s", hex_path);
            $finish;
        end

        idx = 0;
        while (!$feof(fd) && idx < `VEC_TOTAL_COUNT) begin
            rc = $fscanf(fd, "%h %h %h %h %h %h\n", ta, tb, tc, tn, td, tf);
            if (rc == 6) begin
                vec_a[idx]     = ta;
                vec_b[idx]     = tb;
                vec_c[idx]     = tc;
                vec_n[idx]     = tn;
                vec_d[idx]     = td;
                vec_flags[idx] = tf[4:0];
                idx++;
            end
        end
        $fclose(fd);

        if (idx != `VEC_TOTAL_COUNT) begin
            $display("FATAL: expected %0d vectors in %s, loaded %0d", `VEC_TOTAL_COUNT, hex_path, idx);
            $finish;
        end
        $display("LOADED_VECTORS count=%0d from=%s", idx, hex_path);
    endtask

    task automatic hw_reset();
        aresetn       = 1'b0;
        s_axi_awaddr  = 6'h0;
        s_axi_awprot  = 3'b000;
        s_axi_awvalid = 1'b0;
        s_axi_wdata   = 32'h0;
        s_axi_wstrb   = 4'hF;
        s_axi_wvalid  = 1'b0;
        s_axi_bready  = 1'b0;
        s_axi_araddr  = 6'h0;
        s_axi_arprot  = 3'b000;
        s_axi_arvalid = 1'b0;
        s_axi_rready  = 1'b0;
        repeat (10) @(posedge aclk);
        #2;
        aresetn = 1'b1;
        repeat (8) @(posedge aclk);
    endtask

    task automatic axi_write(
        input  logic [5:0]  addr,
        input  logic [31:0] data,
        output bit          ok
    );
        bit aw_done, w_done, b_done;
        int cyc;

        ok = 1'b1;
        aw_done = 1'b0;
        w_done  = 1'b0;
        b_done  = 1'b0;

        @(posedge aclk);
        #2;
        s_axi_awaddr  = addr;
        s_axi_awprot  = 3'b000;
        s_axi_awvalid = 1'b1;
        s_axi_wdata   = data;
        s_axi_wstrb   = 4'hF;
        s_axi_wvalid  = 1'b1;
        s_axi_bready  = 1'b1;

        for (cyc = 0; cyc < 200; cyc++) begin
            @(posedge aclk);
            if (!aw_done && s_axi_awvalid && s_axi_awready) aw_done = 1'b1;
            if (!w_done  && s_axi_wvalid  && s_axi_wready)  w_done  = 1'b1;
            if (s_axi_bvalid && s_axi_bready) begin
                if (s_axi_bresp !== 2'b00) ok = 1'b0;
                b_done = 1'b1;
            end
            #2;
            if (aw_done) s_axi_awvalid = 1'b0;
            if (w_done)  s_axi_wvalid  = 1'b0;
            if (b_done) begin
                s_axi_bready = 1'b0;
                return;
            end
        end

        s_axi_awvalid = 1'b0;
        s_axi_wvalid  = 1'b0;
        s_axi_bready  = 1'b0;
        ok = 1'b0;
    endtask

    task automatic axi_read(
        input  logic [5:0]  addr,
        output logic [31:0] data,
        output bit          ok
    );
        bit ar_done, r_done;
        int cyc;

        ok   = 1'b1;
        data = 32'h0;
        ar_done = 1'b0;
        r_done  = 1'b0;

        @(posedge aclk);
        #2;
        s_axi_araddr  = addr;
        s_axi_arprot  = 3'b000;
        s_axi_arvalid = 1'b1;
        s_axi_rready  = 1'b1;

        for (cyc = 0; cyc < 200; cyc++) begin
            @(posedge aclk);
            if (!ar_done && s_axi_arvalid && s_axi_arready) ar_done = 1'b1;
            if (s_axi_rvalid && s_axi_rready) begin
                data = s_axi_rdata;
                if (s_axi_rresp !== 2'b00) ok = 1'b0;
                r_done = 1'b1;
            end
            #2;
            if (ar_done) s_axi_arvalid = 1'b0;
            if (r_done) begin
                s_axi_rready = 1'b0;
                return;
            end
        end

        s_axi_arvalid = 1'b0;
        s_axi_rready  = 1'b0;
        ok = 1'b0;
    endtask

    task automatic poll_status_bit(
        input  int          bit_idx,
        input  bit          exp_val,
        input  int          max_polls,
        output logic [31:0] status_out,
        output bit          ok
    );
        int i;
        bit r_ok;
        ok = 1'b0;
        status_out = 32'h0;
        for (i = 0; i < max_polls; i++) begin
            axi_read(REG_STATUS, status_out, r_ok);
            if (!r_ok) begin
                ok = 1'b0;
                return;
            end
            if (status_out[bit_idx] === exp_val) begin
                ok = 1'b1;
                return;
            end
        end
    endtask

    task automatic push_vec(
        input  logic [31:0] a,
        input  logic [31:0] b,
        input  logic [31:0] c,
        input  logic [3:0]  n,
        input  bit          write_cfg_n,
        output bit          ok
    );
        bit w_ok;
        logic [31:0] st;
        ok = 1'b1;
        axi_write(REG_A, a, w_ok); if (!w_ok) ok = 1'b0;
        axi_write(REG_B, b, w_ok); if (!w_ok) ok = 1'b0;
        axi_write(REG_C, c, w_ok); if (!w_ok) ok = 1'b0;
        if (write_cfg_n) begin
            axi_write(REG_CFG_N, {28'h0, n}, w_ok); if (!w_ok) ok = 1'b0;
        end
        axi_write(REG_CTRL, CTRL_PUSH, w_ok); if (!w_ok) ok = 1'b0;
        poll_status_bit(ST_PENDING, 1'b0, 400, st, w_ok);
        if (!w_ok) ok = 1'b0;
    endtask

    task automatic wait_and_pop_check(
        input  string       tname,
        input  int          vec_idx,
        inout  int          p_cnt,
        inout  int          f_cnt,
        inout  int          err_prints,
        inout  int          to_cnt
    );
        logic [31:0] st, got_d, got_f;
        bit ok;
        logic [31:0] exp_d;
        logic [4:0]  exp_f;

        exp_d = vec_d[vec_idx];
        exp_f = vec_flags[vec_idx];

        poll_status_bit(ST_FIFO_EMPTY, 1'b0, 2000, st, ok);
        if (!ok) begin
            f_cnt++;
            to_cnt++;
            if (err_prints < 5) begin
                $display("MISMATCH %s idx=%0d timeout waiting fifo_empty==0 (status=0x%08x)",
                         tname, vec_idx, st);
                err_prints++;
            end
            return;
        end

        axi_read(REG_RES_D, got_d, ok);
        if (!ok) begin f_cnt++; return; end
        axi_read(REG_RES_FLAGS, got_f, ok);
        if (!ok) begin f_cnt++; return; end

        if ((got_d === exp_d) && (got_f[4:0] === exp_f)) begin
            p_cnt++;
        end else begin
            f_cnt++;
            if (err_prints < 5) begin
                $display("MISMATCH %s idx=%0d a=0x%08x b=0x%08x c=0x%08x n=%0d got_d=0x%08x exp_d=0x%08x got_f=0x%02x exp_f=0x%02x",
                         tname, vec_idx, vec_a[vec_idx], vec_b[vec_idx], vec_c[vec_idx], vec_n[vec_idx],
                         got_d, exp_d, got_f[4:0], exp_f);
                err_prints++;
            end
        end

        axi_write(REG_CTRL, CTRL_POP, ok);
        if (!ok) f_cnt++;
    endtask

    task automatic record_result(input string tname, input int p_cnt, input int f_cnt);
        total_pass += p_cnt;
        total_fail += f_cnt;
        $display("SIM_RESULT test=%s pass=%0d fail=%0d", tname, p_cnt, f_cnt);
    endtask

    //-------------------------------------------------------------------------
    // S0: Golden L1 vs mo4 through AXI (2000 random n=12 + full CORNER set)
    //-------------------------------------------------------------------------
    task automatic run_s0();
        int p, f, ep, tc, i;
        bit ok;
        p = 0; f = 0; ep = 0; tc = 0;
        hw_reset();

        for (i = 0; i < 2000; i++) begin
            push_vec(vec_a[IDX_RAND_BASE + i], vec_b[IDX_RAND_BASE + i],
                     vec_c[IDX_RAND_BASE + i], vec_n[IDX_RAND_BASE + i], 1'b1, ok);
            if (!ok) begin
                f++; tc++;
                if (ep < 5) begin $display("MISMATCH S0 rand i=%0d push timeout", i); ep++; end
            end else begin
                wait_and_pop_check("S0_RAND", IDX_RAND_BASE + i, p, f, ep, tc);
            end
            if (f >= 16 || tc >= 5) begin
                $display("NOTE S0_RAND aborted early after fail=%0d timeouts=%0d", f, tc);
                break;
            end
        end

        if (f == 0) begin
            for (i = 0; i < `VEC_CORNER_COUNT; i++) begin
                push_vec(vec_a[IDX_CORNER_BASE + i], vec_b[IDX_CORNER_BASE + i],
                         vec_c[IDX_CORNER_BASE + i], vec_n[IDX_CORNER_BASE + i], 1'b1, ok);
                if (!ok) begin
                    f++; tc++;
                    if (ep < 5) begin $display("MISMATCH S0 corner i=%0d push timeout", i); ep++; end
                end else begin
                    wait_and_pop_check("S0_CORNER", IDX_CORNER_BASE + i, p, f, ep, tc);
                end
                if (f >= 16 || tc >= 5) begin
                    $display("NOTE S0_CORNER aborted early after fail=%0d timeouts=%0d", f, tc);
                    break;
                end
            end
        end

        record_result("S0", p, f);
    endtask

    //-------------------------------------------------------------------------
    // S1: ID and reset defaults
    //-------------------------------------------------------------------------
    task automatic run_s1();
        int p, f;
        logic [31:0] id_val, st_val, cfgn_val;
        bit ok;
        p = 0; f = 0;
        hw_reset();

        axi_read(REG_ID, id_val, ok);
        if (ok && id_val === 32'h504D_4134) p++; else begin
            f++; $display("MISMATCH S1 ID=0x%08x exp=0x504D4134", id_val);
        end

        axi_read(REG_STATUS, st_val, ok);
        if (ok &&
            st_val[ST_PENDING] === 1'b0 &&
            st_val[ST_FIFO_EMPTY] === 1'b1 &&
            st_val[ST_FIFO_FULL] === 1'b0 &&
            st_val[ST_PUSH_ERR] === 1'b0 &&
            st_val[ST_POP_ERR] === 1'b0 &&
            fifo_cnt(st_val) === 5'd0) begin
            p++;
        end else begin
            f++; $display("MISMATCH S1 STATUS=0x%08x", st_val);
        end

        axi_read(REG_CFG_N, cfgn_val, ok);
        if (ok && cfgn_val[3:0] === 4'd12) p++; else begin
            f++; $display("MISMATCH S1 CFG_N=0x%08x exp=12", cfgn_val);
        end

        record_result("S1", p, f);
    endtask

    //-------------------------------------------------------------------------
    // S2: Single transaction 1.0 * 1.0 + 1.0, POP, CNT_IN == CNT_OUT == 1
    //-------------------------------------------------------------------------
    task automatic run_s2();
        int p, f, ep, tc;
        logic [31:0] st, cin, cout;
        bit ok;
        p = 0; f = 0; ep = 0; tc = 0;
        hw_reset();

        push_vec(32'h4000_0000, 32'h4000_0000, 32'h4000_0000, 4'd12, 1'b1, ok);
        if (!ok) begin
            f++; $display("MISMATCH S2 push timeout");
        end else begin
            wait_and_pop_check("S2", IDX_CORNER_BASE, p, f, ep, tc);
            axi_read(REG_STATUS, st, ok);
            if (ok && st[ST_FIFO_EMPTY] === 1'b1) p++; else begin
                f++; $display("MISMATCH S2 fifo_empty after POP status=0x%08x", st);
            end
            axi_read(REG_CNT_IN, cin, ok);
            if (ok && cin === 32'd1) p++; else begin
                f++; $display("MISMATCH S2 CNT_IN=%0d exp=1", cin);
            end
            axi_read(REG_CNT_OUT, cout, ok);
            if (ok && cout === 32'd1) p++; else begin
                f++; $display("MISMATCH S2 CNT_OUT=%0d exp=1", cout);
            end
        end

        record_result("S2", p, f);
    endtask

    //-------------------------------------------------------------------------
    // S3: Corner vectors (0, NaR, +/-maxpos, +/-minpos, +/-1, cancellation, sat)
    //-------------------------------------------------------------------------
    task automatic run_s3();
        int p, f, ep, tc, i;
        bit ok;
        p = 0; f = 0; ep = 0; tc = 0;
        hw_reset();

        for (i = 0; i < `VEC_CORNER_COUNT; i++) begin
            push_vec(vec_a[IDX_CORNER_BASE + i], vec_b[IDX_CORNER_BASE + i],
                     vec_c[IDX_CORNER_BASE + i], vec_n[IDX_CORNER_BASE + i], 1'b1, ok);
            if (!ok) begin
                f++; tc++;
                if (ep < 5) begin $display("MISMATCH S3 i=%0d push timeout", i); ep++; end
            end else begin
                wait_and_pop_check("S3", IDX_CORNER_BASE + i, p, f, ep, tc);
            end
            if (f >= 16 || tc >= 5) begin
                $display("NOTE S3 aborted early after fail=%0d timeouts=%0d", f, tc);
                break;
            end
        end

        record_result("S3", p, f);
    endtask

    //-------------------------------------------------------------------------
    // S4: Sweep n = 0..12 (200 vectors per n = 2600 total)
    //-------------------------------------------------------------------------
    task automatic run_s4();
        int p, f, ep, tc, n_val, j, v_idx;
        logic [31:0] rback;
        bit ok;
        p = 0; f = 0; ep = 0; tc = 0;
        hw_reset();

        for (n_val = 0; n_val <= 12; n_val++) begin
            axi_write(REG_CFG_N, n_val[31:0], ok);
            axi_read(REG_CFG_N, rback, ok);
            if (!ok || rback[3:0] !== n_val[3:0]) begin
                f++;
                if (ep < 5) begin
                    $display("MISMATCH S4 CFG_N readback=%0d exp=%0d", rback[3:0], n_val);
                    ep++;
                end
            end

            for (j = 0; j < 200; j++) begin
                v_idx = IDX_SWEEP_BASE + n_val * `VEC_SWEEP_PER_N + j;
                push_vec(vec_a[v_idx], vec_b[v_idx], vec_c[v_idx], vec_n[v_idx], 1'b0, ok);
                if (!ok) begin
                    f++; tc++;
                    if (ep < 5) begin $display("MISMATCH S4 n=%0d j=%0d push timeout", n_val, j); ep++; end
                end else begin
                    wait_and_pop_check("S4", v_idx, p, f, ep, tc);
                end
                if (f >= 16 || tc >= 5) break;
            end
            if (f >= 16 || tc >= 5) begin
                $display("NOTE S4 aborted early at n=%0d fail=%0d timeouts=%0d", n_val, f, tc);
                break;
            end
        end

        record_result("S4", p, f);
    endtask

    //-------------------------------------------------------------------------
    // S5: In-order 8-push burst without POP, then 8 POP checks
    //-------------------------------------------------------------------------
    task automatic run_s5();
        int p, f, ep, tc, i, cyc;
        logic [31:0] st;
        bit ok;
        p = 0; f = 0; ep = 0; tc = 0;
        hw_reset();

        for (i = 0; i < 8; i++) begin
            push_vec(vec_a[IDX_RAND_BASE + i], vec_b[IDX_RAND_BASE + i],
                     vec_c[IDX_RAND_BASE + i], 4'd12, (i == 0), ok);
            if (!ok) begin f++; tc++; end
        end

        ok = 1'b0;
        for (cyc = 0; cyc < 2000; cyc++) begin
            axi_read(REG_STATUS, st, ok);
            if (ok && fifo_cnt(st) === 5'd8) begin
                ok = 1'b1;
                break;
            end
            ok = 1'b0;
        end
        if (ok) p++; else begin
            f++; $display("MISMATCH S5 fifo_count=%0d exp=8 (status=0x%08x)", fifo_cnt(st), st);
        end

        for (i = 0; i < 8; i++) begin
            wait_and_pop_check("S5", IDX_RAND_BASE + i, p, f, ep, tc);
            if (tc >= 5) break;
        end

        record_result("S5", p, f);
    endtask

    //-------------------------------------------------------------------------
    // S6: Backpressure FIFO full (24 PUSH without POP -> drain all 24)
    //-------------------------------------------------------------------------
    task automatic run_s6();
        int p, f, ep, tc, i, cyc;
        logic [31:0] st, cin, cout;
        bit ok;
        p = 0; f = 0; ep = 0; tc = 0;
        hw_reset();
        axi_write(REG_CTRL, CTRL_CLR_CNT, ok);

        for (i = 0; i < 24; i++) begin
            push_vec(vec_a[IDX_RAND_BASE + 100 + i], vec_b[IDX_RAND_BASE + 100 + i],
                     vec_c[IDX_RAND_BASE + 100 + i], 4'd12, (i == 0), ok);
            if (!ok) begin
                f++; tc++;
                if (ep < 5) begin $display("MISMATCH S6 push i=%0d timeout", i); ep++; end
                if (tc >= 5) break;
            end
        end

        if (tc < 5) begin
            ok = 1'b0;
            for (cyc = 0; cyc < 2000; cyc++) begin
                axi_read(REG_STATUS, st, ok);
                if (ok && st[ST_FIFO_FULL] === 1'b1 && fifo_cnt(st) === 5'd16) begin
                    ok = 1'b1;
                    break;
                end
                ok = 1'b0;
            end
            if (ok) p++; else begin
                f++; $display("MISMATCH S6 expected fifo_full=1 fifo_count=16 (status=0x%08x)", st);
            end

            for (i = 0; i < 24; i++) begin
                wait_and_pop_check("S6", IDX_RAND_BASE + 100 + i, p, f, ep, tc);
                if (tc >= 5) break;
            end

            axi_read(REG_STATUS, st, ok);
            if (ok && st[ST_FIFO_EMPTY] === 1'b1 && fifo_cnt(st) === 5'd0) p++; else begin
                f++; $display("MISMATCH S6 expected empty after 24 pops (status=0x%08x)", st);
            end
            axi_read(REG_CNT_IN, cin, ok);
            axi_read(REG_CNT_OUT, cout, ok);
            if (cin === 32'd24 && cout === 32'd24) p++; else begin
                f++; $display("MISMATCH S6 CNT_IN=%0d CNT_OUT=%0d exp=24/24", cin, cout);
            end
        end

        record_result("S6", p, f);
    endtask

    //-------------------------------------------------------------------------
    // S7: Invalid cfg_n = 13 -> in_ready=0, pending=1, 2nd PUSH -> push_err=1
    //-------------------------------------------------------------------------
    task automatic run_s7();
        int p, f, ep, tc;
        logic [31:0] st;
        bit ok;
        p = 0; f = 0; ep = 0; tc = 0;
        hw_reset();

        axi_write(REG_A, 32'h4000_0000, ok);
        axi_write(REG_B, 32'h4000_0000, ok);
        axi_write(REG_C, 32'h4000_0000, ok);
        axi_write(REG_CFG_N, 32'd13, ok);
        axi_write(REG_CTRL, CTRL_PUSH, ok);
        repeat (6) @(posedge aclk);

        axi_read(REG_STATUS, st, ok);
        if (ok && st[ST_PENDING] === 1'b1 && st[ST_IN_READY] === 1'b0) p++; else begin
            f++; $display("MISMATCH S7 invalid cfg_n=13 STATUS=0x%08x exp pending=1 in_ready=0", st);
        end

        // 2nd PUSH while pending -> push_err=1
        axi_write(REG_CTRL, CTRL_PUSH, ok);
        axi_read(REG_STATUS, st, ok);
        if (ok && st[ST_PUSH_ERR] === 1'b1) p++; else begin
            f++; $display("MISMATCH S7 2nd PUSH STATUS=0x%08x exp push_err=1", st);
        end

        // SOFT_RST clears pending, push_err, and recovers
        axi_write(REG_CTRL, CTRL_SOFT_RST, ok);
        poll_status_bit(ST_CORE_RST_ACTIVE, 1'b0, 100, st, ok);
        if (ok && st[ST_PENDING] === 1'b0 && st[ST_PUSH_ERR] === 1'b0) p++; else begin
            f++; $display("MISMATCH S7 post SOFT_RST STATUS=0x%08x", st);
        end

        push_vec(32'h4000_0000, 32'h4000_0000, 32'h4000_0000, 4'd12, 1'b1, ok);
        if (ok) wait_and_pop_check("S7", IDX_CORNER_BASE, p, f, ep, tc);
        else f++;

        record_result("S7", p, f);
    endtask

    //-------------------------------------------------------------------------
    // S8: Mid-flight soft reset + LAT_LAST measurement
    //-------------------------------------------------------------------------
    task automatic run_s8();
        int p, f, ep, tc, i;
        logic [31:0] st, cin, cout, lat;
        bit ok, saw_rst_hi;
        p = 0; f = 0; ep = 0; tc = 0;
        hw_reset();

        axi_write(REG_CFG_N, 32'd12, ok);
        for (i = 0; i < 4; i++) begin
            push_vec(vec_a[IDX_RAND_BASE + 200 + i], vec_b[IDX_RAND_BASE + 200 + i],
                     vec_c[IDX_RAND_BASE + 200 + i], 4'd12, 1'b0, ok);
            if (!ok) begin f++; break; end
        end

        axi_write(REG_CTRL, CTRL_SOFT_RST, ok);
        saw_rst_hi = 1'b0;
        for (i = 0; i < 40; i++) begin
            axi_read(REG_STATUS, st, ok);
            if (ok && st[ST_CORE_RST_ACTIVE] === 1'b1) saw_rst_hi = 1'b1;
            if (ok && saw_rst_hi && st[ST_CORE_RST_ACTIVE] === 1'b0) break;
        end
        if (saw_rst_hi && st[ST_CORE_RST_ACTIVE] === 1'b0) p++; else begin
            f++; $display("MISMATCH S8 core_rst_active pulse not observed/cleared (saw=%0b status=0x%08x)",
                          saw_rst_hi, st);
        end

        axi_read(REG_STATUS, st, ok);
        axi_read(REG_CNT_IN, cin, ok);
        axi_read(REG_CNT_OUT, cout, ok);
        if (st[ST_FIFO_EMPTY] === 1'b1 && fifo_cnt(st) === 5'd0 &&
            cin === 32'd0 && cout === 32'd0) begin
            p++;
        end else begin
            f++; $display("MISMATCH S8 post-reset STATUS=0x%08x CNT_IN=%0d CNT_OUT=%0d", st, cin, cout);
        end

        for (i = 0; i < 10; i++) begin
            push_vec(vec_a[IDX_RAND_BASE + 300 + i], vec_b[IDX_RAND_BASE + 300 + i],
                     vec_c[IDX_RAND_BASE + 300 + i], 4'd12, 1'b0, ok);
            if (!ok) begin
                f++; tc++;
                if (tc >= 5) break;
            end else begin
                wait_and_pop_check("S8", IDX_RAND_BASE + 300 + i, p, f, ep, tc);
                if (i == 0 && tc == 0) begin
                    axi_read(REG_LAT_LAST, lat, ok);
                    $display("S8_LAT_LAST=%0d", lat);
                end
            end
        end

        record_result("S8", p, f);
    endtask

    initial begin
        load_vectors();
        run_s0();
        run_s1();
        run_s2();
        run_s3();
        run_s4();
        run_s5();
        run_s6();
        run_s7();
        run_s8();
        $display("SIM_SUMMARY total_pass=%0d total_fail=%0d", total_pass, total_fail);
        $finish;
    end

endmodule
