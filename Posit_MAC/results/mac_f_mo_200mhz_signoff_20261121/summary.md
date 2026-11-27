# Tổng hợp Plan 6 (Signoff `1b4`): PPA, Fmax R2R, Công suất & Thông lượng `posit_mac_f_mo` (`LANES = 1/2/4`)

- Ngày tạo: 2026-11-21 06:57:24
- Thư mục bằng chứng: `results/mac_f_mo_200mhz_signoff_20261121`
- Công cụ & hợp đồng: `Vivado v2026.1`, part `xc7a35tcpg236-1`, OOC, `-max_dsp 0 -max_bram 0`, `general.maxThreads 4`, `io_mode A`
- Tiêu chí timing & công suất: **R2R** (`REG2REG_CLK_SETUP` / `REG2REG_CLK_HOLD`), công suất vectorless mặc định ở **100 MHz** trên checkpoint `10,000 ns` (`F5`) sau route
- Nguồn T9 (giao dịch/chu kỳ): `results/mac_f_mo_200mhz_signoff_20261121/sim/summary.md`
- Nguồn tham chiếu MAC-F & Xilinx FP32: `results/fpga_power_and_fp32`
- Nguồn đối chiếu Plan 3 (Mốc 2): `results/mac_f_mo_ppa_20261120/comparison.csv`

## 1. Kết luận §3.4 cho `mo4` (do script tính tự động)

- **Kết luận công bố:** "Fmax,R2R ≥ 200 MHz, đạt 8/8 chiến lược (không phys_opt), WNS R2R +0.001 … +0.093 ns (trung vị +0.074 ns, độ lệch chuẩn mẫu 0.031 ns)." Đây là Fmax chính thức.
- **Tỉ lệ đạt theo mức:** `k1` (`F1 @ 5,000 ns`) = **8/8**; `k2` (`F2 @ 5,200 ns`) = **7/8**; `k3` (`F3 @ 5,400 ns`) = **8/8** (trạng thái F3: `F2 passed 7/8 (< 8/8); running F3 @ 5.400 ns.`).
- **Thống kê `WNS R2R` của `F1` (`5,000 ns`, `po0`):** min = `+0.001 ns`, trung vị = `+0.0735 ns`, max = `+0.093 ns`, độ lệch chuẩn mẫu = `0.0310 ns`.
- **Mức đảm bảo mọi chiến lược:** `200 MHz (5,0 ns, 8/8)`.

## 2. Bảng so sánh PPA tổng hợp (Mốc 1b4 signoff vs MAC-F & Xilinx FP32)

> Công thức: `Thông lượng = f × GD/chu kỳ`; `nJ/MAC = P_dyn / (100 MHz × GD/chu kỳ)`; `LUT×ns/MAC = LUT × (1000 / f) / GD/chu kỳ`.

