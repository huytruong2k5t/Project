# Posit MAC trên Genus GPDK045 Fast HVT

Gói dùng snapshot từ `Posit_MAC/rtl` ngày 14/11/2026. Genus và Vivado đọc chung file list, RTL và header trong gói. Cả hai tổng hợp trực tiếp top của IP với clock ở cổng `clk`.

| Script Genus | Top module |
| --- | --- |
| `scripts/genus_nf.tcl` | `posit_mac_nf` |
| `scripts/genus_f.tcl` | `posit_mac_f` |
| `scripts/genus_quire.tcl` | `posit_mac_quire` |

## Chạy trên server Linux

Sau khi tải thư mục lên server hoặc giải nén file ZIP, nạp môi trường Cadence theo cấu hình của server rồi chạy từ thư mục gói.

```bash
cd genus_gpdk045_preroute
genus -f scripts/genus_nf.tcl
```

Để chạy MAC-F hoặc MAC-Quire, chọn script tương ứng trong bảng. Mỗi top chạy trong một phiên Genus mới. Nếu đã mở một phiên Genus mới và đang ở thư mục gói, chạy lệnh Tcl sau tại prompt Genus.

```tcl
source scripts/genus_nf.tcl
```

Script giữ phiên Genus mở để kiểm tra kết quả. Có thể dùng `genus -batch -no_gui -abort_on_error -f scripts/genus_nf.tcl` để tự thoát khi chạy xong. [Cú pháp `genus -f` của Cadence](https://www.disu.ac.kr/LOCnLOS/AIX/notice?bbsidx=8300&fileidx=9561&md=down)

Library mặc định là file Fast HVT chỉ định trong ảnh.

```text
/tools/eda/pdks/cadence/gpdk045/gsclib045_all_v4.7/all_lib_corners/fast_vdd1v0_basicCells_hvt.lib
```

Tcl tự lấy đường dẫn mặc định. Nếu server đặt file ở vị trí khác, đặt `GPDK045_LIB_DIR` thành thư mục chứa file. Bảng trong ảnh ghi FF, 0 °C, 1,1 V. Khi ghi kết quả, lấy PVT từ operating condition thực tế trong `qor.rpt` hoặc `gates.rpt`, đối chiếu với `liberty_metadata.txt`. Tên file có `vdd1v0`, nên cần kiểm điện áp trong Liberty trên server. Nếu có `sha256sum`, script ghi checksum vào `liberty.sha256`.

Genus chạy Stylus Common UI qua `syn_generic`, `syn_map` và `syn_opt` ở chế độ tổng hợp logic trước placement, CTS và routing. Genus in tiến trình và lỗi ra terminal. Script in đường dẫn thư mục kết quả riêng của lượt chạy dưới `results/genus/`. Kiểm `status.txt`, `clocks.rpt` và `timing_intent.rpt` trước khi lấy số liệu. `clocks.rpt` phải có một clock `clk` với chu kỳ 10 ns (10 000 ps). Dòng `SYNTHESIS_COMPLETE` xác nhận script đã hoàn thành.

| File kết quả Genus | Nội dung |
| --- | --- |
| `qor.rpt`, `area.rpt`, `gates.rpt` | QoR, diện tích standard cell và số lượng cell theo loại |
| `setup.rpt`, `hold.rpt` | Đường timing toàn thiết kế |
| `reg2reg_setup.rpt`, `reg2reg_hold.rpt` | Đường timing giữa các FF trên clock `clk` |
| `mapped.v`, `effective_constraints.sdc` | Netlist đã map và constraints xuất từ Genus |

Nếu phiên bản Genus báo hold không khả dụng hoặc không có đường hold, ghi N/A cho số liệu đó. Netlist và các báo cáo setup vẫn dùng được nếu timing intent đã được kiểm tra.

Đường dẫn model Verilog HVT trong ảnh là `/tools/eda/pdks/cadence/gpdk045/gsclib045_all_v4.7/gsclib045_hvt/verilog/`. Dùng model này khi mô phỏng gate-level cho netlist HVT. Bước synthesis đọc Liberty.

## Đối chứng Vivado

Đã chạy Vivado 2026.1 trên Artix-7 `xc7a35tcpg236-1`, OOC synthesis, `-max_dsp 0 -max_bram 0`. Vivado dùng các XDC benchmark của repo và đặt `CLOCK_BUFFER_TYPE NONE` để chạy top IP với clock lý tưởng. Kết quả trong `results/vivado/<variant>/`. Có thể tái chạy bằng lệnh sau, thay `f` bằng `nf` hoặc `quire`.

```bash
vivado -mode batch -source scripts/vivado_preroute.tcl -tclargs f
```

| Ràng buộc dùng ở cả hai luồng | Giá trị |
| --- | ---: |
| Clock `clk` | 10,000 ns (100 MHz) |
| Uncertainty setup / hold | 0,100 / 0,100 ns |
| Input delay max / min, mọi input trừ `clk` | 2,500 / 2,500 ns |
| Output delay max / min | 0,500 / 0,000 ns |

Đối chiếu slack setup toàn thiết kế và slack, data path delay của đường FF → FF tới hạn theo từng top. Trong Genus, kiểm đơn vị ngay trên báo cáo và quy đổi ps sang ns khi cần. Trễ dây ở cả hai luồng là ước lượng trước placement và routing. Báo cáo Vivado OOC ghi `HD.CLK_SRC` chưa đặt nên chưa ước lượng clock insertion delay và skew. [Bảng kết quả Vivado](VIVADO_BASELINE.md)

Để đối chiếu tại corner Fast, lấy các báo cáo Vivado trong `results/vivado/<variant>/fast/`. Các báo cáo đó phân tích checkpoint sau synthesis ở Fast cho cả setup và hold. Điều kiện chung là RTL, top, clock và ngân sách timing. Artix-7 dùng speed grade `-1` và mô hình PVT riêng. Khi trình bày tài nguyên, ghi diện tích standard cell của ASIC theo µm² và số LUT/FF của FPGA theo đúng đơn vị của từng công nghệ. [AMD UG835 về cấu hình corner](https://docs.amd.com/r/2026.1-English/ug835-vivado-tcl-commands/config_timing_corners)

Các lệnh theo [Genus User Guide 23.14](https://www.iccircle.com/static/upload/temp/img20250710134249.pdf), [Genus Timing Analysis Guide 23.1](https://www.scribd.com/document/955893753/Genus-Timing) và [Vivado Tcl Command Reference](https://docs.amd.com/r/en-US/ug835-vivado-tcl-commands/synth_design). Luồng Genus cần chạy thực tế trên server để xác nhận phiên bản công cụ, library và các báo cáo.
