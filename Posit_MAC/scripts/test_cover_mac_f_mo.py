#!/usr/bin/env python3
"""Unit tests (T-C1, T-C2, T-C3, and M2-F threshold evaluator) for Plan 10 M2 coverage."""

from __future__ import annotations

from collections import Counter
from pathlib import Path
import subprocess
import sys

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import cover_mac_f_mo as mod  # noqa: E402
from verify_mac_f_mo import EXPECTED_ACCEPTED, EXPECTED_LANES  # noqa: E402


def _cov_line(*, file_rel: str, lineno: int, page: str, hit: int, hier: str = "u_dut", detail: str = "sig") -> str:
    payload = "\x01".join([
        f"f\x02/work/Posit_MAC/{file_rel}",
        f"l\x02{lineno}",
        f"n\x02{detail}",
        f"page\x02{page}",
        f"h\x02{hier}",
    ])
    return f"C '{payload}' {hit}"


def test_tc1_scope_excludes_mac_f_ref_and_non_mo_rtl(tmp_path: Path) -> None:
    """T-C1: Fake coverage.dat with rtl/mac_f/* (100% hit) + rtl/mac_f_mo/* must count ONLY rtl/mac_f_mo/*."""
    dat_file = tmp_path / "mixed.dat"
    lines = [
        "# SystemC::Coverage-3",
        # REF files that must NOT be counted
        _cov_line(file_rel="rtl/mac_f/mac_f_wrapper.sv", lineno=10, page="v_line/mac_f_wrapper", hit=999),
        _cov_line(file_rel="rtl/mac_f/posit_mac_f.sv", lineno=12, page="v_branch/posit_mac_f", hit=999),
        _cov_line(file_rel="rtl/mac_f_mo/posit_add.sv", lineno=20, page="v_toggle/posit_add", hit=999),
        _cov_line(file_rel="tb/mac_f_mo_diff_tb.sv", lineno=50, page="v_line/tb", hit=999),
        # Only 1 of 2 rtl/mac_f_mo lines hit -> 50% line (not inflated to 75% by mac_f!)
        _cov_line(file_rel="rtl/mac_f_mo/mac_f_mo_wrapper.sv", lineno=100, page="v_line/mac_f_mo_wrapper", hit=10, detail="a"),
        _cov_line(file_rel="rtl/mac_f_mo/mac_f_mo_wrapper.sv", lineno=101, page="v_line/mac_f_mo_wrapper", hit=0, detail="b"),
        _cov_line(file_rel="rtl/mac_f_mo/mac_f_mo_wrapper.sv", lineno=102, page="v_branch/mac_f_mo_wrapper", hit=10, detail="c"),
        _cov_line(file_rel="rtl/mac_f_mo/mac_f_mo_wrapper.sv", lineno=103, page="v_toggle/mac_f_mo_wrapper", hit=10, detail="d"),
    ]
    dat_file.write_text("\n".join(lines) + "\n", encoding="utf-8")

    parsed = mod.read_mo_coverage_dat(dat_file)
    assert len(parsed) == 4
    assert all(meta["source"].startswith("rtl/mac_f_mo/") for meta, _ in parsed.values())

    rep = mod.compute_structural_report({4: [dat_file]}, waivers=[], out_dir=tmp_path)
    l4 = rep["L4"]
    assert list(l4["by_file"].keys()) == ["rtl/mac_f_mo/mac_f_mo_wrapper.sv"]
    # line = v_line (2) + v_branch (1) = 3 total, 2 hit -> 66.67%
    assert l4["raw"]["v_line"]["total"] == 3
    assert l4["raw"]["v_line"]["hit"] == 2
    assert l4["raw"]["v_branch"]["total"] == 1 and l4["raw"]["v_branch"]["hit"] == 1
    assert l4["raw"]["v_toggle"]["total"] == 1 and l4["raw"]["v_toggle"]["hit"] == 1


def _write_all_complete_cov_logs(logs_dir: Path) -> None:
    logs_dir.mkdir(parents=True, exist_ok=True)
    for tid, exp in EXPECTED_ACCEPTED.items():
        if tid == "T1":
            continue
        for lanes in EXPECTED_LANES:
            (logs_dir / f"{tid}_L{lanes}.log").write_text(
                f"RESULT test={tid} lanes={lanes} accepted={exp} completed={exp} mismatches=0 PASS\n",
                encoding="utf-8",
            )
    for lanes in EXPECTED_LANES:
        exp_ext = mod.expected_cov_ext_accepted(lanes)
        (logs_dir / f"T_COV_EXT_L{lanes}.log").write_text(
            f"RESULT test=T_COV_EXT lanes={lanes} accepted={exp_ext} completed={exp_ext} mismatches=0 PASS\n",
            encoding="utf-8",
        )


