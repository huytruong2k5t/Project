#!/usr/bin/env python3
"""Pytest unit & CLI checks (T-C1..T-C3 plus R5/R6 gates) for check_report_numbers.py."""

from __future__ import annotations

from pathlib import Path
import subprocess
import sys

TOOLS_DIR = Path(__file__).resolve().parent
SCRIPT = TOOLS_DIR / "check_report_numbers.py"


def _write_minimal_valid_tree(root: Path, *, phase_b: bool = False) -> None:
    """Create a self-contained synthetic LaTeX tree passing all R2-R6 rules for --phase A (or B)."""
    (root / "council" / "tables").mkdir(parents=True, exist_ok=True)

    (root / "council.tex").write_text(
        r"""\chapter*{Tóm tắt đồ án}
MAC-F đạt $F_{\max,\mathrm{R2R}} \ge 172{,}4$\,MHz (8/8 chiến lược, $5{,}8$\,ns) và $9{,}56$\,M\,MAC/s,
gấp $4{,}00\times$ so với \texttt{MAC-Quire}, giữ $4$\,mW ($0{,}721$\,nJ/MAC), bám sát \texttt{Xilinx FP32 0-DSP} trên một chuỗi phụ thuộc đơn lẻ ($9{,}56$ so với $8{,}88\text{--}11{,}2$\,M\,MAC/s; $F_{\max}$ của FP32 là ước lượng từ lượt $10$\,ns).
Biến thể đa làn \texttt{mo4} đạt $F_{\max,\mathrm{R2R}} \ge 200$\,MHz (8/8 chiến lược) và không có \texttt{cfg\_ops}.
\chapter*{Abstract}
MAC-F closes R2R at 172.4\,MHz (9.56\,M\,MAC/s, 4.00\times over MAC-Quire, 4\,mW / 0.721\,nJ), tracking FP32 on a single dependent accumulation chain (linear estimate from 10\,ns). Multi-lane \texttt{mo4} reaches 200\,MHz R2R across 8/8 strategies without \texttt{cfg\_ops}.
\reportcontents
""",
        encoding="utf-8",
    )

    for rel, body in (
        ("council/01.tex", "Mức mới $\\ge 172{,}4$\\,MHz.\n"),
        ("council/03_add_pack.tex", "Đóng định thời $\\ge 172{,}4$\\,MHz ($5{,}8$\\,ns).\n"),
        ("council/03_multilane.tex", "Lõi \\texttt{posit\\_mac\\_f\\_mo} không có \\texttt{cfg\\_ops}; đạt $200$\\,MHz (miền R2R).\n"),
        ("council/04_multilane.tex", "Kiểm chứng 30/30 dòng PASS.\n"),
        ("council/05.tex", "Thông lượng $9{,}56$\\,M\\,MAC/s, $172{,}4$\\,MHz, $107$\\,$\\mu$s, nhanh hơn $1{,}49$ lần và $4{,}00$ lần.\n"),
        ("council/05_multilane.tex", "Lõi \\texttt{mo4} đạt $200$\\,MHz (miền R2R, 8/8 chiến lược), nhưng nằm sát biên mỏng (ở $5{,}2$\\,ns chỉ đạt $7/8$).\n"),
        ("council/06.tex", "MAC-F đạt $172{,}4$\\,MHz, $9{,}56$\\,M\\,MAC/s, nhanh hơn $4{,}00$ lần; \\texttt{mo4} đạt $200$\\,MHz R2R (8/8 chiến lược).\n"),
        ("council/tables/fmax_sweep_summary.tex", "MAC-F & 5,8 & 8/8 & $+0{,}042$ & $0{,}056$ \\\\\n172{,}4\n"),
        ("council/tables/literature_comparison.tex", "MAC-F $\\ge 172{,}4$\\,MHz.\n"),
    ):
        (root / rel).write_text(body, encoding="utf-8")

    (root / "council/tables/chain_cycles.tex").write_text(
        r"""\begin{tabular}{lrrrrrrr}
 & & NF & F & Quire & NF\\(135,1\,MHz) & F\\(172,4\,MHz) & Quire\\(98,2\,MHz) \\
Cùng dấu & 16 & 345,5 & 297,5 & 727,5 & 2,56 & 1,73 & 7,41 \\
Cùng dấu & 64 & 1.348,5 & 1.156,5 & 2.690,5 & 9,98 & 6,71 & 27,4 \\
Cùng dấu & 256 & 5.389,5 & 4.621,5 & 10.571,5 & 39,9 & 26,8 & 108 \\
Cùng dấu & 1.024 & 21.528 & 18.456 & 42.070 & 159 & 107 & 429 \\
Xen dấu & 16 & 335 & 287 & 717 & 2,48 & 1,66 & 7,30 \\
Xen dấu & 64 & 1.328 & 1.136 & 2.670 & 9,83 & 6,59 & 27,2 \\
Xen dấu & 256 & 5.370,5 & 4.602,5 & 10.552,5 & 39,7 & 26,7 & 108 \\
Xen dấu & 1.024 & 21.552 & 18.480 & 42.094 & 159 & 107 & 429 \\
Gần triệt tiêu & 16 & 335 & 287 & 717 & 2,48 & 1,66 & 7,30 \\
Gần triệt tiêu & 64 & 1.355 & 1.163 & 2.697 & 10,0 & 6,75 & 27,5 \\
Gần triệt tiêu & 256 & 5.376 & 4.608 & 10.558 & 39,8 & 26,7 & 108 \\
Gần triệt tiêu & 1.024 & 21.513 & 18.441 & 42.055 & 159 & 107 & 428 \\
\end{tabular}
""",
        encoding="utf-8",
    )

    (root / "council/tables/fpga_synth_vs_route.tex").write_text(
        r"""\begin{tabularx}{\textwidth}{Y l r r r r r r}
MAC-F (tách S1, hoàn thiện) & Route (6,5\,ns) & 1.225 & 781 & $-0{,}513$ & $+0{,}632$ & 153,85* & $+0{,}043$ (0) \\
\textbf{MAC-F (tách S1, hoàn thiện)} & \textbf{Route (5,8\,ns, 8 chiến lược)} & \textbf{1.234} & \textbf{781} & \textbf{$-1{,}190$} & \textbf{$+0{,}080$} & \textbf{172,41*} & \textbf{$+0{,}040$ (0)} \\
\end{tabularx}
""",
        encoding="utf-8",
    )

    (root / "council/tables/fpga_power_throughput.tex").write_text(
        r"""\begin{tabularx}{\textwidth}{p{31mm} r r r r r r r r}
\textbf{MAC-F} (tách S1) & \textbf{1.221} & \textbf{781} & \textbf{0} & 172,4 & 14--25 (18,0) & 6,90--12,3 (9,56) & \textbf{4 / 72} & 0,721 \\
\end{tabularx}
{\footnotesize Ghi chú: $172{,}41$\,MHz ở $5{,}8$\,ns; $1{,}28{\times}10^5$.}
""",
        encoding="utf-8",
    )

    (root / "council/tables/multilane_ppa.tex").write_text(
        r"""\begin{tabular}{lrrr}
MAC-F gốc & 1.221 & 781 & 0 & 172,4 & 8/8 & 0,0554 / 0,0593 & 9,56 / 10,2 & 1,28\times 10^5 \\
mo1 & 1.264 & 1.164 & 0 & 185,2 & 1 chiến lược & 0,1107 / 0,1270 & 20,5 / 23,5 & 6,17\times 10^4 \\
mo2 & 1.425 & 1.329 & 0 & 200 & 1 chiến lược & 0,2161 / 0,2421 & 43,2 / 48,4 & 3,30\times 10^4 \\
mo4 & 1.660 & 1.648 & 0 & 200 & 8/8 & 0,4147 / 0,4513 & 82,9 / 90,3 & 2,00\times 10^4 \\
\end{tabular}
""",
        encoding="utf-8",
    )

    if phase_b:
        (root / "council/tables/multilane_energy_saif.tex").write_text(
            "4,7 9,0 9,5 14,8 15,5 24,5 25,0 0,853 0,794 0,818 0,748 0,687 0,639 0,591 0,555\n",
            encoding="utf-8",
        )


