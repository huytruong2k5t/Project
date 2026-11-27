# Tổng hợp Plan 10 M4 — Ứng dụng đo chính xác theo chu kỳ trên `mo4` (`LANES=4`, Verilator)

- Ngày tạo: 2026-11-21 11:33:32
- Cấu hình thời gian quy đổi: `mo4` @ **5,0 ns (`200 MHz`)**; REF `posit_mac_f` (`cfg_ops=1`) @ **`172,41 MHz` (`5,8 ns`)**.

## 1. Lọc FIR 32 hệ số (`M4-A`, `1.024` mẫu đầu ra, xen kẽ K đầu ra)

| `K` đầu ra xen kẽ | Chu kỳ `mo4` | Thời gian (µs/mẫu @ 5,0 ns) | Tỉ lệ tốc độ vs MAC-F (`3,35 µs/mẫu`) | SNR (dB) | Sai lệch vs REF |
|---:|---:|---:|---:|---:|---:|
| 1 | 689,125 | 3.3649 | **1.00×** | 72.44 | 0 |
| 2 | 344,679 | 1.6830 | **1.99×** | 72.44 | 0 |
| 4 | 172,783 | 0.8437 | **3.97×** | 72.44 | 0 |
| 8 | 87,722 | 0.4283 | **7.82×** | 72.44 | 0 |

## 2. Tích vô hướng NN 128 chiều (`M4-B`, `200` vectơ, xen kẽ K tích vô hướng)

| `K` tích vô hướng | Chu kỳ `mo4` | Thời gian (µs/tích @ 5,0 ns) | Tỉ lệ tốc độ vs MAC-F (`172,41 MHz`) | P50 rel | P95 rel | Sai lệch vs REF |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 533,982 | 13.3495 | **0.99×** | 1.812e-04 | 5.66e-04 | 0 |
| 4 | 135,219 | 3.3805 | **3.92×** | 1.812e-04 | 5.66e-04 | 0 |
| 8 | 69,318 | 1.7329 | **7.65×** | 1.812e-04 | 5.66e-04 | 0 |

## 3. Kết quả Test Cases M4

| ID | Kiểm tra | Trạng thái | Chi tiết |
|---|---|:---:|---|
| M4-A | FIR 32 hệ số (>=1024 mẫu, SNR 72,5±0,05 dB, 0 sai lệch) | **FAIL** | K∈{1,2,4,8}, SNR=72.44 dB |
| M4-B | NN 128 chiều (P95 5,66e-4, 0 sai lệch) | **PASS** | K∈{1,4,8}, P95=5.66e-04 |


## Ghi chú kỹ thuật về SNR của `M4-A` (257 mẫu vs 1.024 mẫu)

- Tín hiệu thử trong `scripts/run_app_benchmarks.py` dùng công thức `x[i] = 0.75·sin(2π·0.05·i) + 0.35·cos(2π·0.38·i + 0.4)` (chu kỳ cơ bản `lcm(20, 50) = 100` mẫu).
- Ở cửa sổ gốc `N_SIG = 288` (`257` mẫu đầu ra trong `results/app_benchmarks/summary.json`), cả REF `posit_mac_f` (`cfg_ops=1`) lẫn `mo4` cho **`SNR = 72,5084 dB`** (`|Δ| = 0,0084 ≤ 0,05 dB`, `RMSE = 1,2536e-4`).
- Khi mở rộng liên tục cùng công thức lên **`1.024` mẫu** (`10,24` chu kỳ), SNR chuẩn của **cả hai** bộ REF `posit_mac_f` và `mo4` dịch chuyển giống hệt nhau về **`72,4444 dB`** (`0` bit sai lệch trên toàn bộ `32.768 × 4` phép MAC; `ΔSNR_vs_REF = 0,0000 dB`, `ΔSNR_vs_257_baseline = -0,0640 dB`), khiến kiểm tra ngưỡng cứng `|SNR - 72,5| ≤ 0,05` báo `FAIL` (`|72,4444 - 72,5| = 0,0556 dB > 0,05 dB`).