def test_tc2_waiver_validation_and_cli_exit(tmp_path: Path) -> None:
    """T-C2: Waiver missing reason/proof or pointing to non-existent line fails cleanly; valid waiver passes."""
    # Valid waiver pointing to an existing line of rtl/mac_f_mo/mac_f_mo_wrapper.sv
    valid_doc = tmp_path / "waivers_ok.md"
    valid_doc.write_text(
        "| File:Dòng | Loại | LANES | Lý do không đạt được | Bằng chứng |\n"
        "|---|---|---:|---|---|\n"
        "| `rtl/mac_f_mo/mac_f_mo_wrapper.sv:38` | v_line | 1,2,4 | Chỉ chạy ở tham số LANES không hợp lệ | `generate if ((LANES!=1)&&(LANES!=2)&&(LANES!=4))` và assertion |\n",
        encoding="utf-8",
    )
    ws = mod.parse_and_validate_waivers(valid_doc)
    assert len(ws) == 1 and ws[0]["start_line"] == 38

    # Missing reason -> ValueError + CLI check exit != 0
    bad_no_reason = tmp_path / "waivers_no_reason.md"
    bad_no_reason.write_text(
        "| File:Dòng | Loại | LANES | Lý do không đạt được | Bằng chứng |\n"
        "|---|---|---:|---|---|\n"
        "| `rtl/mac_f_mo/mac_f_mo_wrapper.sv:38` | v_line | 1,2,4 | - | generate guard LANES |\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="Lý do"):
        mod.parse_and_validate_waivers(bad_no_reason)

    # Non-existent line number -> ValueError
    bad_line = tmp_path / "waivers_bad_line.md"
    bad_line.write_text(
        "| File:Dòng | Loại | LANES | Lý do không đạt được | Bằng chứng |\n"
        "|---|---|---:|---|---|\n"
        "| `rtl/mac_f_mo/mac_f_mo_wrapper.sv:99999` | v_line | 4 | Dòng không tồn tại | bằng chứng giả định hợp lệ |\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="out of bounds"):
        mod.parse_and_validate_waivers(bad_line)

    # CLI check exits non-zero when --waivers invalid
    cov_dir = tmp_path / "cov_logs_ok"
    _write_all_complete_cov_logs(cov_dir / "logs")
    res_bad = subprocess.run(
        [sys.executable, str(SCRIPTS_DIR / "cover_mac_f_mo.py"), "check", "--out", str(cov_dir), "--waivers", str(bad_no_reason)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    assert res_bad.returncode != 0


def test_tc3_detects_truncated_transactions_and_missing_cov_ext(tmp_path: Path) -> None:
    """T-C3 + R4: Reject `T2 lanes=4 accepted=50000` and missing/wrong `T_COV_EXT` with exit != 0; pass complete logs."""
    full_dir = tmp_path / "cov_full"
    logs_full = full_dir / "logs"
    _write_all_complete_cov_logs(logs_full)
    res_ok = subprocess.run(
        [sys.executable, str(SCRIPTS_DIR / "cover_mac_f_mo.py"), "check", "--out", str(full_dir)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    assert res_ok.returncode == 0, res_ok.stdout + res_ok.stderr

    # Replace T2 L4 with truncated count=50000
    (logs_full / "T2_L4.log").write_text(
        "RESULT test=T2 lanes=4 accepted=50000 completed=50000 mismatches=0 PASS\n",
        encoding="utf-8",
    )
    res_bad = subprocess.run(
        [sys.executable, str(SCRIPTS_DIR / "cover_mac_f_mo.py"), "check", "--out", str(full_dir)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    assert res_bad.returncode != 0
    combined = res_bad.stdout + res_bad.stderr
    assert "T2" in combined and "50000" in combined

    # R4: Restore T2_L4 and delete T_COV_EXT_L2 -> must fail naming T_COV_EXT & L2
    _write_all_complete_cov_logs(logs_full)
    (logs_full / "T_COV_EXT_L2.log").unlink()
    res_no_ext = subprocess.run(
        [sys.executable, str(SCRIPTS_DIR / "cover_mac_f_mo.py"), "check", "--out", str(full_dir)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    assert res_no_ext.returncode != 0
    comb_no_ext = res_no_ext.stdout + res_no_ext.stderr
    assert "T_COV_EXT" in comb_no_ext and "L2" in comb_no_ext

    # R4: Wrong accepted count on T_COV_EXT_L2 -> must fail
    (logs_full / "T_COV_EXT_L2.log").write_text(
        "RESULT test=T_COV_EXT lanes=2 accepted=15000 completed=15000 mismatches=0 PASS\n",
        encoding="utf-8",
    )
    res_bad_ext = subprocess.run(
        [sys.executable, str(SCRIPTS_DIR / "cover_mac_f_mo.py"), "check", "--out", str(full_dir)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    assert res_bad_ext.returncode != 0
    assert "T_COV_EXT" in (res_bad_ext.stdout + res_bad_ext.stderr)


def test_m2f_functional_bin_thresholds() -> None:
    """Verify M2-F required bin sets and >=100 (>=20 reset) pass/fail enforcement."""
    bins_by_lanes = {}
    for lanes in (1, 2, 4):
        reqs = mod.expected_functional_bins(lanes)
        bins_by_lanes[lanes] = Counter({b: min_h for b, min_h in reqs.items()})
    assert mod.evaluate_functional_bins(bins_by_lanes)["all_passed"] is True

    # Drop one reset bin below 20 -> must fail
    bins_by_lanes[4]["reset_inflight/k_4"] = 19
    res = mod.evaluate_functional_bins(bins_by_lanes)
    assert res["all_passed"] is False
    assert res["per_lanes"]["L4"]["failed_bins"][0]["bin"] == "reset_inflight/k_4"
