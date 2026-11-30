# mo4-final — Bản thảo hội đồng Posit MAC (lõi đa làn mo4)

Bản thảo hội đồng với datapath cập nhật ngày 24/11/2026. Nguồn `mo4-final.tex`, PDF `mo4-final.pdf` (101 trang A4).

- `chapters/` — các chương, phụ lục, `datapath/` (hình TikZ), `tables/`, `references.bib`.
  Chương 3 (`03_mo*.tex`) có Thuật toán 3.1–3.5 bám RTL khóa `mac_f_mo_200mhz_20261121`.
- `figures/` — logo, hai hình dùng ở chương 2 và 5, cùng 12 hình datapath vector trong `datapath/`.
- `DOI_CHIEU_DATAPATH_MO4.md` — đối chiếu hình chương 3 với RTL.
- `tools/check_report_numbers.py` — kiểm số liệu trong `.tex`.
- 22/11/2026: chương 4–6, tóm tắt, abstract, ch. 1–2 viết lại quanh `mo4` với số Plan 10
  (`Posit_MAC/results/mo4_extra_20261121/`). Chi tiết lõi tham chiếu/đối chứng chuyển sang
  phụ lục.
- 22/11/2026 (đợt 2): ba phụ lục chi tiết gộp thành `chapters/pa_ref.tex` (≈5 tr); bỏ mọi
  đường dẫn/tên tệp khỏi báo cáo; thuật ngữ chuyên ngành giữ tiếng Anh, có "Danh mục thuật
  ngữ" ở đầu; ghi chú bảng dùng `\tablenote`.
- 25/11/2026: Ch.1 viết lại theo góc mo4 (hai chế độ sử dụng, câu hỏi đánh giá mới); phụ lục giao diện
  cũ (`appendices.tex`) bị bỏ, giao diện MAC-F/NF/Quire gộp vào Phụ lục A; ký hiệu/từ viết tắt
  tách khỏi danh mục thuật ngữ, danh sách thuật toán có số trang; bỏ mọi tham chiếu SPEC.
- `tools/check_report_numbers.py` vẫn viết cho cây `council/` cũ, chưa áp dụng được cho cây này.
- 28/11/2026: đã xóa thư mục `_unused/` (các `.tex` không còn được include) và gói bản thảo cũ
  `../_archive_20261121.zip` (council, phaseA/B, báo cáo tiến độ). Thư mục `doc/` giờ chỉ còn `mo4-final/`.
- 30/11/2026: thêm §4.6 "Kiểm chứng trên phần cứng" (kit ZYNQ_MINI, xc7z020 @ 100 MHz, 18.787/18.787
  so golden, ILA): Hình 4.2 (TikZ), 4.3–4.4 (ảnh trong `figures/zynq/`), Bảng 4.7–4.8; sửa giới hạn §4,
  ma trận bằng chứng, ch. 6, hướng phát triển, Tóm tắt/Abstract, từ viết tắt (AXI, ILA, PL/PS, UART,
  XADC). PDF **100 trang**. Sau đó thêm Hình 4.4 (ảnh serial monitor UART của Vitis, `figures/zynq/uart_result.png`), ILA thành Hình 4.5; PDF **101 trang**. Nguồn bằng chứng: `Posit_MAC/results/zynq_mini_bringup_20261129/`.
- `.build/` (output biên dịch) và `.tools/` (tectonic cùng cache, dùng cho lệnh bên dưới) là thư mục ẩn.

## Biên dịch (PowerShell, từ thư mục này)

```powershell
New-Item -ItemType Directory -Force -Path '.build' | Out-Null
$env:TECTONIC_CACHE_DIR = (Resolve-Path -LiteralPath '.tools/cache').Path
$env:LOCALAPPDATA = (Resolve-Path -LiteralPath '.tools/localappdata').Path
$env:APPDATA = (Resolve-Path -LiteralPath '.tools/appdata').Path
& '.tools/tectonic-0.17.0/tectonic.exe' --only-cached --untrusted --keep-logs --outdir .build mo4-final.tex
```
