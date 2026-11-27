# Tổng hợp S4: Xác nhận Fmax,R2R chính thức 172,4 MHz (5,8 ns) cho MAC-F

- Ngày tạo: 2026-11-20 04:21:52
- Công cụ & cấu hình: `Vivado v2026.1 (64-bit)`, part `xc7a35tcpg236-1`, OOC, `-max_dsp 0 -max_bram 0`, `general.maxThreads 4`, luồng chuẩn `physopt = 0`
- Thư mục bằng chứng: `results/pnr_sweep_s4_20261120`
- Số luồng song song mỗi nhóm: S4a: `--jobs 2`, S4b: `--jobs 2`. **Lưu ý:** kết quả timing không phụ thuộc `--jobs`, nhưng `runtime_s` thì có — **không so sánh thời gian chạy giữa các nhóm**.
- **Độ lệch chuẩn & phương pháp:** dùng **độ lệch chuẩn mẫu** (`statistics.stdev`, `n − 1`); `place_design` không có tùy chọn seed (`quét đa chiến lược`); `PLACE_SET` gồm 8 chiến lược (`Default, Explore, ExtraNetDelay_high, ExtraNetDelay_low, ExtraPostPlacementOpt, ExtraTimingOpt, AltSpreadLogic_high, AltSpreadLogic_medium`).

## 1. Kết quả S4a — MAC-F @ 5,800 ns (172,41 MHz), đủ 8 chiến lược (`physopt = 0`)

| Lõi | Chu kỳ (ns) | `physopt` | Đạt / Tổng | Tỉ lệ đạt | WNS R2R Min (ns) | Median (ns) | Max (ns) | Std mẫu (ns) | Dải LUT | Dải FF |
|---|---:|:---:|---:|---:|---:|---:|---:|---:|---|---|
| MAC-F | 5.800 | 0 | 8/8 | 100.0% | +0.042 | +0.078 | +0.201 | 0.056 | 1231–1243 | 781 |

### 1.1 Đường găng R2R của 8 lượt S4a (TC-11)

| Place | Route | LUT | FF | WNS R2R (ns) | WHS R2R (ns) | Levels | Datapath (ns) | Pass | Đường găng R2R (`start -> end`) |
|---|---|---:|---:|---:|---:|---:|---:|:---:|---|
| Default | Explore | 1234 | 781 | +0.080 | +0.040 | 7 | 5.506 | PASS | `u_dut/u_wrapper/u_core/acc_q_reg[25]/C` → `u_dut/u_wrapper/u_add/s1_x_frac_q_reg[25]/D` |
| Explore | Explore | 1237 | 781 | +0.059 | +0.040 | 6 | 5.527 | PASS | `u_dut/u_wrapper/u_core/acc_q_reg[25]/C` → `u_dut/u_wrapper/u_add/s1_x_frac_q_reg[25]/D` |
| ExtraNetDelay_high | Explore | 1238 | 781 | +0.042 | +0.043 | 5 | 5.618 | PASS | `u_dut/u_wrapper/u_core/fx_q_reg[11]/C` → `u_dut/u_wrapper/u_core/fx_q_reg[10]/D` |
| ExtraNetDelay_low | Explore | 1243 | 781 | +0.201 | +0.055 | 2 | 5.056 | PASS | `u_dut/u_wrapper/u_pack/meta_sync2_reg/C` → `u_dut/u_wrapper/u_add/s2_x_frac_q_reg[12]/CE` |
| ExtraPostPlacementOpt | Explore | 1231 | 781 | +0.136 | +0.040 | 6 | 5.451 | PASS | `u_dut/u_wrapper/u_core/acc_q_reg[25]/C` → `u_dut/u_wrapper/u_add/s1_x_frac_q_reg[2]/D` |
| ExtraTimingOpt | NoTimingRelaxation | 1236 | 781 | +0.076 | +0.042 | 8 | 5.582 | PASS | `u_dut/u_wrapper/c_frac_q_reg[4]/C` → `u_dut/u_wrapper/u_add/s1_x_frac_q_reg[6]/D` |
| AltSpreadLogic_high | Explore | 1236 | 781 | +0.138 | +0.047 | 7 | 5.531 | PASS | `u_dut/u_wrapper/c_frac_q_reg[11]/C` → `u_dut/u_wrapper/u_add/s1_x_frac_q_reg[2]/D` |
| AltSpreadLogic_medium | Explore | 1240 | 781 | +0.043 | +0.036 | 7 | 5.617 | PASS | `u_dut/u_wrapper/u_core/sf_o_reg[0]/C` → `u_dut/u_wrapper/u_add/s1_x_frac_q_reg[8]/D` |

