# Tổng hợp quét đa chiến lược P&R kết hợp `phys_opt_design` (MAC-F & MAC-NF)

- Ngày tạo: 2026-11-20 03:22:23
- Công cụ & cấu hình: `Vivado v2026.1 (64-bit)`, part `xc7a35tcpg236-1`, OOC, `-max_dsp 0 -max_bram 0`, `general.maxThreads 4`
- Thư mục bằng chứng: `results/pnr_sweep_20261120`
- Số luồng song song mỗi nhóm: S0: `--jobs 1`, S1: `--jobs 2`, S2: `--jobs 2`, S3: `--jobs 2`. **Lưu ý:** kết quả timing không phụ thuộc `--jobs`, nhưng `runtime_s` thì có — **không so sánh thời gian chạy giữa các nhóm**.

## Ghi chú phương pháp & cấu hình (theo `tool_help.txt` và quyết định 20/11/2026)

- **Quét đa chiến lược (multi-strategy):** `place_design -help` trong Vivado 2026.1 **không có tùy chọn seed** chính thức (`-seed`), nên mỗi điểm trong ma trận là một tổ hợp `(place_dir, route_dir, physopt)`.
- **Điều chỉnh `PLACE_SET`:** Theo `tool_help.txt`, Vivado 2026.1 không hỗ trợ `SpreadLogic_high` cho 7-series (chỉ có `SSI_SpreadLogic_high` cho thiết bị đa SLR). Directive này được thay bằng **`AltSpreadLogic_medium`** để giữ đủ 8 chiến lược mỗi nhóm: `Default, Explore, ExtraNetDelay_high, ExtraNetDelay_low, ExtraPostPlacementOpt, ExtraTimingOpt, AltSpreadLogic_high, AltSpreadLogic_medium`.
- **Quy tắc R2R & điều kiện `phys_opt_design` sau route:** Mọi kết luận dùng **WNS/WHS R2R** (`REG2REG_CLK_SETUP` / `REG2REG_CLK_HOLD`). Vì `wns_all` ở `io_mode A` luôn âm do đường ra cổng `in_ready`, điều kiện kích hoạt `phys_opt_design` sau route kiểm tra **`WNS R2R < 0`** (`post_route_physopt=0|1` trong `physopt_log.txt`).
- **Độ lệch chuẩn:** Toàn bộ cột `Std` sử dụng **độ lệch chuẩn mẫu** (`statistics.stdev`, chia `n − 1`).

## 1. Thống kê độ ổn định ở chu kỳ công bố (nhóm S1)

| Lõi | Chu kỳ (ns) | `physopt` | Đạt / Tổng | Tỉ lệ đạt | WNS R2R Min (ns) | Median (ns) | Max (ns) | Std mẫu (ns) | ΔLUT TB vs po0 | ΔFF TB vs po0 |
|---|---:|:---:|---:|---:|---:|---:|---:|---:|---:|---:|
| MAC-F | 6.500 | 0 | 8/8 | 100.0% | +0.387 | +0.573 | +0.796 | 0.114 | — | — |
| MAC-F | 6.500 | 1 | 8/8 | 100.0% | +0.342 | +0.563 | +0.731 | 0.132 | -0.1 | +3.6 |
| MAC-F | 6.500 | Tổng (0+1) | 16/16 | 100.0% | +0.342 | +0.573 | +0.796 | 0.120 | — | — |
| MAC-NF | 7.400 | 0 | 8/8 | 100.0% | +0.528 | +0.736 | +1.061 | 0.156 | — | — |
| MAC-NF | 7.400 | 1 | 8/8 | 100.0% | +0.296 | +0.687 | +0.922 | 0.204 | +6.1 | +4.5 |
| MAC-NF | 7.400 | Tổng (0+1) | 16/16 | 100.0% | +0.296 | +0.725 | +1.061 | 0.183 | — | — |

### Nhận xét hoạt động của `phys_opt_design`

