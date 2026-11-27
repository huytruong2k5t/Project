# Tổng hợp Plan 10 M2 — Độ phủ cấu trúc & chức năng (`rtl/mac_f_mo/*.sv`)

- Ngày tạo: 2026-11-22 08:41:14
- Phạm vi cấu trúc: **chỉ** 11 file trong `rtl/mac_f_mo/*.sv` (đã loại bỏ hoàn toàn `rtl/mac_f/*`, module chung và testbench).
- Cách tính theo `report_nf_f_coverage.py`: `line = v_line + v_branch`, `branch = v_branch`, `toggle = v_toggle`. Ngưỡng SPEC §7: line ≥ 95 %, branch ≥ 90 %, toggle ≥ 85 %.
- Số lượng waiver trong `docs/waivers_mac_f_mo_coverage.md`: **5**.

## 0. Khối lượng giao dịch mô phỏng (Plan 6 chuẩn + bổ sung định hướng `T_COV_EXT`)

| `LANES` | `T2..T10` chuẩn Plan 6 (GD) | Bổ sung `T_COV_EXT` (GD) | Mục đích thêm `T_COV_EXT` (`mismatches=0`) |
|---:|---:|---:|---|
| 1 | 2,166,348 | 17,600 | Đóng bin reset đang bay (`k=1`, `k>=LANES+2`) và backpressure 55/90 chu kỳ (`hold_valid_q >= 12`, `pack_skid`) |
| 2 | 2,166,348 | 18,800 | Đóng bin reset đang bay (`k=1..2`, `k>=LANES+2`) và backpressure sâu 2 làn |
| 4 | 2,166,348 | 21,200 | Đóng bin reset đang bay (`k=1..4`, `k>=LANES+2`) và backpressure sâu 4 làn |

## 1. Bảng độ phủ cấu trúc (`M2-S`)

| Cấu hình | Line thô (%) | Branch thô (%) | Toggle thô (%) | Line sau waiver | Branch sau waiver | Toggle sau waiver | Trạng thái SPEC §7 |
|---|---:|---:|---:|---:|---:|---:|:---:|
| `LANES=1` | 96.73% (148/153) | 99.04% (103/104) | 98.13% (3665/3735) | 100.00% | 100.00% | 98.13% | **PASS** |
| `LANES=2` | 96.88% (155/160) | 99.09% (109/110) | 98.14% (3755/3826) | 100.00% | 100.00% | 98.14% | **PASS** |
| `LANES=4` | 96.88% (155/160) | 99.09% (109/110) | 98.18% (3935/4008) | 100.00% | 100.00% | 98.18% | **PASS** |
| **Hợp nhất (1/2/4)** | 97.25% (248/255) | 99.42% (171/172) | 98.59% (5857/5941) | 100.00% | 100.00% | 98.59% | **PASS** |

### Chi tiết theo từng file `rtl/mac_f_mo/*.sv` (bản hợp nhất `L1+L2+L4`)

| File | Line thô | Branch thô | Toggle thô | Line sau waiver | Branch sau waiver | Toggle sau waiver |
|---|---:|---:|---:|---:|---:|---:|
| `rtl/mac_f_mo/mac_f_mo_wrapper.sv` | 97.95% | 100.00% | 99.30% | 100.00% | 100.00% | 99.30% |
| `rtl/mac_f_mo/mul_iter_core_mo.sv` | 100.00% | 100.00% | 95.02% | 100.00% | 100.00% | 95.02% |
| `rtl/mac_f_mo/ops_sel_mo.sv` | 100.00% | 100.00% | 100.00% | 100.00% | 100.00% | 100.00% |
| `rtl/mac_f_mo/posit_add_align_mo.sv` | 100.00% | 100.00% | 99.28% | 100.00% | 100.00% | 99.28% |
| `rtl/mac_f_mo/posit_add_mo.sv` | 100.00% | 100.00% | 96.33% | 100.00% | 100.00% | 96.33% |
| `rtl/mac_f_mo/posit_add_prepare_mo.sv` | 100.00% | 100.00% | 95.04% | 100.00% | 100.00% | 95.04% |
| `rtl/mac_f_mo/posit_mac_f_mo.sv` | 100.00% | 100.00% | 100.00% | 100.00% | 100.00% | 100.00% |
| `rtl/mac_f_mo/posit_pack_finish_mo.sv` | 66.67% | 100.00% | 100.00% | 100.00% | 100.00% | 100.00% |
| `rtl/mac_f_mo/posit_pack_mo.sv` | 100.00% | 100.00% | 98.04% | 100.00% | 100.00% | 98.04% |
| `rtl/mac_f_mo/posit_pack_prepare_mo.sv` | 85.71% | 50.00% | 99.31% | 100.00% | 100.00% | 99.31% |
| `rtl/mac_f_mo/posit_parser_mul_mo.sv` | 100.00% | 100.00% | 100.00% | 100.00% | 100.00% | 100.00% |

## 2. Độ phủ chức năng đa làn (`M2-F`)

- **Định nghĩa bin đã duyệt (§7a):** (1) `mul_occ/k`: số làn có `core_ready = 0`, gồm cả làn đang tính và làn đang giữ `hold_valid_q`; (2) `ooo_hold_wait`: làn `l` hoàn tất khi làn tại `rd_ptr` chưa xong (`!lane_done_vld[rd_ptr]`); (7) `reset_inflight/k`: `in_flight_q == k` trên toàn pipeline (sau bước chờ đẩy giao dịch vào làn nhân).

| `LANES` | Bin đạt / Tổng | Số bin trượt | Chi tiết bin trượt (nếu có) |
|---:|---:|---:|---|
| 1 | 29/29 | 0 | — |
| 2 | 54/54 | 0 | — |
| 4 | 100/100 | 0 | — |
