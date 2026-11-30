# Kết quả kiểm chứng phần cứng `mo4` trên kit ZYNQ_MINI (`xc7z020clg400-2`)

> **Lưu ý phạm vi báo cáo:** **Đây là kiểm chứng chức năng trên `xc7z020` ở 100 MHz; số PPA của báo cáo đồ án vẫn lấy từ `xc7a35t`.**
> Ngày thực hiện: 29/11/2026 · Công cụ: Vivado / Vitis Unified `2026.1` · Cổng UART: `COM5` (`CH340`, 115200 8N1, không flow control) · Golden: `full_term32::mac` (`l1/include/posit_mac_full_term.hpp`, seed `20261129`).

## 1. Tóm tắt kết quả

| Hạng mục | Kết quả | Chi tiết |
|---|---|---|
| **Mô phỏng S0–S8 (`xsim 2026.1`)** | **PASS (`5977/5977`, `fail=0`)** | Xem [sim.log](sim.log); `S8_LAT_LAST = 20` chu kỳ |
| **RTL Lint (`synth_design -rtl`)** | **PASS (`0` Error, `0` Critical Warning)** | Top `posit_mac_axi_top` trên `xc7z020clg400-2` |
| **H0 — Build & Timing (100 MHz)** | **PASS** | `WNS = +2.746 ns`, `WHS = +0.085 ns`, `TNS = 0`, `THS = 0`, `0` DRC |
| **H0 — Utilization (routed)** | **0 BRAM, 0 DSP** | Toàn hệ (`design_1_wrapper`): `2418` LUT (`2369` Logic + `48` LUTRAM + `1` SRL), `2548` FF; `posit_mac_axi_top_0`: `2077` LUT, `2112` FF; lõi `u_core` (`posit_mac_f_mo`): `1690` LUT, `1648` FF |
| **H1–H6 — Phần cứng thực tế (kit ZYNQ_MINI)** | **PASS (`18787/18787`, `fail=0`)** | Xem [uart.log](uart.log); `H5 lat_last = 20` (khớp `S8_LAT_LAST = 20`) |

## 2. Chi tiết bài test phần cứng (`uart.log`)

- `H1`: đọc `ID = 0x504D4134` → **PASS**
- `H2` (`CORNER`, 659 vector): `659/659` PASS, `fail=0`
- `H3` (`RAND_N12`, 10.000 vector ở `n=12`): `10000/10000` PASS, `fail=0`
- `H4` (`SWEEP_N`, 13 × 500 = 6.500 vector, `n = 0..12`): mọi mức `k = 0..12` đều `500/500` PASS, `fail=0`
- `H5` (đơn giao dịch + 100×16 burst + 24 backpressure FIFO đầy): `fail=0`, `cnt_in=1624`, `cnt_out=1624`, `lat_last=20`
- `H6`: `HW_RESULT total=18787 pass=18787 fail=0` → `HW_DONE`

## 3. Tài nguyên sử dụng ([utilization.rpt](utilization.rpt))

| Instance | Total LUTs | Logic LUTs | LUTRAMs | SRLs | FFs | RAMB36 | RAMB18 | DSP |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `design_1_wrapper` | 2418 | 2369 | 48 | 1 | 2548 | 0 | 0 | 0 |
| `axi_smc` | 326 | 326 | 0 | 0 | 403 | 0 | 0 | 0 |
| `posit_mac_axi_top_0` | 2077 | 2029 | 48 | 0 | 2112 | 0 | 0 | 0 |
| `u_core` (`posit_mac_f_mo`) | 1690 | 1690 | 0 | 0 | 1648 | 0 | 0 | 0 |

## 4. Ghi chú môi trường & PS7

- Máy chạy Vivado/Vitis Unified `2026.1` trên Windows; `extract_ps7_cfg.py` trích toàn bộ `689` khóa `CONFIG.PCW_*` từ script vendor `2018.3` với **`0` khóa bị bỏ** trên `processing_system7:5.5` (`2026.1`) và áp 8 ghi đè cho `M_AXI_GP0`, `FCLK_CLK0` (`100 MHz`), `FCLK_RESET0_N`, tắt `ENET0`/`SD0`/`QSPI`.
- WSL trên máy chưa cài Verilator `5.x` (`apt` chỉ có `4.038`), nên mô phỏng `S0–S8` và lint RTL được thực thi bằng Vivado Simulator `xsim 2026.1` và `synth_design -rtl` (`run_sim_xsim.ps1`); script `run_sim.sh` cho Verilator `5.x` vẫn được giữ sẵn trong `fpga/zynq_mini/sim/`.

## 5. Lần chạy lại có ghi hình (30/11/2026)

