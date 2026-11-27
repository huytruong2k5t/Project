# Waiver độ phủ cấu trúc cho `rtl/mac_f_mo/*.sv` (Plan 10 M2)

Quy định theo SPEC §7: mỗi waiver bắt buộc phải ghi rõ `File:Dòng`, loại điểm (`v_line` / `v_branch` / `v_toggle` / `all`), phạm vi `LANES`, **lý do không đạt được**, và **bằng chứng** (assertion/bất biến hoặc phạm vi `LANES`). Không thêm waiver khi chưa kiểm tra file nguồn và log thật.

| File:Dòng | Loại | LANES | Lý do không đạt được | Bằng chứng |
|---|---|---:|---|---|
| `rtl/mac_f_mo/mac_f_mo_wrapper.sv:555` | `v_line` | all | Dòng `else if (meta_sync2)` nằm sau `if (!meta_sync2)` trong khối kiểm tra `synthesis translate_off`; với tín hiệu 2-trạng thái của Verilator nhánh sai không bao giờ tồn tại | Kiểm tra trực tiếp `mac_f_mo_wrapper.sv:540-555` (`!meta_sync2` và `meta_sync2` phân hoạch toàn bộ miền `{0,1}`) |
| `rtl/mac_f_mo/posit_pack_prepare_mo.sv:123` | `v_branch` | all | Nhánh `else if (offset_ge_30)` chỉ kiểm tra khi `!sf_ge_max && !sf_lt_min` (tức `-240 <= sf <= 239`); trong miền này `offset <= 29` luôn đúng | Chứng minh từ `posit_add_mo.sv:261-266`: `s5_offset_d = s5_sf_d[7:3] ^ {5{s5_sf_d[10]}}`, với `0 <= sf <= 239` thì `239>>3 = 29`, với `-240 <= sf <= -1` thì `(-sf-1)>>3 <= 239>>3 = 29`, suy ra `offset_ge_30 = 0` luôn |
| `rtl/mac_f_mo/posit_pack_finish_mo.sv:67` | `v_line` | all | Nhánh `NORM_MAX` trong `unique case (special_sel)` chỉ được chọn bởi `posit_pack_prepare_mo.sv:123-124` khi `offset_ge_30 == 1` | Bất biến `-240 <= sf <= 239 => offset <= 29` ở `posit_add_mo.sv:261-266` và `posit_pack_prepare_mo.sv:99,117-125` |
| `rtl/mac_f_mo/posit_pack_finish_mo.sv:71` | `v_line` | all | Nhánh `NORM_MIN` trong `unique case (special_sel)` chỉ được chọn bởi `posit_pack_prepare_mo.sv:123-124` khi `offset_ge_30 == 1` | Bất biến `-240 <= sf <= 239 => offset <= 29` ở `posit_add_mo.sv:261-266` và `posit_pack_prepare_mo.sv:99,117-125` |
| `rtl/mac_f_mo/posit_pack_finish_mo.sv:75` | `v_line` | all | Nhánh `default:` của `special_sel` (`3'd7`) không bao giờ được gán | `posit_pack_prepare_mo.sv:108-125` gán đủ 7 giá trị hợp lệ `3'd0..3'd6`, mã `3'd7` không tồn tại |
