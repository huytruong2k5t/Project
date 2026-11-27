# Tổng hợp Plan 7: Đo công suất thống nhất bằng SAIF từ mô phỏng netlist sau route @ 100 MHz

- Ngày tạo: 2026-11-21 15:53:10
- Số giao dịch mỗi tải (`W1`: `n=12`, `W2`: `n∈0..12`): `N = 20000` (luồng bão hòa `in_valid=1`, `out_ready=1`; `cfg_ops` buộc `= 1` trên `f`).
- Phương pháp đo công suất chi tiết (`≤ 0,1 mW`): Vivado 2026.1 giấy phép Basic không mở khóa `report_power -xpe` (`WARNING: [Power 33-737]`), nên script Tcl bật `set_units -power mW` và xuất `report_power -format xml` (độ phân giải **`0,001 mW`**) kèm `.rpt` và `.rpx`.
- Chuẩn hóa định danh escaped trong SAIF (`xsim` 2026.1): `xsim` xuất định danh Verilog escaped (`\\<body>\ `) dưới dạng double-escape; script `syn/power_saif_mac.tcl` giữ nguyên bản thô `${wl}_raw.saif` và chuẩn hóa phần tên thành `${wl}.saif` (không thay đổi bất kỳ giá trị `T0/T1/TX/TZ/TB/TC` nào) trước khi chạy `read_saif`.
- Hiệu chỉnh số tham chiếu `TC-P5` từ [sim/summary.md](../mac_f_mo_200mhz_signoff_20261121/sim/summary.md) của Plan 6: mỗi chế độ `T9_n12` / `T9_rnd` chạy `100.000` GD (nên `C/N = dut_cycles / 100.000`, thay cho con số chia `200.000` ghi nhầm trong nháp Plan 7 §3.2).
- Giới hạn phép đo: SAIF xuất từ mô phỏng chức năng netlist (`write_verilog -mode funcsim`, không SDF) nên **không có glitch**; cả 4 lõi dùng cùng phương pháp nên so sánh tương đối giữa `f` và `mo1/mo2/mo4` hoàn toàn công bằng.

## 1. Bảng công bố năng lượng SAIF (`TC-P7`, @ 100 MHz, 10 ns/chu kỳ)

> Công thức: `E/MAC (nJ) = P_dyn (mW) × (C × 10 ns) / N / 1000`. Tỉ lệ `so với f` < 1,00× nghĩa là tiết kiệm năng lượng hơn `f`.

| Lõi | Tải | Cửa sổ `C` (cyc) | `C/N` | `P_dyn` (mW) | Clocks (mW) | Slice Logic (mW) | Signals (mW) | `E/MAC` (nJ) | Tỉ lệ vs `f` | Nets Matched | Confidence |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|:---:|
| `f` | `W1` | 360,820 | 18.041 | **4.7** | 2.10 | 1.36 | 1.36 | **0.853** | 1.000× | 100.0% | High |
| `mo1` | `W1` | 180,832 | 9.042 | **9.0** | 4.25 | 2.27 | 2.62 | **0.818** | 0.959× | 100.0% | High |
| `mo2` | `W1` | 92,609 | 4.630 | **14.8** | 5.26 | 4.57 | 5.09 | **0.687** | 0.805× | 100.0% | High |
| `mo4` | `W1` | 48,142 | 2.407 | **24.5** | 6.31 | 8.57 | 9.75 | **0.591** | 0.693× | 100.0% | High |
| `f` | `W2` | 337,452 | 16.873 | **4.7** | 2.10 | 1.34 | 1.36 | **0.794** | 1.000× | 100.0% | High |
| `mo1` | `W2` | 157,464 | 7.873 | **9.5** | 4.28 | 2.43 | 2.87 | **0.748** | 0.942× | 100.0% | High |
| `mo2` | `W2` | 82,545 | 4.127 | **15.5** | 5.31 | 4.82 | 5.44 | **0.639** | 0.805× | 100.0% | High |
| `mo4` | `W2` | 44,356 | 2.218 | **25.0** | 6.33 | 8.78 | 10.03 | **0.555** | 0.700× | 100.0% | High |

- **So sánh trực tiếp `mo4` vs MAC-F gốc (`f`, `ops=1`, cùng SAIF netlist @ 100 MHz):** Với tải `W1` (`n=12`), `f` tiêu thụ `4.7 mW` × `18.041 cyc/MAC` = **`0.853 nJ/MAC`**, còn `mo4` tiêu thụ `24.5 mW` × `2.407 cyc/MAC` = **`0.591 nJ/MAC`** (**0.693×**, tương ứng `-30.7%`). Với tải `W2` (`n` ngẫu nhiên `0..12`), `f` = **`0.794 nJ/MAC`** và `mo4` = **`0.555 nJ/MAC`** (**0.700×**, `-30.0%`).

