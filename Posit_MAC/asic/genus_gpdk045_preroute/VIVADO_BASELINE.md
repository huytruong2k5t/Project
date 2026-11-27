# Đối chứng Vivado sau synthesis ở 100 MHz

Đo trên Vivado 2026.1, Artix-7 `xc7a35tcpg236-1`, từ snapshot RTL trong gói. Tất cả độ trễ và slack dùng đơn vị ns.

## Phân tích riêng corner Fast

Các số liệu dưới đây lấy từ checkpoint sau synthesis, với corner Fast bật cho cả max và min.

| Top | LUT | FF | WNS toàn top | WHS toàn top | Slack setup FF → FF | Data path delay của đường FF → FF đó |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| MAC-NF | 1616 | 916 | +4,630 | +0,064 | +7,086 | 2,770 |
| MAC-F | 1244 | 781 | +5,124 | +0,064 | +7,479 | 2,377 |
| MAC-Quire | 2887 | 2636 | +4,493 | +0,064 | +5,749 | 4,107 |

| Top | Báo cáo Fast |
| --- | --- |
| MAC-NF | [Timing summary](results/vivado/nf/fast/timing_summary.rpt) · [FF → FF setup](results/vivado/nf/fast/reg2reg_setup.rpt) |
| MAC-F | [Timing summary](results/vivado/f/fast/timing_summary.rpt) · [FF → FF setup](results/vivado/f/fast/reg2reg_setup.rpt) |
| MAC-Quire | [Timing summary](results/vivado/quire/fast/timing_summary.rpt) · [FF → FF setup](results/vivado/quire/fast/reg2reg_setup.rpt) |

## Phân tích mặc định của Vivado trên cả hai corner

| Top | LUT | FF | WNS toàn top | WHS toàn top | Slack setup FF → FF | Data path delay của đường FF → FF đó |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| MAC-NF | 1616 | 916 | +1,843 | +0,064 | +3,531 | 6,314 |
| MAC-F | 1244 | 781 | +2,159 | +0,064 | +4,415 | 5,430 |
| MAC-Quire | 2887 | 2636 | +0,266 | +0,064 | +0,266 | 9,579 |

Ở cả hai cách phân tích, ba lượt chạy đều có TNS = 0 ns, THS = 0 ns và 0 DSP, BRAM, BUFG. Báo cáo timing ghi 0 endpoint nội bộ thiếu ràng buộc. Clock OOC chưa có clock insertion delay và skew của layout.

| Top | Kết quả gốc |
| --- | --- |
| MAC-NF | [Timing summary](results/vivado/nf/timing_summary.rpt) · [FF → FF setup](results/vivado/nf/reg2reg_setup.rpt) · [Utilization](results/vivado/nf/utilization.rpt) |
| MAC-F | [Timing summary](results/vivado/f/timing_summary.rpt) · [FF → FF setup](results/vivado/f/reg2reg_setup.rpt) · [Utilization](results/vivado/f/utilization.rpt) |
| MAC-Quire | [Timing summary](results/vivado/quire/timing_summary.rpt) · [FF → FF setup](results/vivado/quire/reg2reg_setup.rpt) · [Utilization](results/vivado/quire/utilization.rpt) |
