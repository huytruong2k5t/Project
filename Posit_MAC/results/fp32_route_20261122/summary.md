# Kết quả Route Thật IP Xilinx FP32 ở Chu Kỳ Đích (`2026-11-22`)

- **Script:** [`syn/route_fp32_once.tcl`](../../syn/route_fp32_once.tcl)
- **Thiết bị & hợp đồng đo:** `xc7a35tcpg236-1`, Vivado `2026.1`, `synth_design -mode out_of_context -flatten_hierarchy rebuilt -max_bram 0` (thêm `-max_dsp 0` chỉ cho `fp32_nodsp`), `opt_design`, `place_design -directive Default`, `route_design -directive Explore`, không `phys_opt_design`, ràng buộc `io_mode A`.
- **Tiêu chí đạt R2R:** `WNS_R2R >= 0`, `WHS_R2R >= 0`, `WHS_all >= 0`, `0` net chưa route, `0` lỗi DRC, `BRAM = 0`, `DSP = 4 / 2 / 0`. `WNS_all` được ghi nhận thêm nhưng không dùng làm tiêu chí (giống `classify_pass_r2r`).

## Bảng tổng hợp 3 biến thể tại chu kỳ đích đạt R2R

| biến thể | P (ns) | F_max (MHz) | LUT | FF | DSP | WNS_R2R | WHS | WNS_all | critical path R2R | các lượt trượt (nếu có) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| `fp32_full` | 5.600 | 178.571 (178.6) | 766 | 1318 | 4 | +1.204 | +0.030 | +0.269 | `u_ip/U0/i_synth/i_nd_to_rdy/opt_has_pipe.i_pipe[19].pipe_reg[19][0]/C` → `u_ip/U0/i_synth/FMA_OP.OP/addsub/add/OP/RESULT_REG.NORMAL.mant_op_reg[15]/R` (levels = 2, datapath = 3.482 ns) | Không có |
| `fp32_med` | 5.300 | 188.679 (188.7) | 779 | 1285 | 2 | +1.234 | +0.022 | -0.007 | `u_ip/U0/i_synth/i_nd_to_rdy/opt_has_pipe.i_pipe[16].pipe_reg[16][0]/C` → `u_ip/U0/i_synth/FMA_OP.OP/mul/MULT/gDSP.gDSP_only.iDSP/use_prim.appDSP[0].bppDSP[0].use_dsp.use_dsp48e1.iDSP48E1/CEB2` (levels = 1, datapath = 3.479 ns) | Không có |
| `fp32_nodsp` | 5.200 | 192.308 (192.3) | 993 | 1520 | 0 | +0.859 | +0.021 | -0.126 | `u_add/U0/i_synth/need_combiner.use_2to1.skid_buffer_combiner/gen_has_z_tready.reg1_a_ready_reg/C` → `u_mul/U0/i_synth/MULT.OP/i_non_prim.MULT/QQ_VARIANT.MULT/MANT_MULT/logic_multiplier.m1/ppg[1].nt.ppi/f/YES_REG.l[5].reg.s.f/R` (levels = 2, datapath = 3.517 ns) | Không có |

> **Lưu ý về `WNS_all` và `WHS`:**
> - Ở cả 3 lượt đích, `WHS_R2R` và `WHS_all` trùng nhau (`+0.030` / `+0.022` / `+0.021 ns`), đều `>= 0`.
> - `WNS_all` của `fp32_med` (`-0.007 ns`) và `fp32_nodsp` (`-0.126 ns`) đều rơi vào đường `reg -> out` trên cổng `in_ready` (`reg1_a_ready_reg/C -> in_ready`, qua cổng `a_rdy & b_rdy & c_rdy` với `set_output_delay 0.500`), không phải đường reg-to-reg.
> - Vì cả 3 biến thể đều **đạt tiêu chí R2R ngay ở chu kỳ đích ban đầu** (`5.600`, `5.300`, `5.200 ns`), không cần chạy thêm lượt lùi `+0.2 ns` theo Bước 3.

## Đối chiếu với ước lượng cũ (từ lượt 10 ns)

| Biến thể | Ước lượng cũ @ 10 ns (`MHz`) | Route thật đạt R2R (`MHz` @ `P`) | Chênh lệch | LUT/FF/DSP (10 ns cũ → P đích mới) |
|---|---:|---:|---:|---|
| `fp32_full` | 179.9 (180) | 178.6 @ 5.600 ns | -1.3 MHz (-0.7%) | 765 / 1318 / 4 → 766 / 1318 / 4 |
| `fp32_med` | 190.9 (191) | 188.7 @ 5.300 ns | -2.2 MHz (-1.2%) | 777 / 1285 / 2 → 779 / 1285 / 2 |
| `fp32_nodsp` | 195.3 (195) | 192.3 @ 5.200 ns | -3.0 MHz (-1.5%) | 993 / 1520 / 0 → 993 / 1520 / 0 |

## Kết quả kiểm tra Test Cases (`TC-1` – `TC-4`)

| TC | Lượt kiểm | Kết quả | Chi tiết đo trực tiếp |
|---|---|---|---|
| **TC-1** | [`fp32_full_10p000`](fp32_full_10p000/) | **PASS** | `LUT = 765`, `FF = 1318`, `DSP = 4`, `BRAM = 0`; `REG2REG_CLK_SETUP = 4.440 ns` (khớp `4.440 ± 0.01 ns` với độ lệch `0.000 ns`); `ALL_SETUP = 4.145 ns` (khớp `4.145 ns`); `0` unrouted nets, `0` DRC errors. |
| **TC-2** | Cả 4 lượt (`10.000`, `5.600`, `5.300`, `5.200`) | **PASS** | `constraints_used.xdc` mỗi lượt đúng mẫu `io_mode A` với `-period P`; `report_clocks` và `Clock Summary` trong `route_timing.rpt` có đúng 1 clock `clk` với chu kỳ `10.000 / 5.600 / 5.300 / 5.200 ns`, `0` endpoint không ràng buộc. |
| **TC-3** | Cả 4 lượt | **PASS** | `0` net lỗi / chưa route (`route_status.rpt`: `0` of routable nets with routing errors); `0` lỗi DRC (`route_drc.rpt`: chỉ có 1 Warning `CFGBVS-1` chung của OOC + 4 Advisory `AVAL-4/5` ở `fp32_full`); `BRAM = 0`; `DSP = 4 / 2 / 0`. Toàn bộ cây `results/fpga_power_and_fp32/**` giữ nguyên SHA-256 (`BASELINE_UNCHANGED=True`). |
| **TC-4** | `fp32_full_5p600`, `fp32_med_5p300`, `fp32_nodsp_5p200` | **PASS** | Đủ 6 tệp đầu ra (`constraints_used.xdc`, `route_utilization.rpt`, `route_timing.rpt`, `route_status.rpt`, `route_drc.rpt`, `route_metrics.txt`) + `vivado.log`; `route_metrics.txt` đủ 5 dòng hợp lệ không có `NA`/`EMPTY`. |