| Lõi | LUT | FF | DSP | Fmax R2R đã kiểm chứng | GD/chu kỳ (`n=12` / `n rnd`) | Thông lượng luồng độc lập (`M MAC/s`, `n=12` / `rnd`) | `P_dyn` @100 MHz (mW) | `nJ/MAC` (`n=12` / `rnd`) | `LUT×ns/MAC` (`n=12` / `rnd`) |
|---|---:|---:|---:|---|---|---|---|---|---|
| MAC-F gốc (mốc 6,5 ns) | 1,221 | 781 | 0 | 153.85 MHz (Plan 1 S1: 16/16 @ 6,500 ns) | 0.0554 / 0.0593 | **8.53** / 9.12 | 4.0 | 0.721 / 0.675 | 143,135 / 133,922 |
| MAC-F gốc (S4 5,8 ns) | 1,221 | 781 | 0 | 172.41 MHz (Plan 1 S4 chính thức: 8/8 @ 5,800 ns) | 0.0554 / 0.0593 | **9.56** / 10.22 | 4.0 | 0.721 / 0.675 | 127,720 / 119,500 |
| `mo1` (LANES=1) | 1,264 | 1,164 | 0 | 185.19 MHz (F4 5.400 ns (Default/Default, đơn điệu)) | 0.1107 / 0.1270 | **20.50** / 23.52 | 22.0 | 1.988 / 1.732 | 61,670 / 53,747 |
| `mo2` (LANES=2) | 1,425 | 1,329 | 0 | 200.00 MHz (F4 5.000 ns (Default/Default, đơn điệu)) | 0.2161 / 0.2421 | **43.23** / 48.43 | 27.0 | 1.249 / 1.115 | 32,964 / 29,424 |
| `mo4` (LANES=4) | 1,660 | 1,648 | 0 | 200.00 MHz (F1 8/8 @ 5,000 ns (không phys_opt), WNS R2R +0.001 … +0.093 ns) | 0.4147 / 0.4513 | **82.95** / 90.25 | 29.0 | 0.699 / 0.643 | 20,013 / 18,393 |
| Xilinx FP32 0-DSP | 993 | 1,520 | 0 | 195.27 MHz (ước lượng từ WNS@10 ns (R2R=+4.879 ns)) | 1,0000 (II=1) | **195.27** | 22.0 | 0.220 | 5,085 |
| Xilinx FP32 FMA (med) | 777 | 1,285 | 2 | 190.88 MHz (ước lượng từ WNS@10 ns (R2R=+4.761 ns)) | 1,0000 (II=1) | **190.88** | 21.0 | 0.210 | 4,071 |
| Xilinx FP32 FMA (full) | 765 | 1,318 | 4 | 179.86 MHz (ước lượng từ WNS@10 ns (R2R=+4.440 ns)) | 1,0000 (II=1) | **179.86** | 25.0 | 0.250 | 4,253 |

### Nguồn từng ô trong bảng so sánh

- **MAC-F gốc (mốc 6,5 ns):** results/fpga_power_and_fp32/mac_f_* + T9 REF + Plan 1 S1.
- **MAC-F gốc (S4 5,8 ns):** results/fpga_power_and_fp32/mac_f_* + T9 REF + Plan 1 S4.
- **`mo1` (LANES=1):** F5 (1264 LUT/1164 FF) + power_100mhz.rpt + T9 LANES=1 + F4 5.400 ns (Default/Default, đơn điệu).
- **`mo2` (LANES=2):** F5 (1425 LUT/1329 FF) + power_100mhz.rpt + T9 LANES=2 + F4 5.000 ns (Default/Default, đơn điệu).
- **`mo4` (LANES=4):** F5 (1660 LUT/1648 FF) + power_100mhz.rpt + T9 LANES=4 + F1 8/8 @ 5,000 ns (không phys_opt), WNS R2R +0.001 … +0.093 ns.
- **Xilinx FP32 0-DSP:** results/fpga_power_and_fp32/fp32_0dsp* (II=1 trên luồng độc lập; Fmax ước lượng từ WNS@10 ns).
- **Xilinx FP32 FMA (med):** results/fpga_power_and_fp32/fp32_fma_med* (II=1 trên luồng độc lập; Fmax ước lượng từ WNS@10 ns).
- **Xilinx FP32 FMA (full):** results/fpga_power_and_fp32/fp32_fma_full* (II=1 trên luồng độc lập; Fmax ước lượng từ WNS@10 ns).

### So sánh với Plan 3 (Mốc 2, trước tối ưu 200 MHz)

| Variant | LUT (P3 → P6) | ΔLUT | FF (P3 → P6) | ΔFF | Fmax R2R (MHz) | Thông lượng `n=12` (`M MAC/s`) | ΔThông lượng | `P_dyn` (mW) | `nJ/MAC` `n=12` | Δ`nJ/MAC` |
|---|---|---|---|---|---|---|---:|---:|---:|---:|
| `mo1` | 1,250 → 1,264 | +14 (+1.12%) | 984 → 1,164 | +180 (+18.29%) | 178.57 → 185.19 (+6.62) | 19.76 → 20.50 | +0.74 (+3.73%) | 7.0 → 22.0 | 0.6325 → 1.9877 | +1.3552 (+214.27%) |
| `mo2` | 1,398 → 1,425 | +27 (+1.93%) | 1,138 → 1,329 | +191 (+16.78%) | 178.57 → 200.00 (+21.43) | 38.60 → 43.23 | +4.63 (+11.99%) | 11.0 → 27.0 | 0.5089 → 1.2492 | +0.7403 (+145.46%) |
| `mo4` | 1,633 → 1,660 | +27 (+1.65%) | 1,444 → 1,648 | +204 (+14.13%) | 172.41 → 200.00 (+27.59) | 71.50 → 82.95 | +11.45 (+16.01%) | 19.0 → 29.0 | 0.4581 → 0.6993 | +0.2412 (+52.64%) |

