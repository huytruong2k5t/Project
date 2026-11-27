#!/usr/bin/env python3
"""Unit tests (T-A1 for M4 us/sample formula, plus M3 timesim checker & SDF EOF helper tests) for Plan 10."""

from __future__ import annotations

import math
from pathlib import Path
import sys

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import run_app_mo as app_mod  # noqa: E402
import run_timesim_mo as ts_mod  # noqa: E402


def test_ta1_us_per_sample_formula() -> None:
    """T-A1: cycles=10000, K=4, 32 tap, 5.0 ns -> exact us/sample = cycles*5 ns/(K*batches) to 4 decimals."""
    us_1batch = app_mod.calc_us_per_sample_interleaved(10_000, k=4, n_samples=1, period_ns=5.0)
    assert math.isclose(us_1batch, 12.5000, rel_tol=0.0, abs_tol=1e-4)

    us_256 = app_mod.calc_us_per_sample_interleaved(10_000, k=4, n_samples=256, period_ns=5.0)
    expected = (10_000 * 5.0) / (4 * 256 * 1000.0)
    assert math.isclose(us_256, expected, rel_tol=0.0, abs_tol=1e-4)
    assert f"{us_256:.4f}" == "0.0488"


def test_m3_timing_violations_and_output_checker(tmp_path: Path) -> None:
    """Verify M3-B $setup/$hold scanner (xsim & Questa) and M3-A bit-exact/XZ/line-count validator."""
    clean_log = tmp_path / "questa_ok.log"
    clean_log.write_text(
        "# TIMESIM_TB ckpt=default_explore workload=W3 n_in=20 n_out=20 window_cycles=60 xz_violations=0\n",
        encoding="utf-8",
    )
    assert ts_mod.check_timesim_log_timing_violations(clean_log.read_text(encoding="utf-8")) == []

    questa_viol_txt = (
        "# ** Error: $hold( posedge C &&& in_clk_enable_p:251837 ps, "
        "posedge D &&& in_clk_enable_p:251884 ps, 241 ps );\n"
        "#    Time: 251884 ps  Iteration: 1  Instance: /timesim_mo_tb/u_top/u_dut/u_wrapper/\\ops_y_q_reg[11] \n"
    )
    assert len(ts_mod.check_timesim_log_timing_violations(questa_viol_txt)) == 1

    ref_p = tmp_path / "ref.txt"
    out_p = tmp_path / "out.txt"
    ref_p.write_text("40000000 00\n" * 20, encoding="utf-8")
    out_p.write_text("40000000 00\n" * 20, encoding="utf-8")
    ok, _ = ts_mod.check_timesim_output(out_p, ref_p, clean_log, expected_n=20)
    assert ok is True

    out_p.write_text(("40000000 00\n" * 19) + "40000001 00\n", encoding="utf-8")
    ok_bad, info_bad = ts_mod.check_timesim_output(out_p, ref_p, clean_log, expected_n=20)
    assert ok_bad is False
    assert "tx#20" in info_bad["reason"]


def test_close_vivado_sdf_eof_parens(tmp_path: Path) -> None:
    """Verify Vivado write_sdf EOF paren closure preserves prefix byte-identically and no-ops if balanced."""
    raw_sdf = tmp_path / "raw.sdf"
    dst_sdf = tmp_path / "closed.sdf"
    raw_body = (
        "(DELAYFILE\n"
        '(SDFVERSION "3.0" )\n'
        '(CELL\n  (CELLTYPE "FDRE")\n  (INSTANCE reg0)\n'
        "  (DELAY (ABSOLUTE (IOPATH C Q (274.0:340.0:340.0) (274.0:340.0:340.0))))\n"
    )
    raw_sdf.write_text(raw_body, encoding="utf-8")
    diff = ts_mod._close_vivado_sdf_eof_parens(raw_sdf, dst_sdf)
    assert diff == 2
    closed_txt = dst_sdf.read_text(encoding="utf-8")
    assert closed_txt.startswith(raw_body.rstrip())
    assert closed_txt.count("(") == closed_txt.count(")")
    assert ts_mod.SDF_TUPLE_RE.findall(closed_txt) == ts_mod.SDF_TUPLE_RE.findall(raw_body)

    # Balanced input -> diff == 0
    bal_sdf = tmp_path / "bal_out.sdf"
    assert ts_mod._close_vivado_sdf_eof_parens(dst_sdf, bal_sdf) == 0