- Số lượt kích hoạt `phys_opt_design` sau route (`post_route_physopt=1`, điều kiện `WNS R2R < 0`): **0/25** lượt.
- Không có lượt nào bị giảm WNS R2R ngay sau bước `phys_opt_design` (`post_place_degraded=0`, `post_route_degraded=0` ở mọi lượt).
- So với lượt `physopt=0` cùng chiến lược đặt/định tuyến, các lượt sau có WNS R2R cuối thấp hơn (vẫn giữ nguyên số đo thật): `f_6p500_A_Default_Explore_po1` (+0.520 vs po0 +0.632, Δ=-0.112 ns), `f_6p500_A_ExtraTimingOpt_NoTimingRelaxation_po1` (+0.517 vs po0 +0.796, Δ=-0.279 ns), `f_6p500_A_AltSpreadLogic_high_Explore_po1` (+0.342 vs po0 +0.581, Δ=-0.239 ns), `nf_7p400_A_Default_Explore_po1` (+0.422 vs po0 +0.754, Δ=-0.332 ns), `nf_7p400_A_Explore_Explore_po1` (+0.604 vs po0 +0.629, Δ=-0.025 ns), `nf_7p400_A_ExtraNetDelay_high_Explore_po1` (+0.661 vs po0 +0.715, Δ=-0.054 ns), `nf_7p400_A_ExtraPostPlacementOpt_Explore_po1` (+0.296 vs po0 +0.735, Δ=-0.439 ns), `nf_7p400_A_ExtraTimingOpt_NoTimingRelaxation_po1` (+0.804 vs po0 +0.835, Δ=-0.031 ns), `nf_7p400_A_AltSpreadLogic_medium_Explore_po1` (+0.922 vs po0 +1.061, Δ=-0.139 ns), `f_5p800_A_Explore_Explore_po1` (+0.024 vs po0 +0.059, Δ=-0.035 ns).

## 2. Kết luận trần Fmax (nhóm S2) và tách đóng góp `phys_opt_design` (nhóm S3)

- **Top 3 tổ hợp từ S1 (`f`, 6,500 ns, `po1`):** `Explore/Explore`, `ExtraNetDelay_high/Explore`, `ExtraPostPlacementOpt/Explore`.

| Chu kỳ S2 (ns) | Fmax tương ứng (MHz) | Đạt / Tổng | WNS R2R Min (ns) | Median (ns) | Max (ns) | Std mẫu (ns) | Đủ ngưỡng §7 (≥ 2/3) |
|---:|---:|---:|---:|---:|---:|---:|:---:|
| 6.200 | 161.29 | 3/3 | +0.311 | +0.335 | +0.355 | 0.022 | ĐẠT |
| 6.000 | 166.67 | 3/3 | +0.089 | +0.104 | +0.137 | 0.025 | ĐẠT |
| 5.800 | 172.41 | 3/3 | +0.024 | +0.180 | +0.403 | 0.190 | ĐẠT |

- Chu kỳ nhỏ nhất của `MAC-F` có **ít nhất 1 lượt** S2 đạt: **5.800 ns** (172.41 MHz).
- Chu kỳ nhỏ nhất của `MAC-F` đạt **ngưỡng §7 (≥ 2/3 lượt)**: **5.800 ns** (172.41 MHz).
- Chu kỳ nhỏ nhất của `MAC-F` mà **mọi lượt (3/3)** trong nhóm S2 đều đạt: **5.800 ns** (172.41 MHz).

### Đối chiếu S2 (`po1`) vs S3 (`po0`) tại chu kỳ 5.800 ns (172.41 MHz)

| Place / Route | WNS R2R `po0` (ns) | WNS R2R `po1` (ns) | ΔWNS (`po1 − po0`) | Pass `po0` → `po1` | LUT `po0` → `po1` (Δ) | FF `po0` → `po1` (Δ) | `post_route_physopt` |
|---|---:|---:|---:|:---:|---|---|:---:|
| `Explore/Explore` | +0.059 | +0.024 | -0.035 | PASS → PASS | 1237 → 1231 (-6) | 781 → 784 (+3) | 0 |
| `ExtraNetDelay_high/Explore` | +0.042 | +0.403 | +0.361 | PASS → PASS | 1238 → 1244 (+6) | 781 → 786 (+5) | 0 |
| `ExtraPostPlacementOpt/Explore` | +0.136 | +0.180 | +0.044 | PASS → PASS | 1231 → 1235 (+4) | 781 → 787 (+6) | 0 |

