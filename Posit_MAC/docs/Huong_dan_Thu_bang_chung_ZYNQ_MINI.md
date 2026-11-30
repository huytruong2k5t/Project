# Thu bằng chứng kiểm chứng phần cứng mo4 trên ZYNQ_MINI

> Đi kèm [plans/zynq-axi-bringup.md](../plans/zynq-axi-bringup.md) (đã nghiệm thu 29/11/2026, §9).
> Mục đích: có **bộ bằng chứng mà hội đồng/người đọc kiểm lại được**: ảnh, video, log, file build
> có hash. Kết quả đo **không đổi**; chỉ chụp lại và lưu trữ cho đúng cách.
> Thời gian: khoảng 1 giờ cho phần A–C. Phần D (ILA) thêm khoảng 1–1,5 giờ.

## 0. Danh mục bằng chứng (đích cần đạt)

| Mã | Bằng chứng | Chứng minh điều gì | Bắt buộc |
|---|---|---|---|
| E1 | Ảnh kit đang chạy: chip XC7Z020, cáp Type-C, switch BOOT `00`, LED | IP thật sự chạy trên phần cứng thật | ✔ |
| E2 | Ảnh màn hình Hardware Manager: `xc7z020_1` **Programmed**, `arm_dap_0` | Bitstream đã nạp vào chip | ✔ |
| E3 | Ảnh Block Design + Address Editor (`0x43C0_0000`) | Cách IP nối vào ARM qua AXI-Lite | ✔ |
| E4 | Ảnh Timing Summary + Utilization (route xong, 100 MHz) | Đạt timing, tài nguyên trên z020 | ✔ |
| E5 | Ảnh terminal UART có dòng `HW_RESULT total=18787 pass=18787 fail=0` và `HW_DONE` | Kết quả so golden trên silicon | ✔ |
| E6 | Video 30–90 s: bấm Run → terminal chạy → `HW_DONE`, LED nháy | Toàn bộ chạy liền mạch, không dựng lại | ✔ (khuyến nghị mạnh) |
| E7 | Ảnh dạng sóng ILA: burst nhiều giao dịch, nhiều làn bận cùng lúc, FIFO đầy | Đa giao dịch/đa làn hoạt động **trên chip** chứ không chỉ mô phỏng | tùy chọn, rất giá trị |
| E8 | Gói file build + `SHA256SUMS.txt` (`.xsa`, `.bit`, `.elf`, report, log, vector) | Người khác tái lập/kiểm được đúng bản đã chạy | ✔ |
| E9 | Ảnh XADC (nhiệt độ, VCCINT) lúc đang chạy | Bổ sung, cho thấy chip hoạt động bình thường | tùy chọn |

**Lưu ý phạm vi:** mọi ảnh/video ở đây là **kiểm chứng chức năng trên xc7z020 @ 100 MHz**.
Không dùng chúng để nói về Fmax hay công suất. Số PPA của báo cáo vẫn là xc7a35t.
XADC (E9) **không** phải số đo công suất của IP.

## 1. Chuẩn bị (10 phút)

1. **Thư mục lưu:** tạo
   `Posit_MAC/results/zynq_mini_bringup_20261129/evidence/` với các thư mục con
   `photos/`, `screenshots/`, `video/`, `ila/`, `artifacts/`.
2. **Đặt tên file theo mã:** `E1_kit_running.jpg`, `E2_hw_manager.png`, `E5_uart_result.png`,
   `E7_ila_burst16.png`… Mỗi file chỉ một nội dung.
3. **Công cụ:**
   - Chụp màn hình: **Win + Shift + S** (Snipping Tool), lưu PNG (không dùng JPG cho ảnh chữ).
   - Quay màn hình: **OBS Studio** (miễn phí) hoặc **Win + Alt + R** (Xbox Game Bar, chỉ quay 1 cửa sổ).
   - Ảnh/video kit: điện thoại, đủ sáng, chụp thẳng góc, lấy nét vào chữ trên chip.
4. **Riêng tư (repo GitHub là công khai):** trước khi chụp, ẩn email/tên tài khoản, đóng cửa sổ
   không liên quan, ẩn thanh taskbar nếu có thông tin cá nhân. **Giữ đồng hồ hệ thống hiện trong ảnh**
   (góc phải taskbar) vì thời điểm là một phần của bằng chứng; nếu ẩn taskbar thì để giờ hiện
   trong terminal (xem 2.3).
