# RTL — bố cục theo lõi (27/11/2026)

Mỗi lõi nằm trong một thư mục riêng và **tự chứa đầy đủ** mọi module con nó dùng
(parser, multiplier, adder, packer, shifter/LOD). Muốn tổng hợp hoặc mô phỏng một lõi
chỉ cần thư mục của lõi đó.

| Thư mục | Top | Vai trò | File SV | Filelist tự chứa |
|---|---|---|---:|---|
| [`mac_f_mo/`](mac_f_mo/) | `posit_mac_f_mo` (wrapper `mac_f_mo_wrapper`, tham số `LANES`) | **Lõi chính mo4**: MAC-F đa làn, nhiều giao dịch đang xử lý | 36 | [`mac_f_mo.f`](mac_f_mo/mac_f_mo.f) |
| [`mac_f/`](mac_f/) | `posit_mac_f` | MAC-F một giao dịch (tham chiếu, REF của diff testbench mo4) | 27 | [`mac_f.f`](mac_f/mac_f.f) |
| [`mac_nf/`](mac_nf/) | `posit_mac_nf` | MAC-NF: làm tròn tích trước khi cộng (đối chứng) | 29 | [`mac_nf.f`](mac_nf/mac_nf.f) |
| [`mac_quire/`](mac_quire/) | `posit_mac_quire` | MAC tích lũy quire (đối chứng độ chính xác) | 19 | [`mac_quire.f`](mac_quire/mac_quire.f) |

Mỗi thư mục có thêm một bản `posit_mac.vh`.

Trong `mac_f_mo/`, các file mang hậu tố `_mo.sv` cùng `mac_f_mo_wrapper.sv` là phần riêng
của mo4 (13 file). Đây cũng là phạm vi đo structural coverage. Các file còn lại là bản sao
module con dùng chung.

## Module con dùng chung

Các file dùng chung có **nội dung giống hệt nhau (byte-identical)** ở mọi thư mục lõi
chứa chúng. Khi sửa một module dùng chung, phải chép bản sửa sang tất cả các lõi có file đó.

| Nhóm | File | Có trong |
|---|---|---|
| Parser | `posit_parser.sv`, `posit_parser_mul.sv`, `posit_parser_f_regime_lod.sv` | mo, f, nf (quire: `posit_parser`, `_regime_lod`) |
| Multiplier | `mul_iter_core.sv`, `sac_step_comb.sv`, `sbm_shift_comb.sv`, `sbm_accum_comb.sv` | mọi lõi |
| | `ops_sel_comb.sv`, `mul_prepack_norm_comb.sv` | f, nf (quire: `ops_sel_comb`) |
| Adder 5 tầng | `posit_add.sv`, `posit_add_{prepare,align,arith,lod,norm}_comb.sv` | mo, f, nf |
| Packer RNE | `posit_pack.sv`, `posit_pack_prepare.sv`, `posit_pack_finish.sv` | mọi lõi |
| Shifter/LOD | `dyn_left_shifter*.sv`, `dyn_right_shifter_fixed{2,4}.sv`, `lod_lzd_core_fixed{2,4}.sv` | theo nhu cầu từng lõi |

Ghi chú thiết kế của nhóm multiplier và common trước đây nằm trong `_notes/`.

## Filelist kết hợp (giữ cho script hiện có)

Các script trong `scripts/` và `syn/` đọc RTL qua ba filelist dưới đây. Mỗi module chỉ được
liệt kê một lần, nên khi biên dịch chung nhiều lõi không bị định nghĩa trùng module.

- [`mac_f_mo_active.f`](mac_f_mo_active.f): mo4 + MAC-F (REF) + MAC-NF, dùng cho diff
  testbench, coverage và sweep PnR mo1/mo2/mo4.
- [`mac_active.f`](mac_active.f): MAC-NF + MAC-F.
- [`quire_active.f`](quire_active.f): MAC-Quire.

## Lint nhanh (WSL, từ gốc `Posit_MAC`)

```sh
verilator --lint-only --timing -Irtl/mac_f_mo --top-module posit_mac_f_mo -f rtl/mac_f_mo/mac_f_mo.f
verilator --lint-only --timing -Irtl -GLANES=4 --top-module mac_f_mo_diff_tb -f rtl/mac_f_mo_active.f tb/mac_f_mo_diff_tb.sv
```

Sau khi tái cơ cấu, Verilator 5.032 lint sạch (0 error, 0 warning) cả bốn lõi tự chứa và
ba filelist kết hợp. Kết quả giống hệt bố cục cũ.

Diff testbench mo4 so với MAC-F (`scripts/verify_mac_f_mo.py all`) đã chạy lại trên bố cục mới:
30/30 PASS, 0 mismatch, số đo chu kỳ trùng khớp lượt sign-off 21/11. Xem
[`results/mac_f_mo_20261127_relayout/summary.md`](../results/mac_f_mo_20261127_relayout/summary.md).

`asic/genus_gpdk045_preroute/rtl/`, `releases/*/source/rtl/` và `tb/reference/rtl/` là các
snapshot/reference đã khóa, giữ nguyên bố cục cũ có chủ ý.
