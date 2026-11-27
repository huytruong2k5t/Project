# Tổng hợp Plan 3: PPA, Fmax R2R, Công suất & Thông lượng `posit_mac_f_mo` (Mốc 2, `LANES = 1/2/4`)

- Ngày tạo: 2026-11-20 22:08:34
- Công cụ & hợp đồng: `Vivado v2026.1`, part `xc7a35tcpg236-1`, OOC, `-max_dsp 0 -max_bram 0`, `general.maxThreads 4`, `io_mode A`
- Tiêu chí timing & công suất: **R2R** (`REG2REG_CLK_SETUP` / `REG2REG_CLK_HOLD`), công suất vectorless mặc định ở **100 MHz** trên checkpoint `10,000 ns` sau route
- Nguồn T9 (giao dịch/chu kỳ): `results/mac_f_mo_opt_20261120/summary.md`
- Nguồn tham chiếu MAC-F & Xilinx FP32: `results/fpga_power_and_fp32`

## 1. Bảng so sánh tổng hợp (Mục tiêu Plan 3 §5 bước 5)

> Công thức: `Thông lượng = f × GD/chu kỳ`; `nJ/MAC = P_dyn / (100 MHz × GD/chu kỳ)`; `LUT×ns/MAC = LUT × (1000 / f) / GD/chu kỳ`.

| Lõi | LUT | FF | DSP | Fmax R2R đã kiểm chứng | GD/chu kỳ (`n=12` / `n rnd`) | Thông lượng luồng độc lập (`M MAC/s`, `n=12` / `rnd`) | `P_dyn` @100 MHz (mW) | `nJ/MAC` (`n=12` / `rnd`) | `LUT×ns/MAC` (`n=12` / `rnd`) |
|---|---:|---:|---:|---|---|---|---|---|---|
| MAC-F gốc (mốc 6,5 ns) | 1,221 | 781 | 0 | 153.85 MHz (Plan 1 S1: 16/16 @ 6,500 ns) | 0.0554 / 0.0593 | **8.53** / 9.12 | 4.0 | 0.721 / 0.675 | 143,135 / 133,922 |
| MAC-F gốc (S4 5,8 ns) | 1,221 | 781 | 0 | 172.41 MHz (Plan 1 S4 chính thức: 8/8 @ 5,800 ns) | 0.0554 / 0.0593 | **9.56** / 10.22 | 4.0 | 0.721 / 0.675 | 127,720 / 119,500 |
| `mo1` (LANES=1) | 1,250 | 984 | 0 | 178.57 MHz (M1/M2 5.600 ns (Default/Default)) | 0.1107 / 0.1270 | **19.76** / 22.68 | 7.0 | 0.632 / 0.551 | 63,246 / 55,120 |
| `mo2` (LANES=2) | 1,398 | 1,138 | 0 | 178.57 MHz (M1/M2 5.600 ns (Default/Default)) | 0.2161 / 0.2421 | **38.60** / 43.24 | 11.0 | 0.509 / 0.454 | 36,220 / 32,331 |
| `mo4` (LANES=4) | 1,633 | 1,444 | 0 | 172.41 MHz (M1/M2 5.800 ns; M3 8/8 @ 5.800 ns) | 0.4147 / 0.4513 | **71.50** / 77.80 | 19.0 | 0.458 / 0.421 | 22,838 / 20,989 |
| Xilinx FP32 0-DSP | 993 | 1,520 | 0 | 195.27 MHz (ước lượng R2R từ WNS@10ns=+4.879 ns) | 1,0000 (II=1) | **195.27** | 22.0 | 0.220 | 5,085 |
| Xilinx FP32 FMA (med) | 777 | 1,285 | 2 | 190.88 MHz (ước lượng R2R từ WNS@10ns=+4.761 ns) | 1,0000 (II=1) | **190.88** | 21.0 | 0.210 | 4,071 |
| Xilinx FP32 FMA (full) | 765 | 1,318 | 4 | 179.86 MHz (ước lượng R2R từ WNS@10ns=+4.440 ns) | 1,0000 (II=1) | **179.86** | 25.0 | 0.250 | 4,253 |

### Nguồn từng ô trong bảng so sánh