5. **Màn hình:** đặt độ phân giải 1920×1080, scale 100–125 %, font terminal ≥ 14 pt để ảnh đọc được
   khi đưa vào báo cáo.

## 2. Phần A — Chạy lại có ghi hình (E1, E2, E5, E6)

Dùng **đúng bitstream/ELF đã nghiệm thu** (`C:\zynq\mo4_build\zynq_mini_mo4.bit`,
`C:\zynq\mo4_vitis_ws\mo4_app\build\mo4_app.elf`). Không build lại.

### 2.1 Bố trí

- Kit đặt trên nền tối, cáp Type-C cắm, switch BOOT `00`.
- Trên màn hình xếp **2 cửa sổ cạnh nhau**: trái là Vitis (hoặc cửa sổ lệnh chạy `xsdb`), phải là
  terminal UART (PuTTY/Tera Term, COM5, 115200, 8N1, không flow control).
- Bật **ghi log** trong terminal song song (PuTTY: *Session → Logging → All session output*;
  Tera Term: *File → Log…*) ra `evidence/screenshots/E5_uart_terminal_raw.log`.

### 2.2 Quay

1. Bắt đầu quay màn hình (OBS) **và** quay điện thoại vào kit (hoặc dùng 1 điện thoại quay cả
   màn hình lẫn kit trong cùng khung hình, cách đơn giản và thuyết phục nhất).
2. Trong Vitis: *Flow → Run* (hoặc `xsdb fpga/zynq_mini/sw/run_hw.tcl <bit> <ps7_init.tcl> <elf>`).
3. Chờ terminal in tới `HW_DONE` (vài chục giây).
4. Dừng quay. Cắt video còn 30–90 s, xuất MP4 H.264, **< 50 MB**, lưu `video/E6_run_full.mp4`.

### 2.3 Chụp

- **E5:** chụp cửa sổ terminal có đủ từ `H1 …` đến `HW_DONE` + đồng hồ hệ thống.
  Nếu không thấy đồng hồ: trước khi Run, gõ vào cửa sổ PowerShell bên cạnh `Get-Date` và chụp kèm.
- **E2:** mở Vivado → Hardware Manager → *Open target → Auto Connect* (đóng lại trước khi Run
  lần sau, vì Vitis và Vivado không dùng chung JTAG cùng lúc). Chụp cây Hardware có
  `xc7z020_1` (Programmed) và `arm_dap_0`; mở tab *Properties* của chip cho thấy tên part.
- **E1:** ảnh điện thoại: (a) toàn cảnh kit + laptop đang hiện `HW_DONE`; (b) cận cảnh chip
  có chữ **XC7Z020 CLG400**; (c) cận cảnh switch BOOT ở `00`.

## 3. Phần B — Ảnh thiết kế và report (E3, E4, E9)

1. Mở project đã build: `C:\zynq\mo4_build\proj\zynq_mini_mo4.xpr` bằng Vivado 2026.1.
   **Không bấm Run/Generate gì**, chỉ mở để xem.
2. **E3:**
   - *Open Block Design* → nút *Regenerate Layout* → *Zoom Fit* → chụp `E3_block_design.png`.
     (Có thể *File → Export → Export Block Design… → PDF/SVG* để có ảnh vector đẹp cho báo cáo.)
   - Tab *Address Editor* → chụp `E3_address_map.png` (thấy `posit_mac_axi_top_0` tại `0x43C0_0000`).
3. **E4:**
   - *Open Implemented Design* → *Report Timing Summary* (hoặc mở tab có sẵn) → chụp phần
     *Design Timing Summary* (WNS +2,746, WHS +0,085, 0 failing) → `E4_timing.png`.
   - *Report Utilization* → chế độ *Hierarchy* → mở tới `u_core` → chụp `E4_utilization.png`.
   - Tùy chọn: *Device* view (bố trí trên chip) → chụp `E4_device_floorplan.png`.
4. **E9 (tùy chọn):** Hardware Manager → chọn `xc7z020_1` → *Dashboard → New Dashboard →
   System Monitor* → chạy chương trình → chụp đồ thị nhiệt độ/VCCINT `E9_xadc.png`.
   (Nhà sản xuất ghi chú: chỉ đọc XADC được khi BOOT = JTAG.)

## 4. Phần C — Đóng gói file build có hash (E8)

Chạy trong PowerShell từ thư mục `Posit_MAC`:

