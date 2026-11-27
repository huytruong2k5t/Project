# Tổng hợp kết quả Plan 10 — Đo bổ sung cho `posit_mac_f_mo` (RTL khóa 1b4)

- Ngày tổng hợp: 2026-11-22
- Đối tượng đo: `posit_mac_f_mo` (`mo4` với `LANES=4` làm biến thể chính; kèm `mo1`/`mo2` cho M1/M2), dùng đúng RTL khóa trong [`releases/mac_f_mo_200mhz_20261121/`](../../releases/mac_f_mo_200mhz_20261121/) (**0 sửa đổi RTL**).
- Cổng nguồn **TC-0**: khớp **16/16** file trong `releases/mac_f_mo_200mhz_20261121/source.sha256.json`, **83/83** file trong `results/mac_f_mo_opt_20261120/source_sha256_before.json`, và **105/105** mục trong [`source_sha256.json`](source_sha256.json).

---

## 1. M1 — Fmax toàn thiết kế (`io_mode=A`, ngân sách I/O 2,5 / 0,5 ns)

Nguồn chi tiết: [`whole_design/summary.md`](whole_design/summary.md), [`whole_design/whole_design_summary.json`](whole_design/whole_design_summary.json).

- **Kết luận công bố cho `mo4` (`M1-C PASS`):** **Fmax toàn TK của `mo4` ≥ 142,9 MHz (`7,000 ns`), đạt 8/8 chiến lược** (`PLACE_SET × route_for_place × po0`). Ngang bằng Fmax toàn TK của lõi `MAC-F` gốc (`142,9 MHz`, `7,000 ns`, Default/Default, `WNS_all = +0,045 ns`).

| Thiết kế | Chu kỳ công bố (ns) | Fmax toàn TK (MHz) | Độ ổn định / Cấu hình | `WNS_all` (ns) [min / median / max] | Ghi chú |
|---|---:|---:|---|---|---|
| `MAC-F` (`posit_mac_f`) | 7,000 | **142,9** | Default/Default, `io_mode=A` | +0,045 | Mốc tham chiếu |
| `mo1` (`LANES=1`, G3) | 6,800 | **147,1** | Default/Default (`po0`) | +0,018 | Đơn điệu (`6,8..7,6 ns` PASS) |
| `mo2` (`LANES=2`, G3) | 7,000 | **142,9** | Default/Default (`po0`) | +0,240 | Đơn điệu (`7,0..7,6 ns` PASS) |
| **`mo4` (`LANES=4`, G1+G2)** | **7,000** | **142,9** | **8/8 chiến lược `PLACE_SET`** | **+0,026 / +0,031 / +0,248** | G1 `P*=7,000 ns` đơn điệu; @ `7,200 ns`: **8/8** (`+0,103 / +0,190 / +0,423`) |

- **M1-A (`PASS`):** `G1` không có lượt `5,0 ns`; lượt kiểm tra `G0` (`mo4_5p000_A_Default_Explore_po0`) khớp signoff với `LUT = 1.695` (`ref 1.695`), `FF = 1.648` (`ref 1.648`), `DSP = 0`, `BRAM = 0`, `WNS_R2R = +0,070 ns` (`ref +0,070 ns`), `WNS_all = -1,912 ns`.
- **M1-B (`PASS`):** 44/44 lượt (`G0` + `G1` + `G2` + `G3`) đều có `DSP = 0`, `BRAM = 0`, `unrouted_nets = 0`, `DRC = 0`, đúng hợp đồng `io_mode=A` và `po0`.
- **M1-D (`PASS`):** Toàn bộ **16/16 lượt G2** đều có đường găng toàn TK loại **`reg→out`** (`in→out=0`, `in→reg=0`, `reg→reg=0`), đều kết thúc tại cổng ra `in_ready` (xuất phát từ `busy_q_reg_rep/C` 12× hoặc `wr_ptr_q_reg[*]/C` 4×). Lưu ý: đường `cfg_n/rst_n → in_ready` (`in→out`) không phải đường găng trên Artix-7 dưới ngân sách `2,5/0,5 ns`; chính đường `busy_q/wr_ptr → in_ready` (`reg→out`) giới hạn Fmax toàn TK quanh `7,0 ns`.

---

## 2. M2 — Độ phủ cấu trúc & chức năng đa làn (`rtl/mac_f_mo/*.sv`, WSL Verilator)

Nguồn chi tiết: [`coverage/summary.md`](coverage/summary.md), [`coverage/coverage_summary.json`](coverage/coverage_summary.json), [`docs/waivers_mac_f_mo_coverage.md`](../../docs/waivers_mac_f_mo_coverage.md).

