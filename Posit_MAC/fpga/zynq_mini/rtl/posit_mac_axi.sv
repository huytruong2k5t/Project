//-----------------------------------------------------------------------------
// File          : posit_mac_axi.sv
// Description   : AXI4-Lite slave wrapper around posit_mac_f_mo (LANES=4)
//                 with 16-entry result FIFO, soft-reset bridge, counters,
//                 and exact per-transaction cycle latency measurement.
//-----------------------------------------------------------------------------
module posit_mac_axi #(
    parameter int LANES      = 4,
    parameter int FIFO_DEPTH = 16
) (
    input  logic        aclk,
    input  logic        aresetn,

    input  logic [5:0]  s_axi_awaddr,
    input  logic [2:0]  s_axi_awprot,
    input  logic        s_axi_awvalid,
    output logic        s_axi_awready,

    input  logic [31:0] s_axi_wdata,
    input  logic [3:0]  s_axi_wstrb,
    input  logic        s_axi_wvalid,
    output logic        s_axi_wready,

    output logic [1:0]  s_axi_bresp,
    output logic        s_axi_bvalid,
    input  logic        s_axi_bready,

    input  logic [5:0]  s_axi_araddr,
    input  logic [2:0]  s_axi_arprot,
    input  logic        s_axi_arvalid,
    output logic        s_axi_arready,

    output logic [31:0] s_axi_rdata,
    output logic [1:0]  s_axi_rresp,
    output logic        s_axi_rvalid,
    input  logic        s_axi_rready,

    output logic [3:0]  led
);
    localparam logic [31:0] IP_ID         = 32'h504D_4134; // "PMA4"
    localparam logic [5:0]  REG_ID        = 6'h00;
    localparam logic [5:0]  REG_CTRL      = 6'h04;
    localparam logic [5:0]  REG_STATUS    = 6'h08;
    localparam logic [5:0]  REG_A         = 6'h0C;
    localparam logic [5:0]  REG_B         = 6'h10;
    localparam logic [5:0]  REG_C         = 6'h14;
    localparam logic [5:0]  REG_CFG_N     = 6'h18;
    localparam logic [5:0]  REG_RES_D     = 6'h1C;
    localparam logic [5:0]  REG_RES_FLAGS = 6'h20;
    localparam logic [5:0]  REG_CNT_IN    = 6'h24;
    localparam logic [5:0]  REG_CNT_OUT   = 6'h28;
    localparam logic [5:0]  REG_LAT_LAST  = 6'h2C;

    localparam int FIFO_AW = (FIFO_DEPTH > 1) ? $clog2(FIFO_DEPTH) : 1;
    localparam int TS_DEPTH = 32;
    localparam int TS_AW    = 5;

    /* verilator lint_off UNUSEDSIGNAL */
    wire _unused_prot = &{1'b0, s_axi_awprot, s_axi_arprot};
    /* verilator lint_on UNUSEDSIGNAL */

    // AXI4-Lite write channel capture
    logic        aw_seen_q, w_seen_q;
    logic [5:0]  awaddr_q;
    logic [31:0] wdata_q;
    logic [3:0]  wstrb_q;

    wire aw_hs   = s_axi_awvalid && s_axi_awready;
    wire w_hs    = s_axi_wvalid  && s_axi_wready;
    wire wr_fire = (aw_seen_q || aw_hs) && (w_seen_q || w_hs) && !s_axi_bvalid;

    wire [5:0]  wr_addr = aw_seen_q ? awaddr_q : s_axi_awaddr;
    wire [31:0] wr_data = w_seen_q  ? wdata_q  : s_axi_wdata;
    wire [3:0]  wr_strb = w_seen_q  ? wstrb_q  : s_axi_wstrb;

    assign s_axi_awready = aresetn && !s_axi_bvalid && !aw_seen_q;
    assign s_axi_wready  = aresetn && !s_axi_bvalid && !w_seen_q;
    assign s_axi_bresp   = 2'b00;

    assign s_axi_arready = aresetn && !s_axi_rvalid;
    assign s_axi_rresp   = 2'b00;

    // Software-visible operand/config registers
    logic [31:0] reg_a_q, reg_b_q, reg_c_q;
    logic [3:0]  reg_cfg_n_q;

    // Pending input latch for core handshake
    logic        pending_q;
    logic [31:0] pend_a_q, pend_b_q, pend_c_q;
    logic [3:0]  pend_cfg_n_q;

    // Sticky error flags and soft-reset pulse counter
    logic        push_err_q, pop_err_q;
    logic [4:0]  soft_rst_cnt_q;
    wire         soft_rst_active = (soft_rst_cnt_q != 5'd0);
    wire         rst_n_core      = aresetn && !soft_rst_active;

    // Core interface signals
    wire         core_in_valid;
    wire         core_in_ready;
    wire         core_out_valid;
    wire         core_out_ready;
    wire [31:0]  core_d;
    wire [4:0]   core_flags;

    // Result FIFO
    logic [36:0]       fifo_mem [0:FIFO_DEPTH-1];
    logic [FIFO_AW-1:0] fifo_wr_ptr_q, fifo_rd_ptr_q;
    logic [FIFO_AW:0]   fifo_cnt_q;

    wire fifo_empty = (fifo_cnt_q == '0);
    wire fifo_full  = (fifo_cnt_q == FIFO_DEPTH[FIFO_AW:0]);

    assign core_in_valid  = pending_q && !soft_rst_active;
    assign core_out_ready = !fifo_full && !soft_rst_active;

    wire core_in_fire  = core_in_valid  && core_in_ready;
    wire core_out_fire = core_out_valid && core_out_ready;

    // Counters and latency timestamp queue
    logic [31:0]      cnt_in_q, cnt_out_q, lat_last_q, cyc_cnt_q;
    logic [31:0]      ts_mem [0:TS_DEPTH-1];
    logic [TS_AW-1:0] ts_wr_ptr_q, ts_rd_ptr_q;
    logic [26:0]      hb_cnt_q;

    // Control write decodes
    wire ctrl_wr      = wr_fire && (wr_addr == REG_CTRL) && wr_strb[0];
    wire soft_rst_cmd = ctrl_wr && wr_data[1];
    wire push_cmd     = ctrl_wr && !wr_data[1] && wr_data[0];
    wire pop_cmd      = ctrl_wr && !wr_data[1] && wr_data[2];
    wire clr_cnt_cmd  = ctrl_wr && !wr_data[1] && wr_data[3];

    wire fifo_push = core_out_fire;
    wire fifo_pop  = pop_cmd && !fifo_empty;

    posit_mac_f_mo #(
        .LANES (LANES)
    ) u_core (
        .clk       (aclk),
        .rst_n     (rst_n_core),
        .in_valid  (core_in_valid),
        .in_ready  (core_in_ready),
        .a         (pend_a_q),
        .b         (pend_b_q),
        .c         (pend_c_q),
        .cfg_n     (pending_q ? pend_cfg_n_q : reg_cfg_n_q),
        .out_valid (core_out_valid),
        .out_ready (core_out_ready),
        .d         (core_d),
        .flags     (core_flags)
    );

    // Status word assembly (zero-padded bits[31:13] and bit[7])
    logic [31:0] status_word;
    always_comb begin
        status_word                      = 32'h0;
        status_word[0]                   = pending_q;
        status_word[1]                   = core_in_ready;
        status_word[2]                   = fifo_empty;
        status_word[3]                   = fifo_full;
        status_word[4]                   = push_err_q;
        status_word[5]                   = pop_err_q;
        status_word[6]                   = soft_rst_active;
        status_word[8 + FIFO_AW : 8]     = fifo_cnt_q;
    end

    wire [36:0] fifo_head = fifo_empty ? 37'h0 : fifo_mem[fifo_rd_ptr_q];

    // LED indicators
    assign led[0] = hb_cnt_q[26];
    assign led[1] = !fifo_empty;
    assign led[2] = push_err_q | pop_err_q;
    assign led[3] = soft_rst_active;

    // Helper function for byte-strobe masked register updates
    function automatic logic [31:0] apply_wstrb(
        input logic [31:0] cur_val,
        input logic [31:0] new_val,
        input logic [3:0]  strb
    );
        logic [31:0] res;
        res = cur_val;
        if (strb[0]) res[7:0]   = new_val[7:0];
        if (strb[1]) res[15:8]  = new_val[15:8];
        if (strb[2]) res[23:16] = new_val[23:16];
        if (strb[3]) res[31:24] = new_val[31:24];
        return res;
    endfunction

    // Sequential AXI channels, registers, FIFO, and latency tracking
    always_ff @(posedge aclk or negedge aresetn) begin
        if (!aresetn) begin
            aw_seen_q      <= 1'b0;
            w_seen_q       <= 1'b0;
            awaddr_q       <= 6'h0;
            wdata_q        <= 32'h0;
            wstrb_q        <= 4'h0;
            s_axi_bvalid   <= 1'b0;
            s_axi_rvalid   <= 1'b0;
            s_axi_rdata    <= 32'h0;

            reg_a_q        <= 32'h0;
            reg_b_q        <= 32'h0;
            reg_c_q        <= 32'h0;
            reg_cfg_n_q    <= 4'd12;

            pending_q      <= 1'b0;
            pend_a_q       <= 32'h0;
            pend_b_q       <= 32'h0;
            pend_c_q       <= 32'h0;
            pend_cfg_n_q   <= 4'd12;

            push_err_q     <= 1'b0;
            pop_err_q      <= 1'b0;
            soft_rst_cnt_q <= 5'd0;

            fifo_wr_ptr_q  <= '0;
            fifo_rd_ptr_q  <= '0;
            fifo_cnt_q     <= '0;

            cnt_in_q       <= 32'h0;
            cnt_out_q      <= 32'h0;
            lat_last_q     <= 32'h0;
            cyc_cnt_q      <= 32'h0;
            ts_wr_ptr_q    <= '0;
            ts_rd_ptr_q    <= '0;
            hb_cnt_q       <= 27'h0;
        end else begin
            hb_cnt_q <= hb_cnt_q + 27'd1;

            // AXI4-Lite write address/data capture and response
            if (s_axi_bvalid && s_axi_bready) begin
                s_axi_bvalid <= 1'b0;
            end else if (wr_fire) begin
                s_axi_bvalid <= 1'b1;
                aw_seen_q    <= 1'b0;
                w_seen_q     <= 1'b0;
            end else begin
                if (aw_hs) begin
                    aw_seen_q <= 1'b1;
                    awaddr_q  <= s_axi_awaddr;
                end
                if (w_hs) begin
                    w_seen_q <= 1'b1;
                    wdata_q  <= s_axi_wdata;
                    wstrb_q  <= s_axi_wstrb;
                end
            end

            // AXI4-Lite read channel
            if (s_axi_rvalid && s_axi_rready) begin
                s_axi_rvalid <= 1'b0;
            end else if (s_axi_arvalid && s_axi_arready) begin
                s_axi_rvalid <= 1'b1;
                unique case (s_axi_araddr)
                    REG_ID:        s_axi_rdata <= IP_ID;
                    REG_STATUS:    s_axi_rdata <= status_word;
                    REG_A:         s_axi_rdata <= reg_a_q;
                    REG_B:         s_axi_rdata <= reg_b_q;
                    REG_C:         s_axi_rdata <= reg_c_q;
                    REG_CFG_N:     s_axi_rdata <= {28'h0, reg_cfg_n_q};
                    REG_RES_D:     s_axi_rdata <= fifo_head[31:0];
                    REG_RES_FLAGS: s_axi_rdata <= {27'h0, fifo_head[36:32]};
                    REG_CNT_IN:    s_axi_rdata <= cnt_in_q;
                    REG_CNT_OUT:   s_axi_rdata <= cnt_out_q;
                    REG_LAT_LAST:  s_axi_rdata <= lat_last_q;
                    default:       s_axi_rdata <= 32'h0;
                endcase
            end

            // Operand/config writes
            if (wr_fire) begin
                case (wr_addr)
                    REG_A:     reg_a_q     <= apply_wstrb(reg_a_q, wr_data, wr_strb);
                    REG_B:     reg_b_q     <= apply_wstrb(reg_b_q, wr_data, wr_strb);
                    REG_C:     reg_c_q     <= apply_wstrb(reg_c_q, wr_data, wr_strb);
                    REG_CFG_N: if (wr_strb[0]) reg_cfg_n_q <= wr_data[3:0];
                    default: ;
                endcase
            end

            // Soft reset vs normal datapath/control operation
            if (soft_rst_cmd) begin
                soft_rst_cnt_q <= 5'd16;
                pending_q      <= 1'b0;
                push_err_q     <= 1'b0;
                pop_err_q      <= 1'b0;
                fifo_wr_ptr_q  <= '0;
                fifo_rd_ptr_q  <= '0;
                fifo_cnt_q     <= '0;
                cnt_in_q       <= 32'h0;
                cnt_out_q      <= 32'h0;
                lat_last_q     <= 32'h0;
                cyc_cnt_q      <= 32'h0;
                ts_wr_ptr_q    <= '0;
                ts_rd_ptr_q    <= '0;
            end else begin
                if (soft_rst_active) begin
                    soft_rst_cnt_q <= soft_rst_cnt_q - 5'd1;
                end else begin
                    cyc_cnt_q <= cyc_cnt_q + 32'd1;
                end

                // Pending handshake and PUSH handling
                if (push_cmd && pending_q && !core_in_fire) begin
                    push_err_q <= 1'b1;
                end else if (push_cmd && !soft_rst_active) begin
                    pending_q    <= 1'b1;
                    pend_a_q     <= reg_a_q;
                    pend_b_q     <= reg_b_q;
                    pend_c_q     <= reg_c_q;
                    pend_cfg_n_q <= reg_cfg_n_q;
                end else if (core_in_fire) begin
                    pending_q <= 1'b0;
                end

                // POP error sticky flag
                if (pop_cmd && fifo_empty) begin
                    pop_err_q <= 1'b1;
                end

                // FIFO push/pop and count
                if (fifo_push) begin
                    fifo_wr_ptr_q <= fifo_wr_ptr_q + {{(FIFO_AW-1){1'b0}}, 1'b1};
                end
                if (fifo_pop) begin
                    fifo_rd_ptr_q <= fifo_rd_ptr_q + {{(FIFO_AW-1){1'b0}}, 1'b1};
                end
                fifo_cnt_q <= fifo_cnt_q
                              + (fifo_push ? {{FIFO_AW{1'b0}}, 1'b1} : '0)
                              - (fifo_pop  ? {{FIFO_AW{1'b0}}, 1'b1} : '0);

                // Input/output counters and timestamp tracking
                if (core_in_fire) begin
                    ts_wr_ptr_q <= ts_wr_ptr_q + 5'd1;
                end
                if (core_out_fire) begin
                    ts_rd_ptr_q <= ts_rd_ptr_q + 5'd1;
                end

                if (clr_cnt_cmd) begin
                    cnt_in_q   <= 32'h0;
                    cnt_out_q  <= 32'h0;
                    lat_last_q <= 32'h0;
                end else begin
                    if (core_in_fire)  cnt_in_q  <= cnt_in_q + 32'd1;
                    if (core_out_fire) begin
                        cnt_out_q  <= cnt_out_q + 32'd1;
                        lat_last_q <= cyc_cnt_q - ts_mem[ts_rd_ptr_q];
                    end
                end
            end
        end
    end

    // Synchronous RAM writes (no async reset sensitivity for clean BRAM/LUTRAM inference)
    always_ff @(posedge aclk) begin
        if (aresetn && !soft_rst_cmd) begin
            if (fifo_push) begin
                fifo_mem[fifo_wr_ptr_q] <= {core_flags, core_d};
            end
            if (core_in_fire) begin
                ts_mem[ts_wr_ptr_q] <= cyc_cnt_q;
            end
        end
    end

endmodule