```powershell
$ev = "results\zynq_mini_bringup_20261129\evidence\artifacts"
New-Item -ItemType Directory -Force $ev | Out-Null
Copy-Item C:\zynq\mo4_build\zynq_mini_mo4.xsa, C:\zynq\mo4_build\zynq_mini_mo4.bit, `
          C:\zynq\mo4_build\drc.rpt, `
          C:\zynq\mo4_vitis_ws\mo4_app\build\mo4_app.elf, `
          fpga\zynq_mini\sim\build\test_vectors.hex, fpga\zynq_mini\sim\build\test_vectors.h $ev
Get-ChildItem -Recurse -File results\zynq_mini_bringup_20261129 |
  Where-Object { $_.Name -ne "SHA256SUMS.txt" } |
  Get-FileHash -Algorithm SHA256 |
  ForEach-Object { "{0}  {1}" -f $_.Hash.ToLower(), (Resolve-Path -Relative $_.Path) } |
  Set-Content -Encoding utf8 results\zynq_mini_bringup_20261129\SHA256SUMS.txt
```

Ghi thêm vào `summary.md` một dòng: phiên bản Vivado/Vitis (`2026.1`), COM, ngày giờ chạy lại.
Hash của `test_vectors.hex` phải là `72059b3f655551eea4ade6b38e247894747c8bc87f5758d056d77ec1e0eaf8cb`
(giá trị đã kiểm khi nghiệm thu), nếu khác là đã lấy nhầm file.

Dung lượng: `.bit` ~4 MB, `.xsa` vài MB, `.elf` ~0,6 MB, đều đưa lên GitHub được. **Video không
đưa lên GitHub** nếu > 50 MB: để trên Google Drive/YouTube (chế độ *không công khai*) và ghi link
vào `summary.md`.

## 5. Phần D (tùy chọn) — ILA: thấy đa làn chạy trên chip (E7)

Thêm ILA là **thay đổi bitstream**. Phải làm trên **bản sao project**, giữ nguyên bản đã nghiệm thu,
và chạy lại toàn bộ H1–H6 với bitstream có ILA.

### 5.1 Tạo bản sao

Vivado: mở `C:\zynq\mo4_build\proj\zynq_mini_mo4.xpr` → *File → Project → Save As…* →
`C:\zynq\mo4_build_ila\proj` → làm mọi bước sau trên bản sao này.

### 5.2 Gắn ILA bằng giao diện (không sửa RTL)

1. *Open Synthesized Design* → *Tools → Set Up Debug…* → Next.
2. *Find Nets to Add…* → tìm theo tên (tên có tiền tố hierarchy của BD, gõ phần cuối là đủ):

   | Nhóm | Gõ tìm | Ý nghĩa |
   |---|---|---|
   | Bắt tay đầu vào | `core_in_valid`, `core_in_ready` | ARM đẩy giao dịch vào lõi |
   | Bắt tay đầu ra | `core_out_valid`, `core_out_ready` | lõi trả kết quả; `out_ready=0` khi FIFO đầy |
   | FIFO | `fifo_cnt_q` (5 bit) | số kết quả đang chờ |
   | Làn | `hold_valid_q` (4 bit) và/hoặc `launch_ready` của `g_lane[0..3]` | làn nào đang bận |
   | Kết quả | `core_d` (32 bit, tùy chọn) | giá trị ra |

   Nếu tìm không thấy một tín hiệu (bị tổng hợp đổi tên/gộp), chọn tín hiệu gần nhất cùng tên
   gốc; ghi lại tên thực tế đã dùng.
3. Clock domain: `clk_fpga_0`. *Sample depth*: 1024 (hoặc 2048). Bật *Capture control*.
   Trigger: để mặc định (*Basic*). → Finish.
4. *Run Implementation* → *Generate Bitstream* → kiểm tra timing vẫn đạt (WNS ≥ 0).
5. *File → Export → Export Hardware* → *Include bitstream* → `C:\zynq\mo4_build_ila\zynq_mini_mo4_ila.xsa`.
6. Vitis: tạo workspace mới `C:\zynq\mo4_vitis_ws_ila`, platform từ `.xsa` mới, application dùng lại
   `fpga/zynq_mini/sw/main.c` và `test_vectors.h` (hoặc `build_app.py` với `.xsa` mới).

### 5.3 Bắt sóng

Khó nhất là cho ILA "chờ sẵn" trước khi chương trình đẩy burst. Trình tự:

1. Vitis: nạp bitstream ILA + `.elf` ở chế độ **Debug** (dừng ở `main`), **chưa chạy tiếp**.
2. Vivado Hardware Manager: *Open target → Auto Connect* → *Refresh device*, chỉ định file
   `.ltx` (debug probes) nằm cạnh bitstream ILA → cửa sổ `hw_ila_1` hiện ra.
3. Đặt trigger cho từng ảnh muốn chụp, bấm **Run Trigger** (ILA chờ), rồi bên Vitis bấm
   **Resume** để chương trình chạy:

   | Ảnh | Trigger | Trigger position | Thấy gì |
   |---|---|---|---|
   | `E7_ila_single.png` | `core_in_valid == 1` AND `core_in_ready == 1` | 64 | giao dịch đầu tiên (H2): từ lúc vào tới lúc `out_valid`. Độ trễ phụ thuộc dữ liệu: **16 chu kỳ** với các vector CORNER đầu (đo ngày 30/11), 20 chu kỳ với `RAND_N12[300]` (LAT_LAST ở H5) |
   | `E7_ila_multilane.png` | `hold_valid_q == 4'b1111` (hoặc mọi `launch_ready == 0`) | 512 | cả 4 làn bận cùng lúc trong burst H5 |
   | `E7_ila_fifo_full.png` | `fifo_cnt_q == 16` | 512 | đoạn 24 PUSH: FIFO đầy, `core_out_ready` xuống 0, lõi giữ kết quả, không mất dữ liệu |

   Mỗi lần chụp xong: chạy lại chương trình từ đầu (Vitis *Restart/Debug* lại) rồi đổi trigger.
   Nếu trigger "4 làn bận" không bao giờ kích hoạt thì ghi nhận đúng như vậy; **không** dựng hay sửa
   sóng. AXI-Lite chậm (mỗi PUSH tốn vài chục chu kỳ), nên có thể làn kết thúc trước khi giao dịch
   kế tiếp tới. Khi đó ảnh `fifo_full` vẫn là bằng chứng đa giao dịch.
