# Tổng hợp Plan 10 M1 — Fmax toàn thiết kế (`io_mode=A`, ngân sách 2,5 / 0,5 ns)

- Ngày tạo: 2026-11-22 19:46:31
- Hợp đồng đo: Artix-7 `xc7a35tcpg236-1`, OOC, `-max_dsp 0 -max_bram 0`, `set_input_delay 2.500`, `set_output_delay 0.500/0.000`, `clock_uncertainty 0.100`, điều kiện đạt toàn TK = `WNS_all ≥ 0`, `WNS_R2R ≥ 0`, `WHS ≥ 0`.
- **Kết luận M1 (`mo4`):** **Fmax toàn TK của `mo4` ≥ 142.9 MHz (7.0 ns), đạt 8/8 chiến lược**.

## 1. Bảng công bố Fmax toàn thiết kế (`M1-C`, đặt cạnh MAC-F gốc)

| Thiết kế | Chu kỳ công bố (ns) | Fmax toàn TK (MHz) | Độ ổn định G2 / Cấu hình | WNS toàn TK (ns) [min / median / max] | Ghi chú đơn điệu |
|---|---:|---:|---|---|---|
| MAC-F (`posit_mac_f`) | 7.000 | **142.9** | Default/Default, io_mode=A | +0.045 | Mốc tham chiếu |
| `mo1` (`LANES=1`, G3) | 6.800 | **147.1** | Default/Default (G3) | +0.018 | đơn điệu |
| `mo2` (`LANES=2`, G3) | 7.000 | **142.9** | Default/Default (G3) | +0.240 | đơn điệu |
| `mo4` (`LANES=4`, G1+G2) | 7.000 | **142.9** | 8/8 chiến lược `PLACE_SET` (đảm bảo: 142.9 MHz (7.0 ns, 8/8)) | +0.026 / +0.031 / +0.248 | G1 P*=7.000 ns (đơn điệu) |

## 2. Thống kê G2 trên `mo4` (`PLACE_SET × route_for_place × po0`)

| Chu kỳ (ns) | Fmax (MHz) | Đạt / Tổng | WNS toàn TK min (ns) | Median (ns) | Max (ns) |
|---:|---:|---:|---:|---:|---:|
| 7.000 | 142.86 | 8/8 | +0.026 | +0.031 | +0.248 |
| 7.200 | 138.89 | 8/8 | +0.103 | +0.190 | +0.423 |

## 3. Phân tích đường găng toàn thiết kế trên G2 (`M1-D`)

| Loại đường găng | Số lượt G2 | Cặp `start -> end` tiêu biểu |
|---|---:|---|
| `in→out` | 0 | — |
| `in→reg` | 0 | — |
| `reg→out` | 16 | `u_dut/u_wrapper/g_lane[3].u_core/busy_q_reg_rep/C` → `in_ready` (8×), `u_dut/u_wrapper/g_lane[2].u_core/busy_q_reg_rep/C` → `in_ready` (3×), `u_dut/u_wrapper/g_multi.wr_ptr_q_reg[1]/C` → `in_ready` (3×), `u_dut/u_wrapper/g_lane[1].u_core/busy_q_reg_rep/C` → `in_ready` (1×) |
| `reg→reg` | 0 | — |

## 4. Bảng chi tiết toàn bộ các lượt G0 / G1 / G2 / G3