- **Khối lượng mô phỏng (`0` sai lệch ở mọi lượt):** mỗi cấu hình `LANES ∈ {1, 2, 4}` chạy đủ `T2..T10` theo số GD chuẩn Plan 6 (**2.166.348 GD**) cộng thêm `T_COV_EXT` (**17.600 GD** cho `L1`, **18.800 GD** cho `L2`, **21.200 GD** cho `L4`) để đóng bin reset đang bay (`k = 1..LANES` và `k >= LANES+2`) cùng backpressure dài `55/90` chu kỳ. Phạm vi chỉ tính 11 file `rtl/mac_f_mo/*.sv` (không có `_smoke_r1/`).

| Cấu hình | Line thô (%) | Branch thô (%) | Toggle thô (%) | Line sau waiver | Branch sau waiver | Toggle sau waiver | Trạng thái `M2-S` |
|---|---:|---:|---:|---:|---:|---:|:---:|
| `LANES=1` | 96,73% (148/153) | 99,04% (103/104) | 98,13% (3.665/3.735) | **100,00%** | **100,00%** | **98,13%** | **PASS** |
| `LANES=2` | 96,88% (155/160) | 99,09% (109/110) | 98,14% (3.755/3.826) | **100,00%** | **100,00%** | **98,14%** | **PASS** |
| `LANES=4` | 96,88% (155/160) | 99,09% (109/110) | 98,18% (3.935/4.008) | **100,00%** | **100,00%** | **98,18%** | **PASS** |
| **Hợp nhất (1/2/4)** | **97,25%** (248/255) | **99,42%** (171/172) | **98,59%** (5.857/5.941) | **100,00%** | **100,00%** | **98,59%** | **PASS** |

- **Waiver (5 mục `v_line`/`v_branch`, `0` waiver `v_toggle`):** gồm `mac_f_mo_wrapper.sv:555` (nhánh `else if (meta_sync2)` sau `if (!meta_sync2)` trong `synthesis translate_off`), `posit_pack_prepare_mo.sv:123` (`offset_ge_30`), `posit_pack_finish_mo.sv:67,71,75` (`NORM_MAX`, `NORM_MIN`, `default:`): chứng minh trực tiếp từ `posit_add_mo.sv:261-266` rằng trong miền bình thường `-240 <= sf <= 239`, `offset <= 29` luôn đúng (`239 >> 3 = 29`) nên `offset_ge_30` luôn bằng 0 và `special_sel` chỉ nhận `3'd0..3'd4`.
- **Độ phủ chức năng đa làn (`M2-F PASS`):** đạt **100 %** mọi bin yêu cầu:
  - `LANES=1`: **29/29** bin đạt (non-reset min `255` ≥ 100, reset min `30` ≥ 20).
  - `LANES=2`: **54/54** bin đạt (non-reset min `1.179` ≥ 100, reset min `30` ≥ 20).
  - `LANES=4`: **100/100** bin đạt (non-reset min `666` ≥ 100, reset min `30` ≥ 20).

---

## 3. M3 — Mô phỏng timing sau route (`timesim + SDF slow/max`) @ 200 MHz (`5,0 ns`)

Nguồn chi tiết: [`timesim/summary.md`](timesim/summary.md), [`timesim/timesim_summary.json`](timesim/timesim_summary.json).

- **Thực thi trên Questa 25.1 (`vopt +maxdelays`, `vsim -c -t 1ps`)** với netlist `write_verilog -mode timesim` và SDF `slow/max` nguyên bản của Vivado 2026.1 (chỉ đóng 3 dấu `)` thiếu ở EOF trong `questa_run/` do lỗi `write_sdf`, giữ 100 % tuple trễ và tên instance nguyên bản). Lý do không dùng `xsim` 2026.1 làm engine nghiệm thu: `xsim` 2026.1 mắc lỗi gán nhầm `INTERCONNECT` giữa các instance trùng tên lá và lỗi `CARRY4` vector-specify hủy nhầm sự kiện `CI->O` gây sai cả ở `20 ns / 50 MHz` dù `0` vi phạm timing.

| Checkpoint | WNS R2R (ns) | Tải (`20.000` GD) | `n_in / n_out` | X/Z | Vi phạm `$setup`/`$hold` | Khớp REF & SHA-256 |
|---|---:|:---:|---:|---:|---:|:---:|
| `AltSpreadLogic_high/Explore` | +0,001 | `W1` (`n=12`) | 20.000 / 20.000 | 0 | 0 | **PASS** (`9c317dfe...`) |
| `AltSpreadLogic_high/Explore` | +0,001 | `W2` (`n∈0..12`) | 20.000 / 20.000 | 0 | 0 | **PASS** (`b21232a6...`) |
| `AltSpreadLogic_high/Explore` | +0,001 | `W3` (`out_ready` 70 %) | 20.000 / 20.000 | 0 | 0 | **PASS** (`d88745ac...`) |
| `Default/Explore` | +0,070 | `W1` (`n=12`) | 20.000 / 20.000 | 0 | 0 | **PASS** (`9c317dfe...`) |
| `Default/Explore` | +0,070 | `W2` (`n∈0..12`) | 20.000 / 20.000 | 0 | 0 | **PASS** (`b21232a6...`) |
| `Default/Explore` | +0,070 | `W3` (`out_ready` 70 %) | 20.000 / 20.000 | 0 | 0 | **PASS** (`d88745ac...`) |

