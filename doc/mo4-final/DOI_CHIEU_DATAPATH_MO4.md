# Đối chiếu hình Chương 3 của MO4 Final với RTL khóa 1b4

Nguồn RTL: `Posit_MAC/releases/mac_f_mo_200mhz_20261121/source/rtl/mac_f_mo/` (16/16 SHA khớp cây `rtl/` ngày 21/11/2026).

| Hình | Tệp hình | RTL đối chiếu | Điểm đã kiểm |
|---|---|---|---|
| 3.1 Kiến trúc tổng thể | `chapters/datapath/mo_top.tex` | `mac_f_mo_wrapper.sv` | 3 parser dùng chung; `cfg_n_p1/p2_q`; `ops_sel_mo` → `ops_reg` (`ops_x/y/sign/sf/cut/zero/nar/cfg_n/c_*_q`); 4 × `mul_iter_core_mo` + `hold_valid_q`, ctx C; MUX theo `rd_ptr_q`; norm theo `acc[25]`; `merge_reg` (`merge_a_*`, `merge_b_*`, `merge_flags_lo_q`); `posit_add_mo` 6 tầng; `posit_pack_mo`. `lane_launch[l] = ops_valid_q && wr_oh_q[l] && core_ready[l]` (dòng 396) |
| 3.2 Parser | `figures/datapath/parser.pdf` | `posit_parser_mul_mo.sv` | P1 lấy độ lớn, Zero/NaR, LOD trên vectơ chuyển tiếp. P2 tính $k$, dịch payload và tạo `tail_cut` song song. |
| 3.3 OPS1 | `figures/datapath/ops.pdf` | `ops_sel_mo.sv` | Bốn popcount 6 bit, hai hiệu 4 bit và bit nhớ thấp chọn X/Y. Bypass đưa đầu ra của `ops_sel_mo` về 0. |
| 3.4 SAC | `figures/datapath/sac.pdf` | `mul_iter_core_mo.sv` | `fx_next` dùng prefix-OR, CLZ chia 3 nhóm 4 bit, `is_init`, `is_last` và `t1_cut_d` tạo cờ token. |
| 3.5 SBM Shift | `figures/datapath/sbm-shift.pdf` | `mul_iter_core_mo.sv` | Hai mức dịch `y_s1` và `term_d`, MUX chọn 0 khi `t1_init`, chốt `t2_term[23:0]`. |
| 3.6 SBM Accum | `figures/datapath/sbm-accum.pdf` | `mul_iter_core_mo.sv`, `sbm_accum_comb.sv` | Chọn `y_base = {0, y_q, 12'b0}` ở token đầu, hồi tiếp `acc_q` ở token sau, kiểm tra carry và nạp kết quả khi `t2_valid`. |
| 3.7 Cấp phát/hợp nhất | `chapters/datapath/mo_dispatch.tex` | `mac_f_mo_wrapper.sv` dòng 281–411 | Minh họa (không phải số đo). Thời gian bận = t + 3; `busy_q` xóa ở `lane_pop`; G4 chờ làn 0 vì `wr_ptr_q` vòng tròn chặt; thứ tự hợp nhất G0..G3 |
| 3.8–3.10 Adder S1a, S1b, S2 | `figures/datapath/add-s1a.pdf`, `add-s1b.pdf`, `add-s2.pdf` | `posit_add_mo.sv`, `posit_add_prepare_mo.sv`, `posit_add_align_mo.sv` | `choose_a`, độ dịch và `clamped`. Hoán đổi X/Y, dịch thô và chọn `sel_g`. Dịch tinh, jam ở `y[0]` và cờ `tail`. |
| 3.11–3.13 Adder S3, S4, S5 | `figures/datapath/add-s3.pdf`, `add-s4.pdf`, `add-s5.pdf` | `posit_add_mo.sv`, `posit_add_arith/lod/norm_comb` | Cộng/trừ độ lớn và tính trước thang. LOD, hạt chuẩn hóa và sticky thô. Chuẩn hóa, xử lý cờ và giải mã trước regime, cờ dải. |
| 3.14 Packer | `figures/datapath/packer.pdf` | `posit_pack_mo.sv`, `posit_pack_prepare_mo.sv`, `posit_pack_finish_mo.sv` | Dịch 33 bit, GRS, ưu tiên 7 lớp `special_sel`, đệm hai khe. P2 làm tròn RNE, gộp bù hai và chọn từ mã/cờ đầu ra. |

Kiểm tra độc lập (Claude, 21/11/2026): `choose_b` của `ops_sel_mo` khớp `popcount(B) < popcount(A)` trên toàn bộ 2^24 = 16.777.216 cặp fraction 12 bit, 0 sai lệch, 2.704.156 cặp hòa chọn A (script mô hình bit-width RTL, numpy).