- **MAC-F gốc (mốc 6,5 ns):** results/fpga_power_and_fp32/mac_f_* + T9 REF + Plan 1 S1.
- **MAC-F gốc (S4 5,8 ns):** results/fpga_power_and_fp32/mac_f_* + T9 REF + Plan 1 S4.
- **`mo1` (LANES=1):** M0 (1250 LUT/984 FF) + power_100mhz.rpt + T9 LANES=1 + M1/M2 5.600 ns (Default/Default).
- **`mo2` (LANES=2):** M0 (1398 LUT/1138 FF) + power_100mhz.rpt + T9 LANES=2 + M1/M2 5.600 ns (Default/Default).
- **`mo4` (LANES=4):** M0 (1633 LUT/1444 FF) + power_100mhz.rpt + T9 LANES=4 + M1/M2 5.800 ns; M3 8/8 @ 5.800 ns.
- **Xilinx FP32 0-DSP:** results/fpga_power_and_fp32/fp32_0dsp* (II=1 trên luồng độc lập).
- **Xilinx FP32 FMA (med):** results/fpga_power_and_fp32/fp32_fma_med* (II=1 trên luồng độc lập).
- **Xilinx FP32 FMA (full):** results/fpga_power_and_fp32/fp32_fma_full* (II=1 trên luồng độc lập).

## 2. Tài nguyên M0 (`10,000 ns`), Công suất 100 MHz & Phân cấp `mul_iter_core_mo` (TC-02, TC-05)

| Variant | LUT (10 ns) | FF (10 ns) | ΔLUT vs MAC-F | ΔFF vs MAC-F | DSP | BRAM | `mul_iter_core` | `P_dyn` @100 MHz (W) | Static (W) | Confidence |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|:---:|
| `mo1` | 1250 | 984 | +2.38% | +25.99% | 0 | 0 | 1 | 0.007 (7.0 mW) | 0.068 | Medium |
| `mo2` | 1398 | 1138 | +14.50% | +45.71% | 0 | 0 | 2 | 0.011 (11.0 mW) | 0.068 | Medium |
| `mo4` | 1633 | 1444 | +33.74% | +84.89% | 0 | 0 | 4 | 0.019 (19.0 mW) | 0.068 | Medium |

### Chi tiết phân cấp submodule (`u_wrapper`) ở M0 (`10,000 ns`)

#### `mo1` (`mul_iter_core_mo` instances = 1)

| Instance | Module | Total LUTs | FFs |
|---|---|---:|---:|
| `u_wrapper (tổng)` | `mac_f_mo_wrapper` | 1232 | 984 |
| `(u_wrapper)` | `mac_f_mo_wrapper` | 0 | 214 |
| `g_lane[0].u_core` | `mul_iter_core_mo` | 117 | 112 |
| `u_a` | `posit_parser_mul_mo` | 171 | 76 |
| `u_add` | `posit_add_mo` | 527 | 321 |
| `u_b` | `posit_parser_mul_mo_0` | 176 | 76 |
| `u_c` | `posit_parser_mul_mo_1` | 145 | 88 |
| `u_pack` | `posit_pack_mo` | 90 | 97 |

#### `mo2` (`mul_iter_core_mo` instances = 2)

| Instance | Module | Total LUTs | FFs |
|---|---|---:|---:|
| `u_wrapper (tổng)` | `mac_f_mo_wrapper` | 1368 | 1138 |
| `(u_wrapper)` | `mac_f_mo_wrapper` | 20 | 256 |
| `g_lane[0].u_core` | `mul_iter_core_mo` | 112 | 112 |
| `g_lane[1].u_core` | `mul_iter_core_mo_0` | 128 | 112 |
| `u_a` | `posit_parser_mul_mo` | 163 | 76 |
| `u_add` | `posit_add_mo` | 526 | 321 |
| `u_b` | `posit_parser_mul_mo_1` | 177 | 76 |
| `u_c` | `posit_parser_mul_mo_2` | 144 | 88 |
| `u_pack` | `posit_pack_mo` | 90 | 97 |

#### `mo4` (`mul_iter_core_mo` instances = 4)

| Instance | Module | Total LUTs | FFs |
|---|---|---:|---:|
| `u_wrapper (tổng)` | `mac_f_mo_wrapper` | 1633 | 1444 |
| `(u_wrapper)` | `mac_f_mo_wrapper` | 40 | 338 |
| `g_lane[0].u_core` | `mul_iter_core_mo` | 140 | 112 |
| `g_lane[1].u_core` | `mul_iter_core_mo_0` | 107 | 112 |
| `g_lane[2].u_core` | `mul_iter_core_mo_1` | 101 | 112 |
| `g_lane[3].u_core` | `mul_iter_core_mo_2` | 115 | 112 |
| `u_a` | `posit_parser_mul_mo` | 170 | 76 |
| `u_add` | `posit_add_mo` | 527 | 321 |
| `u_b` | `posit_parser_mul_mo_3` | 181 | 76 |
| `u_c` | `posit_parser_mul_mo_4` | 152 | 88 |
| `u_pack` | `posit_pack_mo` | 92 | 97 |

