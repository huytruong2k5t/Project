# Release Snapshot — `MAC_F_MO_POSIT32_ES3_200MHZ_20261121`

- **ID:** `MAC_F_MO_POSIT32_ES3_200MHZ_20261121`
- **Top module:** `posit_mac_f_mo` (`LANES ∈ {1, 2, 4}`, `xc7a35tcpg236-1`, Artix-7, `0 DSP`, `0 BRAM`, OOC)
- **RTL baseline đã khóa:** bản **`1b4`** (được người dùng chốt sau vòng tối ưu đạt `8/8 PASS @ 5,000 ns`)
- **Lưu ý giao diện:** **không có `cfg_ops`; `ops` cố định = 1** (testbench vi sai buộc tham chiếu `posit_mac_f` chạy với `.cfg_ops(2'd1)`).

## Kết luận công bố §3.4 cho `mo4` (`LANES=4`)

- `"Fmax,R2R ≥ 200 MHz, đạt 8/8 chiến lược (không phys_opt), WNS R2R +0.001 … +0.093 ns (trung vị +0.074 ns, độ lệch chuẩn mẫu 0.031 ns)." Đây là Fmax chính thức.`
- Tỉ lệ đạt đa chiến lược (`po0`):
  - `F1` (`5,000 ns` / `200,00 MHz`): **8/8** (`+0.001` … `+0.093 ns`)
  - `F2` (`5,200 ns` / `192,31 MHz`): **7/8** (`-0.024` … `+0.228 ns`)
  - `F3` (`5,400 ns` / `185,19 MHz`): **8/8** (`+0.176` … `+0.453 ns`)
  - Mức đảm bảo mọi chiến lược: **`200 MHz (5,0 ns, 8/8)`**

## Tóm tắt PPA & Thông lượng (Signoff `1b4`)

| Variant | LUT | FF | DSP | Fmax R2R đã kiểm chứng | GD/chu kỳ (`n=12` / `rnd`) | Thông lượng (`M MAC/s`, `n=12` / `rnd`) | `P_dyn` @100 MHz (mW) | `nJ/MAC` (`n=12` / `rnd`) |
|---|---:|---:|---:|---|---|---|---:|---|
| `mo1` (`LANES=1`) | 1,264 | 1,164 | 0 | 185.19 MHz (`F4 5.400 ns`, đơn điệu) | 0.1107 / 0.1270 | **20.50** / 23.52 | 22.0 | 1.988 / 1.732 |
| `mo2` (`LANES=2`) | 1,425 | 1,329 | 0 | 200.00 MHz (`F4 5.000 ns`, đơn điệu) | 0.2161 / 0.2421 | **43.23** / 48.43 | 27.0 | 1.249 / 1.115 |
| `mo4` (`LANES=4`) | 1,660 | 1,648 | 0 | 200.00 MHz (`F1 8/8 @ 5.000 ns`) | 0.4147 / 0.4513 | **82.95** / 90.25 | 29.0 | 0.699 / 0.643 |

## Bằng chứng & Tái lập

- **Báo cáo mô phỏng Verilator (`T1..T10`, `DEFAULT_COUNTS` đầy đủ, `CHECK_PASS 30/30`):** [`results/mac_f_mo_200mhz_signoff_20261121/sim/summary.md`](../../results/mac_f_mo_200mhz_signoff_20261121/sim/summary.md)
- **Báo cáo tổng hợp PPA / PnR / Công suất / Test Cases (`TC-D..TC-K` PASS):** [`results/mac_f_mo_200mhz_signoff_20261121/summary.md`](../../results/mac_f_mo_200mhz_signoff_20261121/summary.md)
- **Bảng so sánh CSV:** [`results/mac_f_mo_200mhz_signoff_20261121/comparison.csv`](../../results/mac_f_mo_200mhz_signoff_20261121/comparison.csv)
- **Checksum bản khóa (16 file trong `source/`):** [`source.sha256.json`](source.sha256.json)