- **Tóm tắt so với MAC-F gốc:** `mo4` tại `200.00 MHz` đạt `82.95 M MAC/s` (`n=12`, **9.72×** vs mốc 6,5 ns, **8.68×** vs S4 5,8 ns) và `90.25 M MAC/s` (`rnd`, **8.83×** vs S4 5,8 ns); năng lượng `n=12` = `0.6993 nJ/MAC` (`-3.07%` vs MAC-F `0.7214 nJ/MAC`).

## 3. Tài nguyên F5 (`10,000 ns`), Công suất 100 MHz & Bảng LUT/FF theo cấp

| Variant | LUT (10 ns) | FF (10 ns) | ΔLUT vs MAC-F | ΔFF vs MAC-F | DSP | BRAM | `mul_iter_core` | `P_dyn` @100 MHz (W) | Static (W) | Confidence |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|:---:|
| `mo1` | 1264 | 1164 | +3.52% | +49.04% | 0 | 0 | 1 | 0.022 (22.0 mW) | 0.068 | Medium |
| `mo2` | 1425 | 1329 | +16.71% | +70.17% | 0 | 0 | 2 | 0.027 (27.0 mW) | 0.068 | Medium |
| `mo4` | 1660 | 1648 | +35.95% | +111.01% | 0 | 0 | 4 | 0.029 (29.0 mW) | 0.068 | Medium |

### Chi tiết phân cấp submodule (`u_wrapper`) ở F5 (`10,000 ns`)

#### `mo4` (`mul_iter_core_mo` instances = 4)

| Instance | Module | Total LUTs | FFs |
|---|---|---:|---:|
| `u_wrapper (tổng)` | `mac_f_mo_wrapper` | 1660 | 1648 |
| `(u_wrapper)` | `mac_f_mo_wrapper` | 45 | 363 |
| `g_lane[0].u_core` | `mul_iter_core_mo` | 101 | 113 |
| `g_lane[1].u_core` | `mul_iter_core_mo_0` | 161 | 113 |
| `g_lane[2].u_core` | `mul_iter_core_mo_1` | 101 | 113 |
| `g_lane[3].u_core` | `mul_iter_core_mo_2` | 109 | 113 |
| `u_a` | `posit_parser_mul_mo` | 188 | 77 |
| `u_add` | `posit_add_mo` | 514 | 436 |
| `u_b` | `posit_parser_mul_mo_3` | 191 | 76 |
| `u_c` | `posit_parser_mul_mo_4` | 154 | 89 |
| `u_pack` | `posit_pack_mo` | 100 | 155 |

#### `mo1` (`mul_iter_core_mo` instances = 1)

| Instance | Module | Total LUTs | FFs |
|---|---|---:|---:|
| `u_wrapper (tổng)` | `mac_f_mo_wrapper` | 1249 | 1164 |
| `(u_wrapper)` | `mac_f_mo_wrapper` | 0 | 216 |
| `g_lane[0].u_core` | `mul_iter_core_mo` | 116 | 118 |
| `u_a` | `posit_parser_mul_mo` | 209 | 76 |
| `u_add` | `posit_add_mo` | 506 | 434 |
| `u_b` | `posit_parser_mul_mo_0` | 158 | 76 |
| `u_c` | `posit_parser_mul_mo_1` | 148 | 89 |
| `u_pack` | `posit_pack_mo` | 104 | 155 |

#### `mo2` (`mul_iter_core_mo` instances = 2)