## 3. Quét Fmax R2R (`M1 @ 6,500 ns` & `M2` dò biên trên `Default/Default po0`)

| Nhóm | Variant | Chu kỳ (ns) | Fmax (MHz) | LUT | FF | WNS toàn TK | WNS R2R | WHS R2R | Levels | Datapath (ns) | Pass R2R | Đường găng (`start -> end`) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|:---:|---|
| M1 | `mo1` | 6.500 | 153.85 | 1262 | 984 | -0.620 | +0.676 | +0.056 | 8 | 5.613 | PASS | `u_dut/u_wrapper/merge_b_frac_q_reg[1]/C` → `u_dut/u_wrapper/u_add/s1_x_frac_q_reg[7]/D` |
| M1 | `mo2` | 6.500 | 153.85 | 1409 | 1138 | -0.439 | +0.403 | +0.030 | 6 | 5.944 | PASS | `u_dut/u_wrapper/u_add/sf_reg[10]/C` → `u_dut/u_wrapper/u_pack/p1_sticky_bit_q_reg/D` |
| M1 | `mo4` | 6.500 | 153.85 | 1649 | 1444 | -0.900 | +0.523 | +0.046 | 8 | 5.819 | PASS | `u_dut/u_wrapper/merge_b_frac_q_reg[6]/C` → `u_dut/u_wrapper/u_add/s1_x_frac_q_reg[3]/D` |
| M2 | `mo1` | 5.800 | 172.41 | 1264 | 984 | -1.012 | +0.197 | +0.039 | 7 | 5.333 | PASS | `u_dut/u_wrapper/merge_a_sf_q_reg[1]/C` → `u_dut/u_wrapper/u_add/s1_x_frac_q_reg[14]/D` |
| M2 | `mo2` | 5.800 | 172.41 | 1416 | 1138 | -1.169 | +0.127 | +0.052 | 6 | 5.643 | PASS | `u_dut/u_wrapper/merge_a_sf_q_reg[5]/C` → `u_dut/u_wrapper/u_add/s1_x_frac_q_reg[0]/D` |
| M2 | `mo4` | 5.800 | 172.41 | 1663 | 1444 | -1.663 | +0.089 | +0.039 | 5 | 5.058 | PASS | `u_dut/u_wrapper/ops_cfg_n_q_reg[3]/C` → `u_dut/u_wrapper/g_lane[0].u_core/t1_clz_reg[1]/CE` |
| M2 | `mo1` | 5.400 | 185.19 | 1274 | 984 | -1.484 | -0.183 | +0.046 | 7 | 5.455 | FAIL | `u_dut/u_wrapper/merge_a_sf_q_reg[0]/C` → `u_dut/u_wrapper/u_add/s1_y_frac_q_reg[10]/D` |
| M2 | `mo1` | 5.000 | 200.00 | 1296 | 984 | -1.766 | -0.134 | +0.048 | 7 | 4.987 | FAIL | `u_dut/u_wrapper/merge_a_frac_q_reg[10]/C` → `u_dut/u_wrapper/u_add/s1_x_frac_q_reg[24]/D` |
| M2 | `mo2` | 5.400 | 185.19 | 1439 | 1138 | -1.666 | -0.229 | +0.036 | 7 | 5.493 | FAIL | `u_dut/u_wrapper/merge_a_sf_q_reg[0]/C` → `u_dut/u_wrapper/u_add/s1_y_frac_q_reg[9]/D` |
| M2 | `mo2` | 5.000 | 200.00 | 1458 | 1138 | -2.117 | -0.446 | +0.049 | 8 | 5.346 | FAIL | `u_dut/u_wrapper/merge_b_frac_q_reg[2]/C` → `u_dut/u_wrapper/u_add/s1_x_frac_q_reg[1]/D` |
| M2 | `mo4` | 5.400 | 185.19 | 1698 | 1444 | -2.307 | -0.136 | +0.040 | 5 | 4.839 | FAIL | `u_dut/u_wrapper/ops_cfg_n_q_reg[1]/C` → `u_dut/u_wrapper/g_lane[0].u_core/sf_o_reg[1]/R` |
| M2 | `mo4` | 5.000 | 200.00 | 1715 | 1444 | -2.750 | -0.447 | +0.015 | 5 | 5.093 | FAIL | `u_dut/u_wrapper/merge_b_sf_q_reg[10]/C` → `u_dut/u_wrapper/u_add/s1_y_frac_q_reg[3]/D` |
| M2 | `mo1` | 5.600 | 178.57 | 1274 | 984 | -1.535 | +0.052 | +0.030 | 6 | 5.273 | PASS | `u_dut/u_wrapper/u_add/sf_reg[10]/C` → `u_dut/u_wrapper/u_pack/p1_sticky_bit_q_reg/D` |
| M2 | `mo2` | 5.600 | 178.57 | 1422 | 1138 | -1.411 | +0.097 | +0.040 | 6 | 5.341 | PASS | `u_dut/u_wrapper/u_add/sf_reg[10]/C` → `u_dut/u_wrapper/u_pack/p1_sticky_bit_q_reg/D` |
| M2 | `mo4` | 5.600 | 178.57 | 1677 | 1444 | -1.855 | -0.068 | +0.036 | 8 | 5.585 | FAIL | `u_dut/u_wrapper/merge_b_frac_q_reg[6]/C` → `u_dut/u_wrapper/u_add/s1_x_frac_q_reg[2]/D` |