- **M3-A (`PASS`) & M3-B (`PASS`):** 6/6 lượt khớp từng bit và SHA-256 với REF (`W1`/`W2` khớp SHA Plan 7; `W3` khớp `ref_rtl_f/ref_W3.txt`), 0 X/Z, 0 vi phạm `$setup`/`$hold`.
- **Kiểm tra âm tính ép xung `4,0 ns` (`250 MHz`, `default_explore`, `500` GD):** bắt được **4.333** vi phạm `$setup`/`$hold` (`M3-NEG PASS`), xác nhận trễ SDF và bộ kiểm tra timing hoạt động thực chất.

---

## 4. M4 — Benchmark ứng dụng đo chính xác theo chu kỳ trên `mo4` (`LANES=4`, @ `5,0 ns`)

Nguồn chi tiết: [`app/summary.md`](app/summary.md), [`app/app_summary.json`](app/app_summary.json). So sánh với REF `posit_mac_f` (`cfg_ops=1`) chạy ở Fmax signoff `172,41 MHz` (`5,8 ns`).

### M4-A: Lọc FIR 32 hệ số (`1.024` mẫu đầu ra, `32.768` MAC mỗi `K`)

| `K` xen kẽ | Chu kỳ `mo4` | Thời gian (µs/mẫu @ 5,0 ns) | Tốc độ vs MAC-F (`3,3465 µs/mẫu` @ 172,41 MHz) | SNR (dB) | Sai lệch vs REF |
|---:|---:|---:|---:|---:|---:|
| 1 | 689.125 | **3,3649** | **1,00×** | 72,4444 | 0 |
| 2 | 344.679 | **1,6830** | **1,99×** | 72,4444 | 0 |
| 4 | 172.783 | **0,8437** | **3,97×** | 72,4444 | 0 |
| 8 | 87.722 | **0,4283** | **7,82×** | 72,4444 | 0 |

- **Ghi chú minh bạch SNR (`m4a_ok = false` theo ngưỡng cứng):** trên cửa sổ gốc `257` mẫu của `scripts/run_app_benchmarks.py`, cả REF `posit_mac_f` và `mo4` đạt **`72,5084 dB`** (`|Δ| = 0,0084 ≤ 0,05 dB`). Khi kéo dài đúng công thức tuần hoàn chu kỳ `100` lên `1.024` mẫu, SNR của **cả hai** bộ REF `posit_mac_f` và `mo4` cùng dịch chuyển về **`72,4444 dB`** (`0` sai lệch bit giữa `mo4` và REF trên toàn bộ `32.768 × 4` phép MAC; `|72,4444 - 72,5| = 0,0556 dB > 0,05` nên giữ `m4a_ok = false` một cách trung thực).

### M4-B: Tích vô hướng NN 128 chiều (`200` vectơ, `25.600` MAC mỗi `K`) — **PASS**

| `K` xen kẽ | Chu kỳ `mo4` | Thời gian (µs/tích @ 5,0 ns) | Tốc độ vs MAC-F (`13,2586 µs/tích` @ 172,41 MHz) | `P50_rel` | `P95_rel` | Sai lệch vs REF |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 533.982 | **13,3495** | **0,99×** | 1,812e-4 | **5,664e-4** | 0 |
| 4 | 135.219 | **3,3805** | **3,92×** | 1,812e-4 | **5,664e-4** | 0 |
| 8 | 69.318 | **1,7329** | **7,65×** | 1,812e-4 | **5,664e-4** | 0 |

Với `K = 1` (tuần tự phụ thuộc chặt), `mo4` đạt ~`1×` hiệu năng MAC-F dù tăng xung từ `172,41` lên `200 MHz` vì độ trễ mỗi phép cộng dồn là `11` vs `10` chu kỳ; khi xen kẽ `K ≥ LANES` (`K = 4` hoặc `K = 8`), `mo4` khai thác đủ 4 làn nhân và pipeline 11 tầng, tăng tốc **`3,97× / 7,82×`** ở FIR32 và **`3,92× / 7,65×`** ở NN128.