| Nhóm | Lõi | Chu kỳ (ns) | Place | Route | LUT | FF | WNS toàn TK | WNS R2R | WHS min | Pass toàn TK | Loại | Đường găng toàn TK (`start -> end`) |
|---|---|---:|---|---|---:|---:|---:|---:|---:|:---:|:---:|---|
| G0 | `mo4` | 5.000 | Default | Explore | 1695 | 1648 | -1.912 | +0.070 | +0.032 | FAIL | `reg→out` | `u_dut/u_wrapper/g_lane[2].u_core/busy_q_reg_rep/C` → `in_ready` |
| G1 | `mo4` | 6.000 | Default | Default | 1672 | 1648 | -0.791 | +0.780 | +0.032 | FAIL | `reg→out` | `u_dut/u_wrapper/g_lane[3].u_core/busy_q_reg_rep/C` → `in_ready` |
| G1 | `mo4` | 6.200 | Default | Default | 1669 | 1648 | -0.793 | +1.009 | +0.040 | FAIL | `reg→out` | `u_dut/u_wrapper/g_lane[2].u_core/busy_q_reg_rep/C` → `in_ready` |
| G1 | `mo4` | 6.400 | Default | Default | 1670 | 1648 | -0.404 | +1.434 | +0.032 | FAIL | `reg→out` | `u_dut/u_wrapper/g_lane[3].u_core/busy_q_reg_rep/C` → `in_ready` |
| G1 | `mo4` | 6.600 | Default | Default | 1672 | 1648 | -0.360 | +1.433 | +0.040 | FAIL | `reg→out` | `u_dut/u_wrapper/g_multi.wr_ptr_q_reg[1]/C` → `in_ready` |
| G1 | `mo4` | 6.800 | Default | Default | 1670 | 1648 | -0.049 | +1.624 | +0.040 | FAIL | `reg→out` | `u_dut/u_wrapper/g_lane[3].u_core/busy_q_reg_rep/C` → `in_ready` |
| G1 | `mo4` | 7.000 | Default | Default | 1670 | 1648 | +0.028 | +1.534 | +0.040 | PASS | `reg→out` | `u_dut/u_wrapper/g_lane[1].u_core/busy_q_reg_rep/C` → `in_ready` |
| G1 | `mo4` | 7.200 | Default | Default | 1669 | 1648 | +0.113 | +2.102 | +0.040 | PASS | `reg→out` | `u_dut/u_wrapper/g_multi.wr_ptr_q_reg[1]/C` → `in_ready` |
| G1 | `mo4` | 7.400 | Default | Default | 1666 | 1648 | +0.007 | +2.033 | +0.038 | PASS | `reg→out` | `u_dut/u_wrapper/g_lane[1].u_core/busy_q_reg_rep/C` → `in_ready` |
| G1 | `mo4` | 7.600 | Default | Default | 1665 | 1648 | +0.469 | +2.302 | +0.032 | PASS | `reg→out` | `u_dut/u_wrapper/g_lane[3].u_core/busy_q_reg_rep/C` → `in_ready` |
| G2 | `mo4` | 7.000 | Default | Explore | 1670 | 1648 | +0.028 | +1.534 | +0.040 | PASS | `reg→out` | `u_dut/u_wrapper/g_lane[1].u_core/busy_q_reg_rep/C` → `in_ready` |
| G2 | `mo4` | 7.000 | Explore | Explore | 1670 | 1648 | +0.029 | +1.380 | +0.040 | PASS | `reg→out` | `u_dut/u_wrapper/g_lane[3].u_core/busy_q_reg_rep/C` → `in_ready` |
| G2 | `mo4` | 7.000 | ExtraNetDelay_high | Explore | 1670 | 1648 | +0.030 | +1.040 | +0.032 | PASS | `reg→out` | `u_dut/u_wrapper/g_lane[3].u_core/busy_q_reg_rep/C` → `in_ready` |
| G2 | `mo4` | 7.000 | ExtraNetDelay_low | Explore | 1669 | 1648 | +0.229 | +1.469 | +0.038 | PASS | `reg→out` | `u_dut/u_wrapper/g_lane[2].u_core/busy_q_reg_rep/C` → `in_ready` |
| G2 | `mo4` | 7.000 | ExtraPostPlacementOpt | Explore | 1670 | 1648 | +0.032 | +1.531 | +0.040 | PASS | `reg→out` | `u_dut/u_wrapper/g_lane[3].u_core/busy_q_reg_rep/C` → `in_ready` |
| G2 | `mo4` | 7.000 | ExtraTimingOpt | NoTimingRelaxation | 1671 | 1648 | +0.085 | +1.661 | +0.032 | PASS | `reg→out` | `u_dut/u_wrapper/g_lane[3].u_core/busy_q_reg_rep/C` → `in_ready` |
| G2 | `mo4` | 7.000 | AltSpreadLogic_high | Explore | 1671 | 1648 | +0.248 | +1.484 | +0.032 | PASS | `reg→out` | `u_dut/u_wrapper/g_lane[3].u_core/busy_q_reg_rep/C` → `in_ready` |
| G2 | `mo4` | 7.000 | AltSpreadLogic_medium | Explore | 1668 | 1648 | +0.026 | +1.683 | +0.034 | PASS | `reg→out` | `u_dut/u_wrapper/g_lane[3].u_core/busy_q_reg_rep/C` → `in_ready` |
| G2 | `mo4` | 7.200 | Default | Explore | 1669 | 1648 | +0.113 | +2.102 | +0.040 | PASS | `reg→out` | `u_dut/u_wrapper/g_multi.wr_ptr_q_reg[1]/C` → `in_ready` |
| G2 | `mo4` | 7.200 | Explore | Explore | 1669 | 1648 | +0.170 | +1.948 | +0.040 | PASS | `reg→out` | `u_dut/u_wrapper/g_multi.wr_ptr_q_reg[1]/C` → `in_ready` |
| G2 | `mo4` | 7.200 | ExtraNetDelay_high | Explore | 1667 | 1648 | +0.103 | +1.943 | +0.032 | PASS | `reg→out` | `u_dut/u_wrapper/g_multi.wr_ptr_q_reg[0]/C` → `in_ready` |
| G2 | `mo4` | 7.200 | ExtraNetDelay_low | Explore | 1668 | 1648 | +0.387 | +1.929 | +0.040 | PASS | `reg→out` | `u_dut/u_wrapper/g_lane[3].u_core/busy_q_reg_rep/C` → `in_ready` |
| G2 | `mo4` | 7.200 | ExtraPostPlacementOpt | Explore | 1669 | 1648 | +0.120 | +1.948 | +0.040 | PASS | `reg→out` | `u_dut/u_wrapper/g_multi.wr_ptr_q_reg[1]/C` → `in_ready` |
| G2 | `mo4` | 7.200 | ExtraTimingOpt | NoTimingRelaxation | 1669 | 1648 | +0.212 | +1.987 | +0.032 | PASS | `reg→out` | `u_dut/u_wrapper/g_lane[3].u_core/busy_q_reg_rep/C` → `in_ready` |
| G2 | `mo4` | 7.200 | AltSpreadLogic_high | Explore | 1669 | 1648 | +0.209 | +2.078 | +0.032 | PASS | `reg→out` | `u_dut/u_wrapper/g_lane[2].u_core/busy_q_reg_rep/C` → `in_ready` |
| G2 | `mo4` | 7.200 | AltSpreadLogic_medium | Explore | 1670 | 1648 | +0.423 | +1.964 | +0.032 | PASS | `reg→out` | `u_dut/u_wrapper/g_lane[2].u_core/busy_q_reg_rep/C` → `in_ready` |
| G3 | `mo1` | 6.000 | Default | Default | 1275 | 1164 | -0.534 | +0.783 | +0.030 | FAIL | `reg→out` | `u_dut/u_wrapper/g_lane[0].u_core/busy_q_reg_rep__0/C` → `in_ready` |
| G3 | `mo1` | 6.200 | Default | Default | 1272 | 1164 | -0.475 | +0.945 | +0.047 | FAIL | `reg→out` | `u_dut/u_wrapper/ops_valid_q_reg_rep/C` → `in_ready` |
| G3 | `mo1` | 6.400 | Default | Default | 1272 | 1164 | -0.306 | +1.177 | +0.030 | FAIL | `reg→out` | `u_dut/u_wrapper/u_a/p2_valid_q_reg/C` → `in_ready` |
| G3 | `mo1` | 6.600 | Default | Default | 1272 | 1164 | -0.387 | +1.338 | +0.040 | FAIL | `reg→out` | `u_dut/u_wrapper/ops_valid_q_reg_rep/C` → `in_ready` |
| G3 | `mo1` | 6.800 | Default | Default | 1271 | 1164 | +0.018 | +1.511 | +0.043 | PASS | `reg→out` | `u_dut/u_wrapper/ops_valid_q_reg_rep/C` → `in_ready` |
| G3 | `mo1` | 7.000 | Default | Default | 1271 | 1164 | +0.127 | +1.516 | +0.054 | PASS | `reg→out` | `u_dut/u_wrapper/ops_valid_q_reg_rep/C` → `in_ready` |
| G3 | `mo1` | 7.200 | Default | Default | 1271 | 1164 | +0.382 | +1.857 | +0.041 | PASS | `reg→out` | `u_dut/u_wrapper/ops_valid_q_reg_rep/C` → `in_ready` |
| G3 | `mo1` | 7.400 | Default | Default | 1270 | 1164 | +0.220 | +2.003 | +0.041 | PASS | `reg→out` | `u_dut/u_wrapper/ops_valid_q_reg_rep/C` → `in_ready` |
| G3 | `mo1` | 7.600 | Default | Default | 1269 | 1164 | +0.590 | +2.118 | +0.023 | PASS | `reg→out` | `u_dut/u_wrapper/ops_valid_q_reg_rep/C` → `in_ready` |
| G3 | `mo2` | 6.000 | Default | Default | 1438 | 1329 | -0.893 | +0.661 | +0.036 | FAIL | `reg→out` | `u_dut/u_wrapper/g_multi.wr_ptr_q_reg[0]/C` → `in_ready` |
| G3 | `mo2` | 6.200 | Default | Default | 1436 | 1329 | -0.361 | +0.812 | +0.032 | FAIL | `reg→out` | `u_dut/u_wrapper/g_lane[1].u_core/busy_q_reg_rep/C` → `in_ready` |
| G3 | `mo2` | 6.400 | Default | Default | 1436 | 1329 | -0.113 | +1.205 | +0.040 | FAIL | `reg→out` | `u_dut/u_wrapper/g_lane[1].u_core/busy_q_reg_rep/C` → `in_ready` |
| G3 | `mo2` | 6.600 | Default | Default | 1433 | 1329 | -0.278 | +1.412 | +0.040 | FAIL | `reg→out` | `u_dut/u_wrapper/g_lane[1].u_core/busy_q_reg_rep/C` → `in_ready` |
| G3 | `mo2` | 6.800 | Default | Default | 1433 | 1329 | -0.037 | +1.618 | +0.032 | FAIL | `reg→out` | `u_dut/u_wrapper/g_lane[1].u_core/busy_q_reg_rep/C` → `in_ready` |
| G3 | `mo2` | 7.000 | Default | Default | 1434 | 1329 | +0.240 | +1.806 | +0.037 | PASS | `reg→out` | `u_dut/u_wrapper/g_lane[1].u_core/busy_q_reg_rep/C` → `in_ready` |
| G3 | `mo2` | 7.200 | Default | Default | 1435 | 1329 | +0.521 | +2.075 | +0.034 | PASS | `reg→out` | `u_dut/u_wrapper/meta_sync2_reg/C` → `in_ready` |
| G3 | `mo2` | 7.400 | Default | Default | 1430 | 1329 | +0.494 | +2.114 | +0.032 | PASS | `reg→out` | `u_dut/u_wrapper/g_lane[1].u_core/busy_q_reg_rep/C` → `in_ready` |
| G3 | `mo2` | 7.600 | Default | Default | 1431 | 1329 | +0.845 | +2.306 | +0.029 | PASS | `reg→out` | `u_dut/u_wrapper/g_lane[1].u_core/busy_q_reg_rep/C` → `in_ready` |

## 5. Kết quả Test Cases M1

| ID | Kiểm tra | Trạng thái | Chi tiết |
|---|---|:---:|---|
| M1-A | Runner G0/G1 (không 5 ns trong G1, G0 khớp signoff) | **PASS** | G1 has 5.0ns=False; G0 signoff check: LUT=1695/1695, FF=1648/1648, DSP=0, BRAM=0, WNS_R2R=+0.070 (ref +0.070) |
| M1-B | Route sạch & đúng IO/clock contract | **PASS** | Tất cả 44/44 lượt đạt DSP=0, BRAM=0, unrouted=0, DRC=0, đúng clock/IO contract |
| M1-C | Quy tắc công bố M1 (P*, k/8, so sánh MAC-F) | **PASS** | Fmax toàn TK của `mo4` ≥ 142.9 MHz (7.0 ns), đạt 8/8 chiến lược |
| M1-D | Đường găng toàn TK trên G2 | **PASS** | in→out=0, in→reg=0, reg→out=16, reg→reg=0 (total=16) |
| TC-0 | Cổng nguồn (SHA-256) | **PASS** | SHA khớp 100% |