## 4. Độ ổn định đa chiến lược M3 của `mo4` tại `5.800 ns` (`172.41 MHz`)

| `physopt` | Đạt / Tổng | Tỉ lệ đạt | WNS R2R Min (ns) | Median (ns) | Max (ns) | Std mẫu (ns) | ΔLUT TB vs po0 | ΔFF TB vs po0 |
|:---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 4/4 | 100.0% | +0.056 | +0.179 | +0.232 | 0.082 | — | — |
| 1 | 4/4 | 100.0% | +0.122 | +0.152 | +0.228 | 0.049 | +2.2 | +1.5 |
| Tổng (0+1) | 8/8 | 100.0% | +0.056 | +0.157 | +0.232 | 0.062 | — | — |

| Place | Route | `po` | LUT | FF | WNS R2R | WHS R2R | Levels | Datapath (ns) | Pass R2R | Đường găng (`start -> end`) |
|---|---|---:|---:|---:|---:|---:|---:|---:|:---:|---|
| Explore | Explore | 0 | 1666 | 1444 | +0.056 | +0.040 | 2 | 4.797 | PASS | `u_dut/u_wrapper/u_pack/meta_sync2_reg/C` → `u_dut/u_wrapper/u_add/frac_hi_q_reg[0]/R` |
| ExtraNetDelay_high | Explore | 0 | 1672 | 1444 | +0.138 | +0.032 | 5 | 5.261 | PASS | `u_dut/u_wrapper/ops_cfg_n_q_reg[3]/C` → `u_dut/u_wrapper/g_lane[0].u_core/fx_q_reg[1]/CE` |
| ExtraPostPlacementOpt | Explore | 0 | 1664 | 1444 | +0.220 | +0.040 | 4 | 5.289 | PASS | `u_dut/u_wrapper/u_add/sf_reg[10]/C` → `u_dut/u_wrapper/u_pack/p1_mag_trunc_q_reg[11]/D` |
| AltSpreadLogic_medium | Explore | 0 | 1674 | 1444 | +0.232 | +0.036 | 6 | 5.428 | PASS | `u_dut/u_wrapper/merge_b_sf_q_reg[6]/C` → `u_dut/u_wrapper/u_add/s1_y_frac_q_reg[8]/D` |
| Explore | Explore | 1 | 1668 | 1445 | +0.129 | +0.039 | 5 | 5.023 | PASS | `u_dut/u_wrapper/ops_cfg_n_q_reg[0]/C` → `u_dut/u_wrapper/u_c/p2_frac_lo_q_reg[10]/CE` |
| ExtraNetDelay_high | Explore | 1 | 1673 | 1445 | +0.122 | +0.032 | 3 | 5.159 | PASS | `u_dut/u_wrapper/g_lane[3].u_core/fx_q_reg[5]/C` → `u_dut/u_wrapper/g_lane[3].u_core/fx_q_reg[0]/D` |
| ExtraPostPlacementOpt | Explore | 1 | 1667 | 1445 | +0.175 | +0.040 | 6 | 5.417 | PASS | `u_dut/u_wrapper/u_add/sf_reg[10]/C` → `u_dut/u_wrapper/u_pack/p1_sticky_bit_q_reg/D` |
| AltSpreadLogic_medium | Explore | 1 | 1677 | 1447 | +0.228 | +0.036 | 8 | 5.437 | PASS | `u_dut/u_wrapper/merge_a_frac_q_reg[6]/C` → `u_dut/u_wrapper/u_add/s1_y_frac_q_reg[7]/D` |

