# Bước 0 — Kiểm tra kit ZYNQ_MINI (JTAG + UART + Hello World)

> Đi kèm [plans/zynq-axi-bringup.md](../plans/zynq-axi-bringup.md) §5 bước 1.
> Mục đích: chứng minh **máy tính ↔ kit** hoạt động (nguồn, JTAG, UART, DDR3, chương trình ARM)
> **trước khi** đụng tới IP mo4. Nếu bước này lỗi thì lỗi nằm ở driver/cáp/cấu hình, không phải ở IP.
> Thời gian dự kiến: 30–60 phút. Không cần viết code, chỉ dùng template Hello World có sẵn.

## 0. Tóm tắt kit (để đối chiếu)

| Mục | Giá trị |
|---|---|
| Chip | `xc7z020clg400-2` (Zynq-7020, gói CLG400, speed **-2**) |
| Cổng USB | **1 cổng Type-C** gồm: nguồn 5 V + JTAG (chip FT232H) + UART (chip CH340) |
| UART | PS UART1, MIO 48/49, 115200 baud |
| DDR3 | MT41J256M16 RE-125, bus **16 bit** |
| Switch BOOT (SW1) | `00` = JTAG · `11` = SD · `10` = QSPI (xem `../../ZYNQ_mini/BOOT settings for the development board.jpg`) |

## 1. Chuẩn bị (làm một lần)

1. **Cáp Type-C tốt, có bọc chống nhiễu**, ưu tiên cáp đi kèm kit. Cáp sạc rẻ tiền thường chỉ có
   dây nguồn, khi đó máy không thấy JTAG/COM. Nhà sản xuất ghi rõ: cáp kém làm JTAG chập chờn.
2. **Cắm thẳng vào cổng USB trên thân máy** (không qua hub). Nếu LED nhấp nháy bất thường
   hoặc JTAG mất kết nối thì đổi sang cổng USB khác (cổng USB 3.0 thường cấp dòng tốt hơn).
3. **Thư mục làm việc ngắn, không dấu cách, không ký tự Việt/Trung**, ví dụ `C:\zynq\step0`.
   Đường dẫn dự án hiện tại `C:\HCMUT\HK261\Do an 2\...` có dấu cách; Vivado/Vitis đôi khi
   lỗi với dấu cách và đường dẫn dài, nên **không đặt project Bước 0 trong đó**.
4. **Tường lửa / phần mềm diệt virus**: lần đầu mở Hardware Manager, Windows có thể hỏi cho
   `hw_server` / `vivado` truy cập mạng → **chọn Allow**. Vivado nói chuyện với JTAG qua
   `localhost:3121`; nếu bị chặn thì Hardware Manager không thấy cả `localhost`.
5. **Chỉ để một bộ nạp Xilinx** cắm vào máy (rút các board/cáp JTAG Xilinx khác ra).
6. Ghi lại phiên bản Vivado: mở *Vivado Tcl Shell* (hoặc cmd) chạy `vivado -version`.
   Tài liệu này viết cho **Vivado/Vitis 2023.2 trở lên (Vitis Unified IDE)**. Tài liệu của nhà
   sản xuất dùng 2018.3 + SDK, nên tên menu khác; khi khác nhau, làm theo tài liệu này.

## 2. Cài driver và kiểm tra cổng COM (UART)

1. Gạt **SW1 = `00`** (cả hai gạt về phía số, *không* về phía chữ "ON") — chế độ JTAG.
2. Cắm cáp Type-C. LED nguồn trên kit phải sáng.
3. Mở **Device Manager** (Win + X → Device Manager) → mục **Ports (COM & LPT)**.
   - Thấy `USB-SERIAL CH340 (COMx)` → ghi lại **COMx**, chuyển sang mục 3.
   - Không thấy, hoặc có thiết bị lạ có dấu vàng ở *Other devices* → cài driver CH340:
     tải `CH341SER.EXE` từ trang chính thức của WCH (wch-ic.com → Downloads → CH341SER),
     chạy → *Install* → rút cáp, cắm lại → kiểm tra lại.
4. Mục **Universal Serial Bus controllers** hoặc **Other devices** sẽ có thêm một thiết bị
   FTDI (bộ JTAG). Theo nhà sản xuất, Windows 10 **không cần cài driver riêng** cho bộ này;
   driver cáp của Vivado (mục 3) là đủ.

**Đạt khi:** có `CH340 (COMx)` trong Device Manager.

## 3. Kiểm tra JTAG bằng Hardware Manager (chưa cần build gì)

1. Nếu khi cài Vivado bạn đã bỏ chọn *Install Cable Drivers*: đóng Vivado, chạy cmd **với
   quyền Administrator**:
   ```
   cd C:\Xilinx\Vivado\<phiên bản>\data\xicom\cable_drivers\nt64
   install_drivers_wrapper.bat
   ```
   (đường dẫn có thể là `C:\AMD\Vivado\...` hoặc `C:\Xilinx\<phiên bản>\Vivado\...` tùy bản cài),
   rồi rút/cắm lại cáp.