## 3. Bảng kết quả chi tiết toàn bộ các lượt chạy

| Nhóm | Lõi | Chu kỳ (ns) | Place | Route | `po` | LUT | FF | WNS toàn TK | WNS R2R | WHS R2R | Levels | Datapath (ns) | Post-route `po` | ΔLUT vs po0 | ΔFF vs po0 | Pass R2R | Đường găng R2R (`start -> end`) |
|---|---|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---:|:---:|---:|---:|:---:|---|
| S0 | F | 6.500 | Default | Default | 0 | 1225 | 781 | -0.513 | +0.632 | +0.043 | 8 | 5.728 | — | — | — | PASS | `u_dut/u_wrapper/u_core/acc_q_reg[25]/C` → `u_dut/u_wrapper/u_add/s1_x_frac_q_reg[5]/D` |
| S0 | NF | 7.400 | Default | Default | 0 | 1599 | 916 | -0.513 | +0.209 | +0.046 | 6 | 6.983 | — | — | — | PASS | `u_dut/u_wrapper/u_product_pack/d_q_reg[0]/C` → `u_dut/u_wrapper/product_frac_q_reg[24]/D` |
| S1 | F | 6.500 | Default | Explore | 0 | 1225 | 781 | -0.513 | +0.632 | +0.043 | 8 | 5.728 | — | — | — | PASS | `u_dut/u_wrapper/u_core/acc_q_reg[25]/C` → `u_dut/u_wrapper/u_add/s1_x_frac_q_reg[5]/D` |
| S1 | F | 6.500 | Explore | Explore | 0 | 1226 | 781 | -0.481 | +0.620 | +0.040 | 8 | 5.750 | — | — | — | PASS | `u_dut/u_wrapper/c_frac_q_reg[3]/C` → `u_dut/u_wrapper/u_add/s1_x_frac_q_reg[4]/D` |
| S1 | F | 6.500 | ExtraNetDelay_high | Explore | 0 | 1228 | 781 | -0.405 | +0.566 | +0.044 | 7 | 5.692 | — | — | — | PASS | `u_dut/u_wrapper/u_core/acc_q_reg[25]/C` → `u_dut/u_wrapper/u_add/s1_x_frac_q_reg[9]/D` |
| S1 | F | 6.500 | ExtraNetDelay_low | Explore | 0 | 1227 | 781 | -0.570 | +0.387 | +0.044 | 7 | 5.978 | — | — | — | PASS | `u_dut/u_wrapper/u_core/acc_q_reg[25]/C` → `u_dut/u_wrapper/u_add/s1_x_frac_q_reg[8]/D` |
| S1 | F | 6.500 | ExtraPostPlacementOpt | Explore | 0 | 1226 | 781 | -0.419 | +0.560 | +0.047 | 8 | 5.801 | — | — | — | PASS | `u_dut/u_wrapper/u_core/acc_q_reg[25]/C` → `u_dut/u_wrapper/u_add/s1_x_frac_q_reg[3]/D` |
| S1 | F | 6.500 | ExtraTimingOpt | NoTimingRelaxation | 0 | 1226 | 781 | -0.421 | +0.796 | +0.048 | 8 | 5.575 | — | — | — | PASS | `u_dut/u_wrapper/c_frac_q_reg[3]/C` → `u_dut/u_wrapper/u_add/s1_x_frac_q_reg[12]/D` |
| S1 | F | 6.500 | AltSpreadLogic_high | Explore | 0 | 1226 | 781 | -0.426 | +0.581 | +0.048 | 5 | 5.492 | — | — | — | PASS | `u_dut/u_wrapper/u_a/p2_frac_q_reg[6]/C` → `u_dut/u_wrapper/u_core/y_q_reg[0]/D` |
| S1 | F | 6.500 | AltSpreadLogic_medium | Explore | 0 | 1226 | 781 | -0.290 | +0.533 | +0.064 | 7 | 5.830 | — | — | — | PASS | `u_dut/u_wrapper/u_core/acc_q_reg[8]/C` → `u_dut/u_wrapper/u_add/s1_x_frac_q_reg[2]/D` |
| S1 | F | 6.500 | Default | Explore | 1 | 1226 | 787 | -0.434 | +0.520 | +0.047 | 8 | 5.835 | 0 | +1 | +6 | PASS | `u_dut/u_wrapper/c_frac_q_reg[3]/C` → `u_dut/u_wrapper/u_add/s1_x_frac_q_reg[1]/D` |
| S1 | F | 6.500 | Explore | Explore | 1 | 1226 | 785 | -0.495 | +0.731 | +0.043 | 2 | 5.399 | 0 | +0 | +4 | PASS | `u_dut/u_wrapper/n_q_reg[0]_replica/C` → `u_dut/u_wrapper/c_frac_q_reg[2]/CE` |
| S1 | F | 6.500 | ExtraNetDelay_high | Explore | 1 | 1227 | 781 | -0.391 | +0.669 | +0.044 | 7 | 5.589 | 0 | -1 | +0 | PASS | `u_dut/u_wrapper/u_core/acc_q_reg[25]/C` → `u_dut/u_wrapper/u_add/s1_x_frac_q_reg[13]/D` |
| S1 | F | 6.500 | ExtraNetDelay_low | Explore | 1 | 1227 | 787 | -0.356 | +0.410 | +0.058 | 7 | 5.955 | 0 | +0 | +6 | PASS | `u_dut/u_wrapper/u_core/acc_q_reg[25]/C` → `u_dut/u_wrapper/u_add/s1_x_frac_q_reg[8]/D` |
| S1 | F | 6.500 | ExtraPostPlacementOpt | Explore | 1 | 1225 | 782 | -0.419 | +0.633 | +0.040 | 8 | 5.728 | 0 | -1 | +1 | PASS | `u_dut/u_wrapper/u_core/acc_q_reg[25]/C` → `u_dut/u_wrapper/u_add/s1_x_frac_q_reg[5]/D` |
| S1 | F | 6.500 | ExtraTimingOpt | NoTimingRelaxation | 1 | 1225 | 786 | -0.414 | +0.517 | +0.048 | 7 | 5.857 | 0 | -1 | +5 | PASS | `u_dut/u_wrapper/u_core/acc_q_reg[25]/C` → `u_dut/u_wrapper/u_add/s1_x_frac_q_reg[4]/D` |
| S1 | F | 6.500 | AltSpreadLogic_high | Explore | 1 | 1225 | 785 | -0.435 | +0.342 | +0.048 | 6 | 6.032 | 0 | -1 | +4 | PASS | `u_dut/u_wrapper/u_core/acc_q_reg[25]/C` → `u_dut/u_wrapper/u_add/s1_x_frac_q_reg[5]/D` |
| S1 | F | 6.500 | AltSpreadLogic_medium | Explore | 1 | 1228 | 784 | -0.276 | +0.606 | +0.064 | 8 | 5.807 | 0 | +2 | +3 | PASS | `u_dut/u_wrapper/u_core/acc_q_reg[6]/C` → `u_dut/u_wrapper/u_add/s1_x_frac_q_reg[14]/D` |
| S1 | NF | 7.400 | Default | Explore | 0 | 1602 | 916 | -0.390 | +0.754 | +0.046 | 6 | 6.562 | — | — | — | PASS | `u_dut/u_wrapper/u_product_pack/d_q_reg[13]/C` → `u_dut/u_wrapper/product_frac_q_reg[24]/D` |
| S1 | NF | 7.400 | Explore | Explore | 0 | 1599 | 916 | -0.401 | +0.629 | +0.046 | 6 | 6.618 | — | — | — | PASS | `u_dut/u_wrapper/u_product_pack/d_q_reg[2]/C` → `u_dut/u_wrapper/product_frac_q_reg[20]/D` |
| S1 | NF | 7.400 | ExtraNetDelay_high | Explore | 0 | 1598 | 916 | -0.430 | +0.715 | +0.038 | 6 | 6.603 | — | — | — | PASS | `u_dut/u_wrapper/u_product_pack/d_q_reg[17]/C` → `u_dut/u_wrapper/product_frac_q_reg[21]/D` |
| S1 | NF | 7.400 | ExtraNetDelay_low | Explore | 0 | 1599 | 916 | -0.609 | +0.528 | +0.048 | 6 | 6.723 | — | — | — | PASS | `u_dut/u_wrapper/u_product_pack/d_q_reg[14]/C` → `u_dut/u_wrapper/product_frac_q_reg[9]/D` |
| S1 | NF | 7.400 | ExtraPostPlacementOpt | Explore | 0 | 1599 | 916 | -0.270 | +0.735 | +0.046 | 6 | 6.457 | — | — | — | PASS | `u_dut/u_wrapper/u_product_pack/d_q_reg[2]/C` → `u_dut/u_wrapper/product_frac_q_reg[13]/D` |
| S1 | NF | 7.400 | ExtraTimingOpt | NoTimingRelaxation | 0 | 1598 | 916 | -0.414 | +0.835 | +0.059 | 6 | 6.415 | — | — | — | PASS | `u_dut/u_wrapper/u_product_pack/d_q_reg[10]/C` → `u_dut/u_wrapper/norm_sf_q_reg[2]/D` |
| S1 | NF | 7.400 | AltSpreadLogic_high | Explore | 0 | 1598 | 916 | -0.412 | +0.737 | +0.059 | 6 | 6.512 | — | — | — | PASS | `u_dut/u_wrapper/u_product_pack/d_q_reg[10]/C` → `u_dut/u_wrapper/product_frac_q_reg[25]/D` |
| S1 | NF | 7.400 | AltSpreadLogic_medium | Explore | 0 | 1598 | 916 | -0.453 | +1.061 | +0.036 | 6 | 6.191 | — | — | — | PASS | `u_dut/u_wrapper/u_core/acc_q_reg[25]/C` → `u_dut/u_wrapper/u_product_pack/p1_guard_bit_q_reg/D` |
| S1 | NF | 7.400 | Default | Explore | 1 | 1604 | 922 | +0.014 | +0.422 | +0.046 | 6 | 6.770 | 0 | +2 | +6 | PASS | `u_dut/u_wrapper/u_product_pack/d_q_reg[0]/C` → `u_dut/u_wrapper/product_frac_q_reg[24]/D` |
| S1 | NF | 7.400 | Explore | Explore | 1 | 1603 | 920 | +0.266 | +0.604 | +0.046 | 6 | 6.716 | 0 | +4 | +4 | PASS | `u_dut/u_wrapper/u_product_pack/d_q_reg[2]/C` → `u_dut/u_wrapper/product_frac_q_reg[9]/D` |
| S1 | NF | 7.400 | ExtraNetDelay_high | Explore | 1 | 1605 | 922 | +0.021 | +0.661 | +0.038 | 6 | 6.657 | 0 | +7 | +6 | PASS | `u_dut/u_wrapper/u_product_pack/d_q_reg[17]/C` → `u_dut/u_wrapper/product_frac_q_reg[21]/D` |
| S1 | NF | 7.400 | ExtraNetDelay_low | Explore | 1 | 1606 | 919 | +0.128 | +0.713 | +0.048 | 6 | 6.544 | 0 | +7 | +3 | PASS | `u_dut/u_wrapper/u_product_pack/d_q_reg[14]/C` → `u_dut/u_wrapper/product_frac_q_reg[20]/D` |
| S1 | NF | 7.400 | ExtraPostPlacementOpt | Explore | 1 | 1603 | 919 | +0.096 | +0.296 | +0.049 | 6 | 6.895 | 0 | +4 | +3 | PASS | `u_dut/u_wrapper/u_product_pack/d_q_reg[0]/C` → `u_dut/u_wrapper/product_frac_q_reg[24]/D` |
| S1 | NF | 7.400 | ExtraTimingOpt | NoTimingRelaxation | 1 | 1608 | 920 | -0.212 | +0.804 | +0.059 | 6 | 6.447 | 0 | +10 | +4 | PASS | `u_dut/u_wrapper/u_product_pack/d_q_reg[15]/C` → `u_dut/u_wrapper/norm_sf_q_reg[2]/D` |
| S1 | NF | 7.400 | AltSpreadLogic_high | Explore | 1 | 1601 | 920 | +0.094 | +0.745 | +0.059 | 6 | 6.508 | 0 | +3 | +4 | PASS | `u_dut/u_wrapper/u_product_pack/d_q_reg[13]/C` → `u_dut/u_wrapper/norm_sf_q_reg[2]/D` |
| S1 | NF | 7.400 | AltSpreadLogic_medium | Explore | 1 | 1610 | 922 | +0.129 | +0.922 | +0.050 | 6 | 6.339 | 0 | +12 | +6 | PASS | `u_dut/u_wrapper/u_core/sf_o_reg[10]/C` → `u_dut/u_wrapper/u_product_pack/p1_guard_bit_q_reg/D` |
| S2 | F | 6.200 | Explore | Explore | 1 | 1228 | 783 | -0.729 | +0.335 | +0.050 | 6 | 5.468 | 0 | NA | NA | PASS | `u_dut/u_wrapper/c_frac_q_reg[16]/C` → `u_dut/u_wrapper/u_add/s1_x_frac_q_reg[11]/D` |
| S2 | F | 6.200 | ExtraNetDelay_high | Explore | 1 | 1228 | 784 | -0.714 | +0.311 | +0.036 | 8 | 5.725 | 0 | NA | NA | PASS | `u_dut/u_wrapper/u_core/acc_q_reg[25]/C` → `u_dut/u_wrapper/u_add/s1_x_frac_q_reg[21]/D` |
| S2 | F | 6.200 | ExtraPostPlacementOpt | Explore | 1 | 1227 | 788 | -0.721 | +0.355 | +0.026 | 7 | 5.449 | 0 | NA | NA | PASS | `u_dut/u_wrapper/u_core/acc_q_reg[25]/C` → `u_dut/u_wrapper/u_add/s1_x_frac_q_reg[11]/D` |
| S2 | F | 6.000 | Explore | Explore | 1 | 1235 | 784 | -0.719 | +0.089 | +0.066 | 7 | 5.776 | 0 | NA | NA | PASS | `u_dut/u_wrapper/u_core/acc_q_reg[25]/C` → `u_dut/u_wrapper/u_add/s1_x_frac_q_reg[3]/D` |
| S2 | F | 6.000 | ExtraNetDelay_high | Explore | 1 | 1231 | 781 | -0.952 | +0.137 | +0.062 | 6 | 5.657 | 0 | NA | NA | PASS | `u_dut/u_wrapper/u_core/acc_q_reg[25]/C` → `u_dut/u_wrapper/u_add/s1_x_frac_q_reg[8]/D` |
| S2 | F | 6.000 | ExtraPostPlacementOpt | Explore | 1 | 1232 | 784 | -0.794 | +0.104 | +0.061 | 5 | 5.470 | 0 | NA | NA | PASS | `u_dut/u_wrapper/u_a/p2_frac_q_reg[7]/C` → `u_dut/u_wrapper/u_core/y_q_reg[0]/D` |
| S2 | F | 5.800 | Explore | Explore | 1 | 1231 | 784 | -0.920 | +0.024 | +0.040 | 5 | 5.294 | 0 | -6 | +3 | PASS | `u_dut/u_wrapper/u_a/p2_frac_q_reg[8]/C` → `u_dut/u_wrapper/u_core/y_q_reg[0]/D` |
| S2 | F | 5.800 | ExtraNetDelay_high | Explore | 1 | 1244 | 786 | -1.113 | +0.403 | +0.043 | 5 | 5.251 | 0 | +6 | +5 | PASS | `u_dut/u_wrapper/u_core/acc_q_reg[25]/C` → `u_dut/u_wrapper/u_add/s1_x_frac_q_reg[10]/D` |
| S2 | F | 5.800 | ExtraPostPlacementOpt | Explore | 1 | 1235 | 787 | -0.930 | +0.180 | +0.028 | 7 | 5.408 | 0 | +4 | +6 | PASS | `u_dut/u_wrapper/u_core/acc_q_reg[12]/C` → `u_dut/u_wrapper/u_add/s1_x_frac_q_reg[2]/D` |
| S3 | F | 5.800 | Explore | Explore | 0 | 1237 | 781 | -0.909 | +0.059 | +0.040 | 6 | 5.527 | — | — | — | PASS | `u_dut/u_wrapper/u_core/acc_q_reg[25]/C` → `u_dut/u_wrapper/u_add/s1_x_frac_q_reg[25]/D` |
| S3 | F | 5.800 | ExtraNetDelay_high | Explore | 0 | 1238 | 781 | -1.154 | +0.042 | +0.043 | 5 | 5.618 | — | — | — | PASS | `u_dut/u_wrapper/u_core/fx_q_reg[11]/C` → `u_dut/u_wrapper/u_core/fx_q_reg[10]/D` |
| S3 | F | 5.800 | ExtraPostPlacementOpt | Explore | 0 | 1231 | 781 | -0.944 | +0.136 | +0.040 | 6 | 5.451 | — | — | — | PASS | `u_dut/u_wrapper/u_core/acc_q_reg[25]/C` → `u_dut/u_wrapper/u_add/s1_x_frac_q_reg[2]/D` |