| Instance | Module | Total LUTs | FFs |
|---|---|---:|---:|
| `u_wrapper (tổng)` | `mac_f_mo_wrapper` | 1425 | 1329 |
| `(u_wrapper)` | `mac_f_mo_wrapper` | 27 | 271 |
| `g_lane[0].u_core` | `mul_iter_core_mo` | 105 | 113 |
| `g_lane[1].u_core` | `mul_iter_core_mo_0` | 146 | 113 |
| `u_a` | `posit_parser_mul_mo` | 185 | 76 |
| `u_add` | `posit_add_mo` | 518 | 436 |
| `u_b` | `posit_parser_mul_mo_1` | 193 | 76 |
| `u_c` | `posit_parser_mul_mo_2` | 153 | 89 |
| `u_pack` | `posit_pack_mo` | 100 | 155 |

## 4. Kết quả đa chiến lược `F1` (`5,000 ns`), `F2` (`5,200 ns`) & `F3` (`5,400 ns`)

| Nhóm | Chu kỳ (ns) | Đạt / Tổng | Tỉ lệ đạt | WNS R2R Min (ns) | Median (ns) | Max (ns) | Std mẫu (ns) |
|---|---:|---:|---:|---:|---:|---:|---:|
| F1 | 5.000 | 8/8 | 100.0% | +0.001 | +0.0735 | +0.093 | 0.0310 |
| F2 | 5.200 | 7/8 | 87.5% | -0.024 | +0.1195 | +0.228 | 0.0846 |
| F3 | 5.400 | 8/8 | 100.0% | +0.176 | +0.2950 | +0.453 | 0.0917 |