2. Mở Vivado → **Open Hardware Manager** → **Open target → Auto Connect**.
3. Cửa sổ *Hardware* phải hiện:
   ```
   localhost (1)
     xilinx_tcf/Digilent/... hoặc xilinx_tcf/FTDI/...   (Open)
       arm_dap_0
       xc7z020_1  (Not programmed)
   ```
4. Kiểm tra thêm (tùy chọn): bấm chuột vào `xc7z020_1` → tab **XADC / System Monitor**
   (hoặc `Dashboard → New Dashboard → System Monitor`) → đọc nhiệt độ chip (thường 35–55 °C).
   Nhà sản xuất ghi chú: chỉ đọc được XADC khi BOOT = JTAG.

**Đạt khi:** thấy `xc7z020_1` **và** `arm_dap_0`.

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Không thấy cả `localhost` | `hw_server` bị tường lửa chặn | Cho phép `hw_server.exe` trong Windows Defender Firewall, tắt tạm phần mềm diệt virus bên thứ ba |
| Có `localhost` nhưng *No hardware target* | thiếu cable driver / cáp chỉ có nguồn / 2 bộ nạp | chạy lại mục 3.1; đổi cáp; rút bộ nạp khác |
| Thấy target nhưng không thấy chip, hoặc chập chờn | nguồn USB yếu, cáp nhiễu | đổi cổng USB, đổi cáp bọc chống nhiễu |
| Thấy `xc7z020_1` nhưng không thấy `arm_dap_0` | BOOT không ở `00` | gạt SW1 = `00`, bấm reset / cắm lại cáp |

## 4. (Tùy chọn) Kiểm tra UART không cần Vivado — boot Linux mẫu từ thẻ SD

Chỉ làm nếu có thẻ microSD (TF). Cách này kiểm tra riêng đường UART + DDR3.

1. Format thẻ FAT32, chép `../../ZYNQ7020/BOOT.BIN` và `../../ZYNQ7020/image.ub` vào **gốc** thẻ.
2. Rút cáp, cắm thẻ, gạt **SW1 = `11`** (SD), cắm lại cáp.
3. Mở terminal serial (mục 6.1) ở COMx, 115200.
4. Thấy log khởi động Linux, cuối cùng có dấu nhắc đăng nhập (user/pass: `root`/`root`).
5. **Gạt SW1 về `00`** trước khi sang mục 5.

## 5. Tạo phần cứng Hello World trong Vivado

1. **Create Project** → tên `step0_hello` → vị trí `C:\zynq\step0` → *RTL Project*,
   tích *Do not specify sources at this time* → Next.
2. **Default Part**: chọn tab *Parts*, gõ `xc7z020clg400-2` → chọn đúng dòng có speed **-2** → Finish.
3. **IP Integrator → Create Block Design** → để tên mặc định `design_1` → OK.
4. Bấm **+** (Add IP) → gõ `zynq` → double-click **ZYNQ7 Processing System**.
5. Double-click khối ZYNQ để cấu hình:
   - **PS-PL Configuration → General → Enable Clock Resets**: bỏ chọn `FCLK_RESET0_N`.
   - **PS-PL Configuration → AXI Non Secure Enablement → GP Master AXI Interface**: bỏ chọn `M AXI GP0 interface`.
   - **Peripheral I/O Pins**: chỉ để **UART 1** được chọn, cột IO phải là **MIO 48 .. 49**.
     Bỏ chọn các ngoại vi khác nếu đang bật (ENET, USB, SD, QSPI…) cho gọn.
   - **MIO Configuration → Bank0 I/O Voltage = LVCMOS 3.3V**, **Bank1 I/O Voltage = LVCMOS 1.8V**.
   - **Clock Configuration → PL Fabric Clocks**: bỏ chọn cả 4 `FCLK_CLKx`.
   - **DDR Configuration** (quan trọng nhất — sai là chương trình không chạy):
     - Memory Type: `DDR 3`
     - Memory Part: **`MT41J256M16 RE-125`**
     - Effective DRAM Bus Width: **`16 Bit`**
     - Các ô còn lại để mặc định.
   - OK.
6. Thanh xanh phía trên → **Run Block Automation** → OK. Khối ZYNQ được nối ra cổng `DDR` và `FIXED_IO`.
7. **Validate Design** (F6) → không lỗi. (Cảnh báo về clock/reset không dùng có thể bỏ qua.)
8. Tab *Sources* → chuột phải `design_1` → **Generate Output Products** → Generate.
9. Chuột phải `design_1` → **Create HDL Wrapper** → *Let Vivado manage wrapper* → OK.
10. **File → Export → Export Hardware** → chọn **Pre-synthesis** (không cần bitstream vì
    không có logic PL) → tên `step0_hello.xsa`, lưu trong `C:\zynq\step0` → Finish.

