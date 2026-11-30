# Bring-up `posit_mac_f_mo` (`LANES=4`) trên kit ZYNQ_MINI (`xc7z020clg400-2`)

> Đóng gói lớp vỏ AXI4-Lite cho lõi **mo4** (`posit_mac_f_mo`), mô phỏng S0–S8 và kiểm chứng chức năng trực tiếp trên phần cứng ZYNQ_MINI ở 100 MHz.
> Lưu ý: đây là kiểm chứng chức năng trên `xc7z020`; số PPA của báo cáo vẫn lấy từ `xc7a35t`.

## 1. Phần cứng & driver cần chuẩn bị

1. **Cáp kết nối (2 cổng Type-C ở cạnh trái board):**
   - Cổng **JTAG** (trên cùng, chip FT232H): cấp nguồn + nạp bitstream/ELF qua `xsdb`.
   - Cổng **UART** (dưới cùng, chip CH340): nhận log PS UART1 (`MIO 48/49`, `115200 8N1`, **tắt RTS/CTS**).
2. **Driver CH340:** kiểm tra **Device Manager → Ports (COM & LPT)** thấy `USB-SERIAL CH340 (COMx)` (trên máy đo thực tế là `COM5`). Nếu chưa có, cài `CH341SER.EXE` từ WCH.
3. **Switch BOOT (`SW1`):** gạt về **`00`** (JTAG mode — cả hai công tắc về phía số, không về phía `ON`).

## 2. Cấu trúc thư mục `fpga/zynq_mini/`

- `rtl/posit_mac_axi.sv` — AXI4-Lite slave (`0x43C0_0000`), FIFO sâu 16, soft reset 16 chu kỳ, bộ đếm & đo `LAT_LAST`.
- `rtl/posit_mac_axi_top.v` — vỏ Verilog-2001 kèm `X_INTERFACE_*` cho Vivado BD.
- `rtl/posit_mac_axi.f` — filelist tự chứa gồm `rtl/mac_f_mo/*` và lớp vỏ AXI.
- `tools/gen_vectors.cpp` — sinh `test_vectors.h` & `test_vectors.hex` từ golden L1 (`full_term32::mac`).
- `tools/extract_ps7_cfg.py` → `tcl/ps7_zynq_mini_cfg.tcl` — trích cấu hình PS7 DDR3/UART1/MIO từ vendor `2018.3` sang `2026.1`.
- `tools/uart_log.py` — ghi log UART ở `115200` tới khi gặp `HW_DONE` (hỗ trợ cả `pyserial` và Win32 API chuẩn).
- `sim/tb_posit_mac_axi.sv`, `sim/run_sim_xsim.ps1`, `sim/run_sim.sh` — bộ test mô phỏng **S0–S8**.
- `tcl/build.tcl`, `xdc/zynq_mini_led.xdc` — dựng BD, synth/impl/bitstream, xuất `.xsa` và report timing/utilization/DRC.
- `sw/main.c`, `sw/build_app.py`, `sw/run_hw.tcl` — ứng dụng bare-metal ARM Cortex-A9 chạy **H1–H6**.

## 3. Trình tự lệnh chạy lại từ gốc `Posit_MAC/`

1. **Sinh vector & mô phỏng S0–S8 (Vivado `xsim 2026.1`):**
   ```powershell
   powershell -ExecutionPolicy Bypass -File fpga\zynq_mini\sim\run_sim_xsim.ps1 -Regen
   ```
   *(Hoặc trong WSL có Verilator >= 5.0: `bash fpga/zynq_mini/sim/run_sim.sh`).*

2. **Build bitstream & `.xsa` (H0, nên đặt thư mục build không dấu cách):**
   ```powershell
   C:\AMDDesignTools\2026.1\Vivado\bin\vivado.bat -mode batch -nojournal -nolog -source fpga\zynq_mini\tcl\build.tcl -tclargs C:/zynq/mo4_build
   ```

3. **Build ứng dụng C bare-metal bằng Vitis Unified 2026.1 (chạy từ `fpga\zynq_mini\sw`):**
   ```powershell
   cd fpga\zynq_mini\sw
   C:\AMDDesignTools\2026.1\Vitis\bin\vitis.bat -s build_app.py C:\zynq\mo4_build\zynq_mini_mo4.xsa C:\zynq\mo4_vitis_ws
   ```

4. **Mở UART trước, rồi nạp & chạy trên kit (thay `COM5` bằng cổng thực tế):**
   - Terminal 1:
     ```powershell
     python fpga\zynq_mini\tools\uart_log.py COM5 results\zynq_mini_bringup_20261129\uart.log --timeout 120
     ```
   - Terminal 2:
     ```powershell
     C:\AMDDesignTools\2026.1\Vivado\bin\xsdb.bat fpga\zynq_mini\sw\run_hw.tcl C:/zynq/mo4_build/zynq_mini_mo4.bit C:/zynq/mo4_vitis_ws/mo4_app/_ide/psinit/ps7_init.tcl C:/zynq/mo4_vitis_ws/mo4_app/build/mo4_app.elf
     ```