- **Cặp `start → end` xuất hiện ≥ 2 lần:** `u_dut/u_wrapper/u_core/acc_q_reg[25]/C` → `u_dut/u_wrapper/u_add/s1_x_frac_q_reg[25]/D` (2 lần).

## 2. Khảo sát dư địa S4b (tham khảo) và S4c (nếu kích hoạt)

- **Top 3 chiến lược tốt nhất từ S4a (chọn theo WNS R2R):** `ExtraNetDelay_low/Explore`, `AltSpreadLogic_high/Explore`, `ExtraPostPlacementOpt/Explore`.

| Chu kỳ S4b (ns) | Fmax tương ứng (MHz) | Đạt / Tổng | WNS R2R Min (ns) | Median (ns) | Max (ns) | Std mẫu (ns) |
|---:|---:|---:|---:|---:|---:|---:|
| 5.600 | 178.57 | 1/3 | -0.154 | -0.051 | +0.153 | 0.156 |
| 5.400 | 185.19 | 1/3 | -0.281 | -0.220 | +0.042 | 0.172 |

- **Nhận xét S4b (chỉ tham khảo, không dùng công bố):** tại `5,400 ns` (`185,19 MHz`) vẫn còn 1/3 lượt đạt → **chưa phải trần** đo được.
- **S4c (`6,000 ns`):** không chạy (S4a đạt `8/8 ≥ 6/8` theo §11.2).

## 3. Bảng kết quả chi tiết toàn bộ các lượt chạy S4

| Nhóm | Lõi | Chu kỳ (ns) | Place | Route | `po` | LUT | FF | WNS toàn TK | WNS R2R | WHS R2R | Levels | Datapath (ns) | Pass R2R | Đường găng R2R (`start -> end`) |
|---|---|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---:|:---:|---|
| S4a | F | 5.800 | Default | Explore | 0 | 1234 | 781 | -1.190 | +0.080 | +0.040 | 7 | 5.506 | PASS | `u_dut/u_wrapper/u_core/acc_q_reg[25]/C` → `u_dut/u_wrapper/u_add/s1_x_frac_q_reg[25]/D` |
| S4a | F | 5.800 | Explore | Explore | 0 | 1237 | 781 | -0.909 | +0.059 | +0.040 | 6 | 5.527 | PASS | `u_dut/u_wrapper/u_core/acc_q_reg[25]/C` → `u_dut/u_wrapper/u_add/s1_x_frac_q_reg[25]/D` |
| S4a | F | 5.800 | ExtraNetDelay_high | Explore | 0 | 1238 | 781 | -1.154 | +0.042 | +0.043 | 5 | 5.618 | PASS | `u_dut/u_wrapper/u_core/fx_q_reg[11]/C` → `u_dut/u_wrapper/u_core/fx_q_reg[10]/D` |
| S4a | F | 5.800 | ExtraNetDelay_low | Explore | 0 | 1243 | 781 | -1.006 | +0.201 | +0.055 | 2 | 5.056 | PASS | `u_dut/u_wrapper/u_pack/meta_sync2_reg/C` → `u_dut/u_wrapper/u_add/s2_x_frac_q_reg[12]/CE` |
| S4a | F | 5.800 | ExtraPostPlacementOpt | Explore | 0 | 1231 | 781 | -0.944 | +0.136 | +0.040 | 6 | 5.451 | PASS | `u_dut/u_wrapper/u_core/acc_q_reg[25]/C` → `u_dut/u_wrapper/u_add/s1_x_frac_q_reg[2]/D` |
| S4a | F | 5.800 | ExtraTimingOpt | NoTimingRelaxation | 0 | 1236 | 781 | -0.980 | +0.076 | +0.042 | 8 | 5.582 | PASS | `u_dut/u_wrapper/c_frac_q_reg[4]/C` → `u_dut/u_wrapper/u_add/s1_x_frac_q_reg[6]/D` |
| S4a | F | 5.800 | AltSpreadLogic_high | Explore | 0 | 1236 | 781 | -0.989 | +0.138 | +0.047 | 7 | 5.531 | PASS | `u_dut/u_wrapper/c_frac_q_reg[11]/C` → `u_dut/u_wrapper/u_add/s1_x_frac_q_reg[2]/D` |
| S4a | F | 5.800 | AltSpreadLogic_medium | Explore | 0 | 1240 | 781 | -1.040 | +0.043 | +0.036 | 7 | 5.617 | PASS | `u_dut/u_wrapper/u_core/sf_o_reg[0]/C` → `u_dut/u_wrapper/u_add/s1_x_frac_q_reg[8]/D` |
| S4b | F | 5.600 | ExtraNetDelay_low | Explore | 0 | 1237 | 781 | -1.282 | -0.051 | +0.036 | 7 | 5.508 | FAIL | `u_dut/u_wrapper/c_frac_q_reg[8]/C` → `u_dut/u_wrapper/u_add/s1_x_frac_q_reg[22]/D` |
| S4b | F | 5.600 | AltSpreadLogic_high | Explore | 0 | 1247 | 781 | -1.374 | -0.154 | +0.020 | 7 | 5.510 | FAIL | `u_dut/u_wrapper/u_core/acc_q_reg[25]/C` → `u_dut/u_wrapper/u_add/s1_x_frac_q_reg[18]/D` |
| S4b | F | 5.600 | ExtraPostPlacementOpt | Explore | 0 | 1245 | 781 | -1.227 | +0.153 | +0.034 | 4 | 5.054 | PASS | `u_dut/u_wrapper/u_core/fx_q_reg[2]/C` → `u_dut/u_wrapper/u_core/t1_scale_reg[0]/D` |
| S4b | F | 5.400 | ExtraNetDelay_low | Explore | 0 | 1247 | 781 | -1.366 | -0.220 | +0.067 | 6 | 5.526 | FAIL | `u_dut/u_wrapper/core_sf_inc_q_reg[3]/C` → `u_dut/u_wrapper/u_add/s1_x_frac_q_reg[9]/D` |
| S4b | F | 5.400 | AltSpreadLogic_high | Explore | 0 | 1254 | 781 | -1.335 | +0.042 | +0.048 | 5 | 5.216 | PASS | `u_dut/u_wrapper/u_core/sf_o_reg[1]/C` → `u_dut/u_wrapper/u_add/s1_clamped_q_reg/D` |
| S4b | F | 5.400 | ExtraPostPlacementOpt | Explore | 0 | 1245 | 781 | -1.319 | -0.281 | +0.051 | 8 | 5.466 | FAIL | `u_dut/u_wrapper/c_frac_q_reg[5]/C` → `u_dut/u_wrapper/u_add/s1_x_frac_q_reg[3]/D` |