## 6. Tạo và chạy Hello World trong Vitis

### 6.1 Mở terminal serial trước

Dùng một chương trình bất kỳ: **PuTTY** (Connection type: *Serial*), **Tera Term**, hoặc
*Serial Monitor* trong Vitis. Cấu hình:

| Port | Baud | Data | Parity | Stop | Flow control |
|---|---|---|---|---|---|
| COMx (mục 2) | 115200 | 8 | None | 1 | **None** (tắt RTS/CTS) |

Để terminal mở suốt quá trình chạy.

### 6.2 Vitis Unified IDE (2023.2 trở lên)

1. Mở **Vitis** → *Open Workspace* → chọn thư mục mới `C:\zynq\step0\vitis_ws`.
2. **File → New Component → Platform**:
   - Name: `step0_platform` → Next.
   - *Hardware Design*: chọn `C:\zynq\step0\step0_hello.xsa` → Next.
   - Operating system: **standalone**, Processor: **ps7_cortexa9_0** → Next → Finish.
   - Ở thanh *Flow* bên trái chọn `step0_platform` → **Build**. Chờ báo build xong.
3. **Examples** (biểu tượng ở thanh bên trái, hoặc *Welcome → Examples*) → **Hello World**
   → **Create Application Component from Template**:
   - Name: `hello` → chọn platform `step0_platform` → domain `standalone_ps7_cortexa9_0` → Finish.
4. Ở *Flow* chọn component `hello` → **Build**.
5. Kiểm tra SW1 = `00`, kit đang cắm → *Flow* → **Run** (nếu được hỏi target thì chọn
   *Hardware / JTAG*, Vitis tự chạy `ps7_init` rồi nạp `.elf`).

> Nếu bạn dùng bản cũ có **Xilinx SDK / Vitis Classic** (2018.3–2023.1): làm theo tài liệu
> nhà sản xuất `../../ZYNQ_mini/01arm开发之helloword串口打印 en-US.pdf` mục IV–V
> (File → Launch SDK → New Application Project → *Hello World* → Debug As / Run As → *Launch on Hardware (System Debugger)*).

### 6.3 Kết quả mong đợi

Terminal serial hiện:
```
Hello World
Successfully ran Hello World application
```
(dòng thứ hai có ở template mới; template cũ chỉ in `Hello World`).

## 7. Xử lý lỗi thường gặp khi chạy

| Hiện tượng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Run báo không tìm thấy target / `No targets found` | Hardware Manager của Vivado đang giữ kết nối, hoặc lỗi JTAG ở mục 3 | Đóng Hardware Manager trong Vivado (*Close target*), chạy lại; làm lại mục 3 |
| Nạp xong nhưng terminal trống | sai COM / baud / bật flow control; terminal mở sau khi chương trình đã in | kiểm lại bảng 6.1; mở terminal trước rồi Run lại |
| Ra ký tự rác | sai baud | đặt đúng 115200 |
| Báo lỗi khi tải `.elf` vào DDR, `Memory write error` / treo ở `ps7_init` | sai cấu hình DDR | mở lại khối ZYNQ, kiểm **MT41J256M16 RE-125** và **16 Bit**, export lại `.xsa`, *Update platform* rồi build lại |
| Treo ở đoạn khởi tạo (chỉ gặp khi có logic PL) | có logic PL dùng AXI nhưng chưa nạp bitstream | Bước 0 không có PL nên không gặp; ở plan chính phải nạp bitstream trước khi chạy |
| Build lỗi đường dẫn lạ | thư mục có dấu cách / ký tự Unicode / quá sâu | chuyển workspace về `C:\zynq\...` |

## 8. Tiêu chí đạt Bước 0 và ghi lại kết quả

- [ ] Device Manager thấy `CH340 (COMx)` — COM: ______
- [ ] Hardware Manager thấy `xc7z020_1` và `arm_dap_0`
- [ ] (tùy chọn) Đọc được nhiệt độ XADC: ______ °C
- [ ] (tùy chọn) Boot Linux từ SD ra dấu nhắc đăng nhập
- [ ] Terminal in `Hello World` sau khi Run
- [ ] Phiên bản Vivado/Vitis: ______ · loại IDE: Vitis Unified / SDK / Vitis Classic

Gửi lại cho Claude (hoặc dán vào `plans/zynq-axi-bringup.md` §8 phần "Vấn đề còn lại"):
số COM, phiên bản Vivado/Vitis và loại IDE, ảnh chụp cửa sổ Hardware Manager và terminal.
Hai thông tin phiên bản/IDE quyết định agent viết `build_app.py` (Vitis Unified) hay
`build_app.tcl` (XSCT) ở plan chính.