| Nhóm | Chu kỳ | Place | Route | LUT | FF | WNS toàn TK | WNS R2R | WHS R2R | Levels | Datapath (ns) | Pass R2R | Đường găng (`start -> end`) |
|---|---:|---|---|---:|---:|---:|---:|---:|---:|---:|:---:|---|
| F1 | 5.000 | Default | Explore | 1695 | 1648 | -1.912 | +0.070 | +0.032 | 2 | 4.628 | PASS | `u_dut/u_wrapper/g_lane[2].u_core/busy_q_reg_rep/C` → `u_dut/u_wrapper/u_b/p1_cnt_q_reg[2]/CE` |
| F1 | 5.000 | Explore | Explore | 1696 | 1648 | -1.908 | +0.053 | +0.032 | 3 | 4.612 | PASS | `u_dut/u_wrapper/u_add/valid_q_reg[4]/C` → `u_dut/u_wrapper/g_lane[2].u_core/busy_q_reg_rep/D` |
| F1 | 5.000 | ExtraNetDelay_high | Explore | 1706 | 1648 | -1.758 | +0.093 | +0.032 | 4 | 4.761 | PASS | `u_dut/u_wrapper/u_a/p2_frac_q_reg[5]/C` → `u_dut/u_wrapper/ops_x_q_reg[6]/D` |
| F1 | 5.000 | ExtraNetDelay_low | Explore | 1701 | 1648 | -1.710 | +0.033 | +0.038 | 2 | 4.597 | PASS | `u_dut/u_wrapper/g_multi.wr_ptr_q_reg[0]/C` → `u_dut/u_wrapper/u_c/p1_payload_seed_q_reg[0]/CE` |
| F1 | 5.000 | ExtraPostPlacementOpt | Explore | 1695 | 1648 | -1.908 | +0.081 | +0.032 | 2 | 4.344 | PASS | `u_dut/u_wrapper/ops_valid_q_reg/C` → `u_dut/u_wrapper/g_lane[0].u_core/t1_cut_reg/CE` |
| F1 | 5.000 | ExtraTimingOpt | NoTimingRelaxation | 1702 | 1648 | -1.583 | +0.084 | +0.032 | 2 | 4.385 | PASS | `u_dut/u_wrapper/g_lane[1].u_core/busy_q_reg_rep/C` → `u_dut/u_wrapper/u_c/p1_cnt_q_reg[2]/CE` |
| F1 | 5.000 | AltSpreadLogic_high | Explore | 1702 | 1648 | -1.583 | +0.001 | +0.028 | 5 | 4.780 | PASS | `u_dut/u_wrapper/u_add/frac_hi_q_reg[24]/C` → `u_dut/u_wrapper/u_pack/p1_skid_flags_q_reg[1]/D` |
| F1 | 5.000 | AltSpreadLogic_medium | Explore | 1696 | 1648 | -1.881 | +0.077 | +0.040 | 2 | 4.418 | PASS | `u_dut/u_wrapper/g_lane[3].u_core/busy_q_reg_rep/C` → `u_dut/u_wrapper/ops_c_frac_q_reg[16]/CE` |
| F2 | 5.200 | Default | Explore | 1686 | 1648 | -1.681 | +0.207 | +0.032 | 4 | 4.778 | PASS | `u_dut/u_wrapper/u_b/p2_frac_q_reg[4]/C` → `u_dut/u_wrapper/ops_x_q_reg[1]/D` |
| F2 | 5.200 | Explore | Explore | 1686 | 1648 | -1.707 | -0.024 | +0.053 | 5 | 4.885 | FAIL | `u_dut/u_wrapper/u_add/s4_count_q_reg[0]/C` → `u_dut/u_wrapper/u_add/sf_lt_min_reg/D` |
| F2 | 5.200 | ExtraNetDelay_high | Explore | 1695 | 1648 | -1.581 | +0.228 | +0.034 | 2 | 4.655 | PASS | `u_dut/u_wrapper/g_lane[2].u_core/busy_q_reg/C` → `u_dut/u_wrapper/g_lane[2].u_core/t1_cut_reg/CE` |
| F2 | 5.200 | ExtraNetDelay_low | Explore | 1693 | 1648 | -1.663 | +0.057 | +0.032 | 4 | 4.977 | PASS | `u_dut/u_wrapper/merge_b_sf_q_reg[1]/C` → `u_dut/u_wrapper/u_add/s1a_clamped_q_reg/D` |
| F2 | 5.200 | ExtraPostPlacementOpt | Explore | 1688 | 1648 | -1.715 | +0.135 | +0.050 | 2 | 4.617 | PASS | `u_dut/u_wrapper/u_add/valid_q_reg[5]_rep/C` → `u_dut/u_wrapper/u_add/s1b_x_frac_q_reg[13]/CE` |
| F2 | 5.200 | ExtraTimingOpt | NoTimingRelaxation | 1691 | 1648 | -1.531 | +0.104 | +0.034 | 5 | 4.611 | PASS | `u_dut/u_wrapper/u_add/s4_count_q_reg[3]/C` → `u_dut/u_wrapper/u_add/sf_lt_min_reg/D` |
| F2 | 5.200 | AltSpreadLogic_high | Explore | 1691 | 1648 | -1.543 | +0.143 | +0.035 | 5 | 4.573 | PASS | `u_dut/u_wrapper/u_add/s4_count_q_reg[3]/C` → `u_dut/u_wrapper/u_add/sf_lt_min_reg/D` |
| F2 | 5.200 | AltSpreadLogic_medium | Explore | 1690 | 1648 | -1.510 | +0.045 | +0.039 | 5 | 4.987 | PASS | `u_dut/u_wrapper/u_add/sf_lo_reg[2]/C` → `u_dut/u_wrapper/u_pack/p1_sticky_bit_q_reg/D` |
| F3 | 5.400 | Default | Explore | 1683 | 1648 | -1.562 | +0.300 | +0.034 | 5 | 5.071 | PASS | `u_dut/u_wrapper/u_add/frac_hi_q_reg[28]/C` → `u_dut/u_wrapper/u_pack/p1_sticky_bit_q_reg/D` |
| F3 | 5.400 | Explore | Explore | 1683 | 1648 | -1.522 | +0.343 | +0.034 | 2 | 4.452 | PASS | `u_dut/u_wrapper/g_lane[3].u_core/busy_q_reg_rep/C` → `u_dut/u_wrapper/ops_c_frac_q_reg[0]/CE` |
| F3 | 5.400 | ExtraNetDelay_high | Explore | 1689 | 1648 | -1.341 | +0.404 | +0.032 | 5 | 4.916 | PASS | `u_dut/u_wrapper/u_add/frac_hi_q_reg[7]/C` → `u_dut/u_wrapper/u_pack/p1_skid_flags_q_reg[1]/D` |
| F3 | 5.400 | ExtraNetDelay_low | Explore | 1684 | 1648 | -1.368 | +0.176 | +0.025 | 5 | 4.866 | PASS | `u_dut/u_wrapper/u_add/s4_count_q_reg[1]/C` → `u_dut/u_wrapper/u_add/sf_lt_min_reg/D` |
| F3 | 5.400 | ExtraPostPlacementOpt | Explore | 1683 | 1648 | -1.522 | +0.453 | +0.034 | 4 | 4.527 | PASS | `u_dut/u_wrapper/u_add/frac_hi_q_reg[15]/C` → `u_dut/u_wrapper/u_pack/p1_skid_flags_q_reg[3]/D` |
| F3 | 5.400 | ExtraTimingOpt | NoTimingRelaxation | 1685 | 1648 | -1.302 | +0.241 | +0.032 | 2 | 4.668 | PASS | `u_dut/u_wrapper/g_lane[3].u_core/busy_q_reg_rep/C` → `u_dut/u_wrapper/u_c/p1_cnt_q_reg[2]/CE` |
| F3 | 5.400 | AltSpreadLogic_high | Explore | 1686 | 1648 | -1.309 | +0.236 | +0.032 | 5 | 4.740 | PASS | `u_dut/u_wrapper/u_add/s4_count_q_reg[0]/C` → `u_dut/u_wrapper/u_add/sf_lt_min_reg/D` |
| F3 | 5.400 | AltSpreadLogic_medium | Explore | 1679 | 1648 | -1.365 | +0.290 | +0.023 | 5 | 4.688 | PASS | `u_dut/u_wrapper/u_add/s4_count_q_reg[3]/C` → `u_dut/u_wrapper/u_add/sf_lt_min_reg/D` |