## 4. Kết quả kiểm tra Test Cases (TC-01, TC-03..TC-11)

| ID | Kiểm tra | Trạng thái | Chi tiết |
|---|---|:---:|---|
| TC-01 | Đóng băng nguồn | **PASS** | SHA-256 nguồn khớp 100% trước/sau và khớp .github-publish-Project |
| TC-03 | Hợp đồng clock | **PASS** | Tất cả 14 lượt đúng period/uncertainty/IO và chỉ có 1 clock 'clk' |
| TC-04 | Route sạch | **PASS** | Tất cả 14 lượt có 0 net chưa route, 0 lỗi định tuyến, 0 lỗi DRC Error |
| TC-05 | Tài nguyên | **PASS** | Tất cả 14 lượt đạt DSP=0, BRAM=0 |
| TC-06 | Đủ ma trận | **PASS** | S4a=8/8 (đạt 8/8), S4b=6/6, S4c=bỏ qua (S4a >= 6/8); failed_exec=[], missing_exec_dir=[] |
| TC-07 | Bằng chứng | **PASS** | Đủ các file tổng hợp và 282 hash trong manifest khớp 100% |
| TC-08 | Log phys_opt | **PASS** | N/A — S4 chạy 100% luồng chuẩn physopt=0 (0 lượt physopt=1) |
| TC-09 | Tái lập S3 | **PASS** | Explore: LUT=1237/1237, FF=781/781, WNS=+0.059 (ref +0.059); ExtraNetDelay_high: LUT=1238/1238, FF=781/781, WNS=+0.042 (ref +0.042); ExtraPostPlacementOpt: LUT=1231/1231, FF=781/781, WNS=+0.136 (ref +0.136) |
| TC-10 | Vệ sinh runner | **PASS** | 0 thư mục rác (-p/, appdata/, localappdata/, tmp/) trong cả 14 thư mục lượt chạy |
| TC-11 | Đường găng S4a | **PASS** | Đủ 8/8 đường găng + level; lặp >= 2 lần: u_dut/u_wrapper/u_core/acc_q_reg[25]/C -> u_dut/u_wrapper/u_add/s1_x_frac_q_reg[25]/D (2 lần) |

## 5. Đề xuất công bố theo quy tắc §11.4

- **Công bố chính thức:** `"Fmax,R2R ≥ 172,4 MHz (5,8 ns), đạt ở 8/8 chiến lược đặt với luồng chuẩn (không phys_opt), WNS R2R +0.042 … +0.201 ns (trung vị +0.078 ns, độ lệch chuẩn mẫu 0.056 ns)."` **Đây là Fmax chính thức.**
- **Ghi chú S4b:** `chưa phải trần` (vẫn đạt ở 5,400 ns; S4b chỉ dùng tham khảo, không dùng công bố).