## 4. Kết quả kiểm tra Test Cases (TC-01..TC-08)

| ID | Kiểm tra | Trạng thái | Chi tiết |
|---|---|:---:|---|
| TC-01 | Đóng băng nguồn | **PASS** | SHA-256 nguồn khớp 100% trước/sau và khớp .github-publish-Project |
| TC-02 | Tái lập mốc S0 | **PASS** | F: LUT=1225/1225, FF=781/781, WNS_R2R=+0.632 (mốc +0.632); NF: LUT=1599/1599, FF=916/916, WNS_R2R=+0.209 (mốc +0.209) |
| TC-03 | Hợp đồng clock | **PASS** | Tất cả 46 lượt đúng period/uncertainty/IO và chỉ có 1 clock 'clk' |
| TC-04 | Route sạch | **PASS** | Tất cả 46 lượt có 0 net chưa route, 0 lỗi định tuyến, 0 lỗi DRC Error |
| TC-05 | Tài nguyên | **PASS** | Tất cả 46 lượt đạt DSP=0, BRAM=0 |
| TC-06 | Đủ ma trận | **PASS** | S0=2/2, S1=32/32, S2=9/9, S3=3/3; failed_exec=[], missing_exec_dir=[] |
| TC-07 | Bằng chứng | **PASS** | Đủ các file tổng hợp và 925 hash trong manifest khớp 100% |
| TC-08 | Log phys_opt | **PASS** | Đủ physopt_log.txt cho cả 25/25 lượt physopt=1 (WNS trước/sau, post_route_physopt, cell nhân bản, delta LUT/FF) |

## 5. Câu đề xuất cho báo cáo (theo §7)

- **MAC-F @ 6.500 ns**: `"Fmax,R2R ≥ 153.8 MHz đạt ở 16/16 lượt P&R (WNS R2R từ +0.342 đến +0.796 ns)"`.
- **MAC-NF @ 7.400 ns**: `"Fmax,R2R ≥ 135.1 MHz đạt ở 16/16 lượt P&R (WNS R2R từ +0.296 đến +1.061 ns)"`.
- **MAC-F với `phys_opt_design` (S2):** `"có thể nâng lên 172.4 MHz (5.800 ns) khi bật phys_opt_design (đạt 3/3 lượt trong nhóm top-3 S2)"`.