### Thống kê đường găng F1 (`TC-I`)

- Không có cặp `start → end` nào xuất hiện ≥ 2 lần trong F1 (8/8 đường găng phân tán ở 2–5 mức logic).

## 5. Kết quả `F0` (kiểm runner) & `F4` (Fmax đơn điệu `mo1`, `mo2` trên `Default/Default po0`)

| Nhóm | Variant | Chu kỳ (ns) | Fmax (MHz) | LUT | FF | WNS toàn TK | WNS R2R | WHS R2R | Levels | Datapath (ns) | Pass R2R | Đường găng (`start -> end`) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|:---:|---|
| F0 | `f` | 6.500 | 153.85 | 1225 | 781 | -0.513 | +0.632 | +0.043 | 8 | 5.728 | PASS | `u_dut/u_wrapper/u_core/acc_q_reg[25]/C` → `u_dut/u_wrapper/u_add/s1_x_frac_q_reg[5]/D` |
| F4 | `mo1` | 5.000 | 200.00 | 1303 | 1164 | -1.490 | -0.147 | +0.034 | 4 | 4.789 | FAIL | `u_dut/u_wrapper/u_add/frac_hi_q_reg[3]/C` → `u_dut/u_wrapper/u_pack/p1_sticky_bit_q_reg/D` |
| F4 | `mo1` | 5.200 | 192.31 | 1288 | 1164 | -1.077 | -0.141 | +0.043 | 4 | 5.249 | FAIL | `u_dut/u_wrapper/u_b/p2_frac_q_reg[8]/C` → `u_dut/u_wrapper/ops_x_q_reg[4]/D` |
| F4 | `mo1` | 5.400 | 185.19 | 1287 | 1164 | -0.924 | +0.434 | +0.045 | 4 | 4.827 | PASS | `u_dut/u_wrapper/u_a/p2_frac_q_reg[6]/C` → `u_dut/u_wrapper/ops_y_q_reg[11]/D` |
| F4 | `mo1` | 5.600 | 178.57 | 1281 | 1164 | -0.862 | +0.294 | +0.037 | 4 | 4.947 | PASS | `u_dut/u_wrapper/u_add/frac_hi_q_reg[2]/C` → `u_dut/u_wrapper/u_pack/p1_sticky_bit_q_reg/D` |
| F4 | `mo1` | 5.800 | 172.41 | 1277 | 1164 | -0.532 | +0.641 | +0.040 | 4 | 5.015 | PASS | `u_dut/u_wrapper/u_b/p2_frac_q_reg[8]/C` → `u_dut/u_wrapper/ops_y_q_reg[0]/D` |
| F4 | `mo2` | 5.000 | 200.00 | 1463 | 1329 | -1.504 | +0.021 | +0.028 | 4 | 4.749 | PASS | `u_dut/u_wrapper/u_add/s4_sf_inc_q_reg[4]/C` → `u_dut/u_wrapper/u_add/sf_lt_min_reg/D` |
| F4 | `mo2` | 5.200 | 192.31 | 1452 | 1329 | -1.490 | +0.097 | +0.045 | 3 | 4.673 | PASS | `u_dut/u_wrapper/u_add/sf_lo_reg[2]/C` → `u_dut/u_wrapper/u_pack/p1_skid_mag_trunc_q_reg[3]/D` |
| F4 | `mo2` | 5.400 | 185.19 | 1447 | 1329 | -1.435 | +0.223 | +0.018 | 5 | 4.937 | PASS | `u_dut/u_wrapper/u_add/s4_count_q_reg[1]/C` → `u_dut/u_wrapper/u_add/sf_lt_min_reg/D` |
| F4 | `mo2` | 5.600 | 178.57 | 1441 | 1329 | -0.924 | +0.295 | +0.049 | 2 | 4.723 | PASS | `u_dut/u_wrapper/g_lane[1].u_core/busy_q_reg_rep/C` → `u_dut/u_wrapper/ops_c_frac_q_reg[0]/CE` |
| F4 | `mo2` | 5.800 | 172.41 | 1436 | 1329 | -0.851 | +0.717 | +0.032 | 3 | 4.613 | PASS | `u_dut/u_wrapper/u_add/s4_seed_q_reg[9]/C` → `u_dut/u_wrapper/u_add/frac_hi_q_reg[26]/D` |
- **Fmax đã kiểm chứng `mo1`:** `185.19 MHz` (`F4 5.400 ns (Default/Default, đơn điệu)`, `non_monotonic=False`).
- **Fmax đã kiểm chứng `mo2`:** `200.00 MHz` (`F4 5.000 ns (Default/Default, đơn điệu)`, `non_monotonic=False`).

