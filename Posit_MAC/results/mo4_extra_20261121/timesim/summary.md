# Tổng hợp Plan 10 M3 — Mô phỏng timing sau route (`timesim + SDF slow/max`) @ 200 MHz (`5,0 ns`)

- Ngày tạo: 2026-11-22 05:43:14
- Chu kỳ đồng hồ mô phỏng: **5,000 ns** (`200 MHz`), netlist nguyên bản `write_verilog -mode timesim -sdf_anno true`, SDF corner `slow/max`, nguyên thư viện `unisims/*.v` (`+define+XIL_TIMING`), chạy trên **Questa Intel Starter Edition 25.1std** (`vopt +maxdelays`, `vsim -c -t 1ps`).
- Hai checkpoint F1 kiểm tra: `AltSpreadLogic_high/Explore` (WNS R2R +0.001 ns, nhỏ nhất 8/8) và `Default/Explore` (WNS R2R +0.070 ns).
- Tải kiểm tra: `W1` (`n=12`), `W2` (`n∈0..12`) dùng lại vectơ Plan 7 (`20000` GD mỗi tải); `W3` (`20000` GD với backpressure `out_ready` ngẫu nhiên 70 %, `seed=1511456771`).

## 1. Bảng kết quả mô phỏng SDF trên Questa 25.1 (`M3-A`, `M3-B`)

| Checkpoint | WNS R2R (ns) | Tải | `n_in / n_out` | Cửa sổ (cyc) | X/Z | Vi phạm `$setup`/`$hold` | Khớp REF từng bit | SHA-256 đầu ra |
|---|---:|:---:|---:|---:|---:|---:|:---:|---|
| `alt_spread_high` | +0.001 | `W1` | 20000/20000 | 48142 | 0 | 0 | PASS | `9c317dfe7a274e55...` |
| `alt_spread_high` | +0.001 | `W2` | 20000/20000 | 44356 | 0 | 0 | PASS | `b21232a61584a432...` |
| `alt_spread_high` | +0.001 | `W3` | 20000/20000 | 44180 | 0 | 0 | PASS | `d88745ac1a44701c...` |
| `default_explore` | +0.070 | `W1` | 20000/20000 | 48142 | 0 | 0 | PASS | `9c317dfe7a274e55...` |
| `default_explore` | +0.070 | `W2` | 20000/20000 | 44356 | 0 | 0 | PASS | `b21232a61584a432...` |
| `default_explore` | +0.070 | `W3` | 20000/20000 | 44180 | 0 | 0 | PASS | `d88745ac1a44701c...` |

## 2. Minh bạch kỹ thuật — Chuyển sang Questa 25.1 & Kiểm tra âm tính 4,0 ns

- **Nguyên trạng netlist/SDF Vivado (`0` sửa đổi trễ, `0` đổi tên cell)**: dùng trực tiếp `netlist_timesim.v` và `netlist_timesim.sdf` do Vivado 2026.1 xuất ra; bản chạy trong `questa_run/` chỉ đóng thêm **3 dấu `)` còn thiếu ở cuối file (EOF)** do lỗi xuất `write_sdf` của Vivado 2026.1 (xác minh phần đầu từng byte và 100 % tuple trễ giống tuyệt đối bản gốc).
- **Vì sao thay `xsim` 2026.1 bằng Questa 25.1 cho signoff**: trong kiểm tra cô lập, Vivado 2026.1 `xsim` mắc 2 lỗi trình mô phỏng: (1) gán nhầm `INTERCONNECT` giữa các instance trùng tên lá (`u_a`/`u_b`/`u_c`); (2) hủy nhầm sự kiện `CI->O` của `CARRY4` khi `S[0]->O` lớn hơn `CI->O` (gây sai vĩnh viễn ở `diff_ba_carry__1` ngay cả tại `20 ns / 50 MHz` với `0` vi phạm timing). Ngay cả sau thử nghiệm sửa tên lá + `CARRY4` scalar, `xsim` vẫn lệch `32–35/20.000` ở `alt_spread_high` và `469–512/20.000` ở `default_explore` dù `viols=0`, trong khi Questa 25.1 trên netlist & SDF **nguyên bản** đạt `0` sai lệch và `0` vi phạm trên cả 6 tải.
- **Tách pha lấy mẫu / lái I/O (`tb/timesim_mo_tb.sv`)**: trong OOC `write_sdf`, cây clock `u_clk/O -> FF/C` dài ~`1,74–1,90 ns`; lấy mẫu sớm trước `min_leaf + bufg - 200 ps` và lái ngõ vào sau `max_leaf + bufg + 320 ps` để không gây vi phạm `$hold` giả tạo ở Stage-1 I/O FF, giữ nguyên kiểm tra `$setup`/`$hold` nội mạch.
- **Cảnh báo `vsim-SDF-16107` (45 dòng)**: chỉ xảy ra trên các nút gán liên tục xuyên ranh module phụ (~45 / ~30.000 đường nối, ~99,85 % đường nối và 100 % toàn bộ 3.705 cell / 1.648 FF được gắn trễ đầy đủ).
- **Kiểm tra âm tính ép xung `4,0 ns` (`250 MHz`) trên `default_explore` (`+maxdelays`)**: bắt được **4333** vi phạm `$setup`/`$hold` trên `500` GD (`PASS` — chứng minh mô hình trễ SDF và bộ kiểm tra timing hoạt động thực chất).

## 3. Kết quả Test Cases M3

| ID | Kiểm tra | Trạng thái | Chi tiết |
|---|---|:---:|---|
| M3-A | Đủ 20000 GD, 0 X/Z, khớp từng bit & SHA REF | **PASS** | Cả 6/6 lượt khớp 100% REF (SHA-256 trùng khớp) |
| M3-B | Log Questa 0 vi phạm `$setup`/`$hold` | **PASS** | 0 vi phạm trên cả 6/6 log |
| M3-NEG | Kiểm tra âm tính ép xung 4,0 ns bắt vi phạm | **PASS** | 4333 vi phạm trong Questa @ 4,0 ns |
| TC-0 | Cổng nguồn (SHA-256) | **PASS** | SHA khớp 100% |