4. Chụp: *Zoom Fit* → đổi radix của bus sang *Hex/Unsigned* → đặt 2 marker ở cạnh vào và cạnh ra để
   Vivado hiện khoảng chu kỳ → chụp. Thêm *File → Export → Export ILA Data* → CSV/VCD vào `ila/`.
5. Kết thúc: terminal UART với bitstream ILA phải vẫn ra `HW_RESULT … fail=0`. Lưu log riêng
   `ila/uart_ila_build.log`. Ghi rõ trong `summary.md`: "ảnh ILA chụp trên bitstream có ILA; kết
   quả chính H1–H6 là bản không ILA".

## 6. Kiểm tra cuối trước khi nộp

- [ ] E1–E6 và E8 có đủ, tên file đúng mã, ảnh đọc rõ chữ.
- [ ] `SHA256SUMS.txt` tạo **sau cùng** (nếu thêm file thì chạy lại lệnh ở mục 4).
- [ ] Hash `test_vectors.hex` đúng giá trị ở mục 4.
- [ ] `summary.md` có: ngày giờ chạy lại, link video, ghi chú phạm vi (chức năng @100 MHz, PPA giữ a35t),
      ghi chú ILA (nếu có).
- [ ] Không có thông tin cá nhân trong ảnh/video.
- [ ] Đưa lên repo publish (`.github-publish-Project`): chép cả thư mục `results/zynq_mini_bringup_20261129/`
      và `fpga/zynq_mini/` (trừ `fpga/zynq_mini/sim/build/xsim_work/`), commit, push.

## 7. Dùng trong báo cáo

- Gợi ý một mục "Kiểm chứng trên phần cứng" (chương kết quả hoặc phụ lục): 1 ảnh E1, 1 hình E3
  (block design), 1 bảng tóm tắt H1–H6 + timing/tài nguyên (E4, E5), 1–2 ảnh ILA (E7) nếu có.
- Trong báo cáo **không ghi đường dẫn file**. Gọi theo tên hình/bảng, nói rõ "kiểm chứng chức năng
  trên xc7z020 ở 100 MHz", và PPA chính vẫn theo xc7a35t.
- Phần LaTeX báo cáo do Claude sửa theo ngoại lệ đã thống nhất. Khi có ảnh, báo Claude để lập plan/sửa.
