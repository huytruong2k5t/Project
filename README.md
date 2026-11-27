# Posit(32,3) MAC trên FPGA — lõi đa làn mo4

Đồ án thiết kế IP nhân–cộng tích lũy (MAC) Posit(32,3), lấy lõi **mo4** làm thiết kế chính
(MAC-F fused, bộ nhân lặp 4 làn, adder 6 tầng, packer RNE, 0 DSP). Mục tiêu FPGA là Artix-7
`xc7a35tcpg236-1`. MAC-F, MAC-NF, MAC-Quire và Xilinx FP32 IP là các lõi tham chiếu/đối chứng.

## Bố cục

| Đường dẫn | Nội dung |
|---|---|
| [`doc/mo4-final/`](doc/mo4-final/) | Báo cáo đồ án: nguồn LaTeX và [PDF](doc/mo4-final/mo4-final.pdf) |
| [`Posit_MAC/rtl/`](Posit_MAC/rtl/README.md) | RTL, **mỗi lõi một thư mục tự chứa** (`mac_f_mo`, `mac_f`, `mac_nf`, `mac_quire`) |
| [`Posit_MAC/tb/`](Posit_MAC/tb/) | Testbench SV và harness Verilator C++ (diff mo4 vs MAC-F, coverage bins, PPA top, timing sim) |
| [`Posit_MAC/l0/`](Posit_MAC/l0/), [`Posit_MAC/l1/`](Posit_MAC/l1/) | Golden model: SoftPosit (L0) và mô hình bit-exact C++ (L1) |
| [`Posit_MAC/scripts/`](Posit_MAC/scripts/) | Runner kiểm chứng, coverage, ứng dụng, sweep PnR, công suất SAIF, tổng hợp số liệu |
| [`Posit_MAC/syn/`](Posit_MAC/syn/) | Script Vivado synth/route/power, constraint |
| [`Posit_MAC/results/`](Posit_MAC/results/README.md) | Bằng chứng thực nghiệm: report timing/utilization/power, log, CSV/JSON tóm tắt |
| [`Posit_MAC/docs/`](Posit_MAC/docs/) | Golden model, hồ sơ bằng chứng thực nghiệm, waiver coverage, hướng dẫn chạy |
| [`Posit_MAC/tests/`](Posit_MAC/tests/) | Danh mục corner case và kế hoạch coverage |
| [`Posit_MAC/asic/`](Posit_MAC/asic/) | Thử tổng hợp Genus gpdk045 (pre-route) |
| [`Posit_MAC/releases/`](Posit_MAC/releases/) | Snapshot nguồn NF/F đã khóa ngày 05/11/2026 |

Các bộ kết quả của mo4 nằm trong `Posit_MAC/results/`: `mac_f_mo_*` (mô phỏng, PPA, 200 MHz
sign-off), `mo4_extra_20261121` (số liệu dùng trong báo cáo), `pnr_sweep_*` (sweep strategy
PnR), `power_saif_20261121` (công suất SAIF) và `fp32_route_20261122` (đối chứng FP32).

## Ghi chú

- Trong `results/` chỉ giữ report và log dạng văn bản nhỏ. Checkpoint `.dcp`, netlist,
  waveform, project IP và mã Verilator sinh ra không được đưa lên vì dung lượng.
- Bài báo tham khảo PDF (bản quyền của tác giả và nhà xuất bản) không đưa lên repo.
- Từ 27/11/2026 RTL tổ chức theo lõi: các module dùng chung được chép (byte-identical) vào
  từng thư mục lõi. Filelist và script đã cập nhật đường dẫn. Bố cục cũ theo khối chức năng
  (`adder/`, `parser/`, `multiplier/`, `packer/`, `common/`) vẫn xem được trong lịch sử git.