## 6. Kết quả kiểm tra Plan 6 Test Cases (`TC-D`..`TC-K`)

| ID | Kiểm tra | Trạng thái | Chi tiết |
|---|---|:---:|---|
| TC-D | Runner chưa hỏng (F0) | **PASS** | LUT=1225/1225, FF=781/781, WNS_R2R=+0.632 (ref +0.632) |
| TC-E | Tái lập F1 chuẩn | **PASS** | Khớp 8/8 tổ hợp F1 với mac_f_mo_200mhz_1b4_20261121 (LUT/FF khớp tuyệt đối, |ΔWNS| ≤ 0.005 ns) |
| TC-F | Route sạch, 0 DSP, clock contract | **PASS** | Tất cả 38 lượt đạt DSP=0, BRAM=0, 0 net chưa route, 0 lỗi DRC và đúng clock/IO contract |
| TC-G | Hold | **PASS** | Mọi 38 lượt có WHS R2R ≥ 0 (min +0.018 ns) và WHS toàn TK ≥ 0 (min +0.018 ns) |
| TC-H | Ánh xạ LANES | **PASS** | Đếm instance mul_iter_core* trong F5: mo1=1/1, mo2=2/2, mo4=4/4 |
| TC-I | Đường găng F1 | **PASS** | Đủ 8/8 lượt F1; cặp xuất hiện ≥ 2 lần: không có cặp nào lặp ≥ 2 lần (8 đường găng phân tán) |
| TC-J | Bảng công bố | **PASS** | k1=8/8, k2=7/8, k3=8/8; FP32 ghi chú WNS@10ns=True; phân cấp mo4=True; delta Plan 3=3/3 variant |
| TC-K | Bằng chứng | **PASS** | source_sha256 khớp (53 file), manifest khớp 100% (1125 file), đủ 3 power/util_hier report |