## 5. Kết quả kiểm tra Test Cases (`TC-01`..`TC-07`)

| ID | Kiểm tra | Trạng thái | Chi tiết |
|---|---|:---:|---|
| TC-01 | Không hỏng variant cũ | **PASS** | LUT=1225/1225, FF=781/781, WNS_R2R=+0.632 (ref +0.632) |
| TC-02 | Ánh xạ LANES đúng | **PASS** | Đếm instance mul_iter_core* trong M0: mo1=1/1, mo2=2/2, mo4=4/4 |
| TC-03 | 0 DSP, 0 BRAM, route sạch | **PASS** | Tất cả 27 lượt đạt DSP=0, BRAM=0, 0 net chưa route, 0 lỗi DRC |
| TC-04 | Hold | **PASS** | Mọi 27 lượt có WHS R2R >= 0 và WHS toàn TK >= 0 (min WHS R2R=+0.015 ns) |
| TC-05 | mo1 ≈ MAC-F (mục tiêu ≤ +15%) | **FAIL** | mo1=1250 LUT (+2.38% vs 1.221), 984 FF (+25.99% vs 781) |
| TC-06 | Thông lượng mo4 tăng thật (≥ 2,5× MAC-F) | **PASS** | mo4 n=12=71.50 M MAC/s: 8.38× vs mốc 6,5 ns (8.53), 7.48× vs S4 5,8 ns (9.56); rnd=77.80 (7.61×) |
| TC-07 | Bằng chứng & manifest | **PASS** | source_sha256 khớp (49 file), manifest khớp 100% (549 file), đủ 3 power/util_hier report |

## 6. Phân tích TC-05 & TC-06 (theo §6)

- **TC-05 (`mo1` vs MAC-F 10 ns):** LUT tăng rất ít **`+2.38%`** (1.250 vs 1.221, chỉ +29 LUT), nhưng FF tăng **`+25.99%`** (984 vs 781, +203 FF — vượt ngưỡng mục tiêu +15% khoảng 11% / ~86 FF). Nguyên nhân trực tiếp đo từ `util_hier.rpt`:
  - Hai tầng thanh ghi pipeline cắt đường găng nhằm đẩy Fmax lên dải ~172–179 MHz (`ops_reg` +84 FF, `merge_reg` +82 FF) và thanh ghi context + hold per-lane (`+42 FF/làn`, bù một phần bởi tối ưu Mốc 2 ở `mul_iter_core_mo` `112 FF` và `posit_pack_mo` `97 FF`).
  - Tuy nhiên khi mở rộng lên 4 làn (`mo4`), phần chi phí `ops_reg`/`merge_reg` được dùng chung nên `mo4` chỉ tốn **1.633 LUT (+33,7%)** và **1.444 FF** (trung bình chỉ +128 LUT và +153 FF mỗi làn thêm).
- **TC-06 (`mo4` vs MAC-F):** **ĐẠT VƯỢT MỤC TIÊU**. Thông lượng luồng độc lập `mo4` tại `172,41 MHz` đạt **8.38×** so với mốc 6,5 ns (`8,53 M MAC/s`) và **7.48×** so với S4 chính thức 5,8 ns (`9,56 M MAC/s`) với `n=12` (và **7.61×** với `n` ngẫu nhiên), vượt xa ngưỡng `2,5×`. Hiệu suất năng lượng cũng cải thiện từ `0,721 nJ/MAC` xuống `0,458 nJ/MAC` (`-36,5%`).
- **Ghi chú đường găng ở mức `5,4–5,6 ns` (`M2`):** Tối ưu Mốc 2 đã gỡ bỏ hoàn toàn nút cổ chai khỏi `mul_iter_core_mo` (chỉ `101–140 LUT/làn`) và `posit_pack_mo` (`90–92 LUT`, 2 tầng). Khi siết xuống `5,6–5,4 ns` (178,6–185,2 MHz), đường găng chuyển sang tổ hợp 8 tầng trong khối cộng đóng băng (`merge_*_q -> u_add/s1_x/y_frac_q`, tức `posit_add_prepare_comb` chưa được phép sửa theo phạm vi Plan 2) và fanout phân phối tín hiệu điều khiển/reset (`ops_cfg_n_q`, `meta_sync2`) tới 4 làn.