- Chạy lại bằng **đúng** `zynq_mini_mo4.bit` và `mo4_app.elf` đã nghiệm thu ngày 29/11 (hash ở `SHA256SUMS.txt`), không build lại. Kết quả UART giống hệt [uart.log](uart.log): `HW_RESULT total=18787 pass=18787 fail=0`, `HW_DONE`.
- Mốc thời gian lấy từ đồng hồ hệ thống trong ảnh: E5 lúc 00:32, E1 lúc 00:37–00:44, E2 lúc 01:34, E9 lúc 01:37–01:38. ILA (bitstream riêng, xem §7) lúc 03:25–03:40.
- Thành phần 18.787 phép kiểm: H1 1 + H2 659 + H3 10.000 + H4 6.500 + H5 1.627 (1 giao dịch đo LAT + 1.600 burst + 1 kiểm FIFO đầy + 24 POP sau backpressure + 1 kiểm bộ đếm). Trong đó **18.784** phép so `d`/`flags` với golden và 3 phép kiểm trạng thái (ID, FIFO đầy, `cnt_in = cnt_out = 1624`).

## 6. Danh mục bằng chứng

| Mã | File | Chứng minh |
|---|---|---|
| E1 | `evidence/photos/E1_kit_running.jpg`, `E1_chip_closeup.jpg`, `E1_boot_sw00.jpg` | Kit đang chạy, laptop hiện `HW_DONE`; chip XC7Z020 CLG400; switch BOOT ở `00` (JTAG) |
| E2 | `evidence/screenshots/E2_hw_manager.PNG` | `xc7z020_1` **Programmed**, `arm_dap_0` |
| E3 | `evidence/screenshots/E3_block_design.PNG`, `E3_address_map.PNG` | PS7 → AXI SmartConnect → `posit_mac_axi_top_0`; địa chỉ `0x43C0_0000`, 64K |
| E4 | `evidence/screenshots/E4_timing.PNG`, `E4_utilization.PNG` | WNS +2,746 ns, WHS +0,085 ns, 0 endpoint lỗi; tài nguyên như §3 |
| E5 | `evidence/screenshots/E5_uart_result.png` | Ảnh chụp serial monitor của Vitis (tab `COM5 (WCH.CN)`, 115200 8N1): máy tính nhận đủ H1–H6 qua UART, `18787/18787`, `HW_DONE`; có đồng hồ hệ thống (00:32 30/11/2026). Nội dung trùng từng dòng với [uart.log](uart.log). Dùng trong báo cáo (§4.6) |
| E6 | `evidence/video/E6_run_full.mp4` (10,3 MB, nằm trong repo) | Toàn bộ lượt chạy liền mạch |
| E7 | `evidence/ila/E7_ila_single.png` + `.csv`, `E7_ila_fifo_full.png`, `uart_ila_build.log` | Sóng thật trên chip (xem §7) |
| E8 | `evidence/artifacts/*` + `SHA256SUMS.txt` | Tái lập/kiểm đúng bản đã chạy; `test_vectors.hex` = `72059b3f…f8cb` |
| E9 | `evidence/screenshots/E9_xadc.PNG` | Nhiệt độ die khoảng 57,2 °C lúc chạy. **Chỉ có nhiệt độ, không có VCCINT; không phải số đo công suất** |

Không có `E7_ila_multilane`: xem §7.

## 7. ILA

- **Ảnh ILA chụp trên bitstream có ILA; kết quả chính H1–H6 là bản không ILA.** Bitstream có ILA cũng ra `18787/18787`, `HW_DONE` ([evidence/ila/uart_ila_build.log](evidence/ila/uart_ila_build.log)).
- `E7_ila_single` (trigger ở giao dịch đầu tiên của H2): trong cửa sổ 2.048 mẫu có 8 giao dịch, vào ở mẫu 64, 354, 616, 872, 1131, 1387, 1646, 1902; mỗi giao dịch có `out_valid` sau đúng **16 chu kỳ**; `in_flight` không vượt quá 1. Tám giá trị `d` (`44000000, 00000000, 80000000, 7fffffff, 80000001, 00000001, ffffffff, 40000000`) **khớp từng bit** với `d` mong đợi của `VEC_CORNER[0..7]` trong `test_vectors.h`.
- **Vì sao 16 chu kỳ, không phải 20:** độ trễ của `mo4` phụ thuộc dữ liệu (iterative multiplier dừng sớm khi phần phân số hết bit 1). Các vector CORNER đầu có phần phân số bằng 0 nên ngắn nhất; `lat_last = 20` ở H5 là của vector ngẫu nhiên `RAND_N12[300]`, khớp `S8_LAT_LAST = 20` trong mô phỏng. Hướng dẫn thu bằng chứng ghi 20 chu kỳ cho `E7_ila_single` là không đúng với vector CORNER (đã sửa trong hướng dẫn).
- **Không chụp được ảnh nhiều làn bận cùng lúc:** qua AXI-Lite, hai lần PUSH cách nhau 256–290 chu kỳ, trong khi mỗi giao dịch chỉ cần 16–20 chu kỳ, nên mỗi lúc chỉ có 1 giao dịch đang chạy. Tính đúng khi nhiều lane chạy song song dựa trên mô phỏng (L4, bin đa làn) và timesim.
- `E7_ila_fifo_full`: ở mẫu 1180–1181 `fifo_cnt` tăng 15 → 16 và `core_out_ready` hạ xuống (`full=1, rdy=0`). Lúc đó không có giao dịch đang chạy, nên ảnh không cho thấy lõi phải giữ kết quả; việc không mất dữ liệu được chứng minh bằng H5 (24 POP khớp golden, `cnt_in = cnt_out`).