## 2. Chẩn đoán vectorless 3 cột (`TC-P6`)

| Lõi | Vectorless cũ (mW) | Vectorless mới trên checkpoint hiện tại (mW) | SAIF `W1` (mW) | Ghi chú Slice Logic / Signals (cũ → mới → SAIF W1) |
|---|---:|---:|---:|---|
| `f` | 4.0 | 3.5 | **4.7** | Clocks: 2.0→1.89→2.10; Logic: < 1.0→0.99→1.36; Signals: < 1.0→0.74→1.36 |
| `mo1` | 22.0 | 21.8 | **9.0** | Clocks: 5.0→5.38→4.25; Logic: 9.0→8.51→2.27; Signals: 8.0→7.96→2.62 |
| `mo2` | 27.0 | 27.3 | **14.8** | Clocks: 6.0→6.37→5.26; Logic: 11.0→10.63→4.57; Signals: 10.0→10.37→5.09 |
| `mo4` | 29.0 | 28.8 | **24.5** | Clocks: 6.0→6.45→6.31; Logic: 11.0→11.18→8.57; Signals: 11.0→11.27→9.75 |

- **Nhận xét chẩn đoán (`TC-P6`):** Với cùng tải `W1`, cả khác biệt checkpoint/luồng (`4.0 → 3.5 mW` ở vectorless) lẫn ước lượng hoạt động mặc định của vectorless (`3.5 → 4.7 mW` khi gắn SAIF `W1`, so với `mo1`: `22.0 → 21.8 → 9.0 mW`) đều đóng góp vào chênh lệch trước đây.

## 3. Kết quả kiểm tra Test Cases (`TC-A`, `TC-P0`..`TC-P8`)

| ID | Kiểm tra | Trạng thái | Chi tiết |
|---|---|:---:|---|
| TC-A | Cổng nguồn (SHA-256) | **PASS** | rel16=16/16, before83=83/83, out_dir=53/53 |
| TC-P0 | Checkpoint f mới (P0) | **PASS** | LUT=1221 (mốc 1221±10), FF=781/781, DSP=0, BRAM=0, WNS_R2R=+3.524 ns, unrouted=0, DRC=0 |
| TC-P1 | Chất lượng SAIF (match ≥ 90%, Conf ≠ Low) | **PASS** | Cả 8/8 lượt đạt (min match = 100.0%) |
| TC-P2 | Mô phỏng netlist đủ 20000 GD, 0 X/Z | **PASS** | 8/8 lượt n_in=n_out=20000, sạch X/Z |
| TC-P3 | Kết quả 4 lõi giống nhau từng bit | **PASS** | W1: SHA-256 trùng khớp 4/4 lõi (9c317dfe7a27...); W2: SHA-256 trùng khớp 4/4 lõi (b21232a61584...) |
| TC-P4 | Đúng số làn mul_iter_core* | **PASS** | mo1=1/1, mo2=2/2, mo4=4/4 |
| TC-P5 | Bão hòa C/N khớp Verilator (±10%) | **PASS** | Cả 8/8 điểm nằm trong ±10% so với bảng T9 hiệu chỉnh (/100k); sai lệch tối đa = 0.17% |
| TC-P6 | Chẩn đoán vectorless 3 cột | **PASS** | f: old=4.0→new=3.5→SAIF_W1=4.7 mW | mo1: old=22.0→new=21.8→SAIF_W1=9.0 mW | mo2: old=27.0→new=27.3→SAIF_W1=14.8 mW | mo4: old=29.0→new=28.8→SAIF_W1=24.5 mW |
| TC-P7 | Bảng công bố đầy đủ | **PASS** | summary.md và summary.csv sinh hoàn toàn từ dữ liệu XML/SAIF và xsim thực đo |
| TC-P8 | Bằng chứng, manifest & log | **PASS** | source_sha256=53/53, manifest=194 files, logs_ok=True |

## 4. Dòng xuất nguyên văn từ xsim (`POWER_TB`)

```text
POWER_TB variant=f workload=W1 n_in=20000 n_out=20000 window_cycles=360820
POWER_TB variant=f workload=W2 n_in=20000 n_out=20000 window_cycles=337452
POWER_TB variant=mo1 workload=W1 n_in=20000 n_out=20000 window_cycles=180832
POWER_TB variant=mo1 workload=W2 n_in=20000 n_out=20000 window_cycles=157464
POWER_TB variant=mo2 workload=W1 n_in=20000 n_out=20000 window_cycles=92609
POWER_TB variant=mo2 workload=W2 n_in=20000 n_out=20000 window_cycles=82545
POWER_TB variant=mo4 workload=W1 n_in=20000 n_out=20000 window_cycles=48142
POWER_TB variant=mo4 workload=W2 n_in=20000 n_out=20000 window_cycles=44356
```