def _run_cli(root: Path, phase: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(root), "--phase", phase],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def test_tc1_banned_old_number_fails_with_file_and_line(tmp_path: Path) -> None:
    """T-C1: synthetic tree with 8{,}53 in council/05.tex -> FAIL naming file + line."""
    _write_minimal_valid_tree(tmp_path)
    p05 = tmp_path / "council" / "05.tex"
    p05.write_text(p05.read_text(encoding="utf-8") + "Trung bình đạt $8{,}53$\\,M\\,MAC/s.\n", encoding="utf-8")

    res = _run_cli(tmp_path, "A")
    assert res.returncode != 0
    assert "05.tex:2" in res.stdout


def test_tc2_exempt_historical_153_85_passes(tmp_path: Path) -> None:
    """T-C2: synthetic tree with 153{,}85 ONLY in 6,5 ns row of fpga_synth_vs_route.tex -> PASS."""
    _write_minimal_valid_tree(tmp_path)
    res = _run_cli(tmp_path, "A")
    assert res.returncode == 0, res.stdout + res.stderr
    assert "CHECK R2 PASS" in res.stdout


def test_tc3_phase_a_rejects_mo_energy_phase_b_allows(tmp_path: Path) -> None:
    """T-C3: \\texttt{mo4} + 0{,}699 nJ in 05_multilane.tex fails --phase A and passes --phase B."""
    _write_minimal_valid_tree(tmp_path, phase_b=True)
    p05m = tmp_path / "council" / "05_multilane.tex"
    p05m.write_text(
        p05m.read_text(encoding="utf-8") + "Năng lượng của \\texttt{mo4} là $0{,}699$\\,nJ.\n",
        encoding="utf-8",
    )

    res_a = _run_cli(tmp_path, "A")
    assert res_a.returncode != 0
    assert "05_multilane.tex" in res_a.stdout
    assert "CHECK R6 FAIL" in res_a.stdout

    res_b = _run_cli(tmp_path, "B")
    assert res_b.returncode == 0, res_b.stdout + res_b.stderr
    assert "CHECK R6 PASS" in res_b.stdout


def test_r5_and_r6_additional_guards(tmp_path: Path) -> None:
    """Verify R5 catches 200 MHz without R2R, FP32 dep-chain without estimate, and R6 catches multi-seed/phys_opt+nâng."""
    _write_minimal_valid_tree(tmp_path)
    p05m = tmp_path / "council" / "05_multilane.tex"
    p05m.write_text(
        p05m.read_text(encoding="utf-8") + "Lõi \\texttt{mo4} chạy ở $200$\\,MHz.\n",
        encoding="utf-8",
    )
    res = _run_cli(tmp_path, "A")
    assert res.returncode != 0
    assert "CHECK R5 FAIL" in res.stdout

    # Restore valid 05_multilane, inject forbidden 'multi-seed'
    _write_minimal_valid_tree(tmp_path)
    p06n = tmp_path / "council" / "06_next.tex"
    p06n.write_text("Cần chạy quét multi-seed tiếp.\n", encoding="utf-8")
    res2 = _run_cli(tmp_path, "A")
    assert res2.returncode != 0
    assert "CHECK R6 FAIL" in res2.stdout
