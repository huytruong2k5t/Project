#!/usr/bin/env python3
"""Unit tests (T-W1, T-W2, T-W3, path classifier, G0-G3 builders) for Plan 10 M1."""

from __future__ import annotations

import csv
import json
import math
from pathlib import Path
import subprocess
import sys

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import run_pnr_sweep as pnr  # noqa: E402
import summarize_mo_whole_design as mod  # noqa: E402


def _make_g1_row(period_ns: float, *, wns_all: float, wns_r2r: float = 1.5, whs_all: float = 0.03, whs_r2r: float = 0.03) -> dict:
    return {
        "variant": "mo4",
        "period_ns": f"{period_ns:.3f}",
        "io_mode": "A",
        "place_dir": "Default",
        "route_dir": "Default",
        "physopt": 0,
        "lut": 1690,
        "ff": 1648,
        "dsp": 0,
        "bram": 0,
        "wns_all": wns_all,
        "whs_all": whs_all,
        "wns_r2r": wns_r2r,
        "whs_r2r": whs_r2r,
        "r2r_levels": 4,
        "r2r_datapath_ns": 5.0,
        "r2r_start": "a/C",
        "r2r_end": "b/D",
        "unrouted_nets": 0,
        "drc_errors": 0,
        "runtime_s": 100.0,
        "pass_r2r": True,
    }


def _make_g2_rows(p_star: float, k_p: int, k_next: int) -> list[dict]:
    p_next = round(p_star + 0.2, 3)
    rows: list[dict] = []
    for p_val, pass_cnt in ((p_star, k_p), (p_next, k_next)):
        for idx, place in enumerate(pnr.PLACE_SET):
            ok = idx < pass_cnt
            rows.append(
                {
                    "variant": "mo4",
                    "period_ns": f"{p_val:.3f}",
                    "io_mode": "A",
                    "place_dir": place,
                    "route_dir": pnr.route_for_place(place),
                    "physopt": 0,
                    "lut": 1695,
                    "ff": 1648,
                    "dsp": 0,
                    "bram": 0,
                    "wns_all": (0.050 if ok else -0.050),
                    "whs_all": 0.030,
                    "wns_r2r": 1.200,
                    "whs_r2r": 0.030,
                    "r2r_levels": 4,
                    "r2r_datapath_ns": 5.0,
                    "r2r_start": "a/C",
                    "r2r_end": "b/D",
                    "unrouted_nets": 0,
                    "drc_errors": 0,
                    "runtime_s": 100.0,
                    "pass_r2r": True,
                }
            )
    return rows


def test_tw1_monotonic_p_star() -> None:
    """T-W1: Monotonic P* selection (6.8 ns monotonic vs 7.0 ns non-monotonic when 6.6 passes and 6.8 fails)."""
    # Monotonic case: fail 6.0..6.6, pass 6.8..7.6 -> P* = 6.8 ns, monotonic
    g1_mono = [
        _make_g1_row(p, wns_all=(0.05 if p >= 6.8 else -0.10))
        for p in (6.0, 6.2, 6.4, 6.6, 6.8, 7.0, 7.2, 7.4, 7.6)
    ]
    res1 = mod.select_monotonic_p_star(g1_mono, variant="mo4")
    assert math.isclose(res1["p_star_ns"], 6.8, abs_tol=1e-6)
    assert res1["non_monotonic"] is False

    # Non-monotonic case: pass 6.6, fail 6.8, pass 7.0..7.6 -> P* = 7.0 ns with non-monotonic flag
    g1_non = [
        _make_g1_row(p, wns_all=(0.05 if (p == 6.6 or p >= 7.0) else -0.10))
        for p in (6.0, 6.2, 6.4, 6.6, 6.8, 7.0, 7.2, 7.4, 7.6)
    ]
    res2 = mod.select_monotonic_p_star(g1_non, variant="mo4")
    assert math.isclose(res2["p_star_ns"], 7.0, abs_tol=1e-6)
    assert res2["non_monotonic"] is True
    assert "không đơn điệu" in res2["note"]

    # Also verify run_pnr_sweep.select_g1_p_star agrees cleanly
    p_s1, nm1, _ = pnr.select_g1_p_star(g1_mono)
    p_s2, nm2, _ = pnr.select_g1_p_star(g1_non)
    assert math.isclose(p_s1, 6.8, abs_tol=1e-6) and nm1 is False
    assert math.isclose(p_s2, 7.0, abs_tol=1e-6) and nm2 is True


def _write_valid_run_artifacts(out_dir: Path, rows: list[dict]) -> None:
    """Create minimal valid XDC/route_metrics/execution.json files for CLI integration tests."""
    for r in rows:
        p_str = r["period_ns"]
        run_id = f"{r['variant']}_{p_str.replace('.', 'p')}_{r['io_mode']}_{r['place_dir']}_{r['route_dir']}_po{r['physopt']}"
        rdir = out_dir / run_id
        rdir.mkdir(parents=True, exist_ok=True)
        (rdir / "constraints_used.xdc").write_text(
            f"create_clock -name clk -period {p_str} [get_ports clk]\n"
            "set_clock_uncertainty -setup 0.100 [get_clocks clk]\n"
            "set_clock_uncertainty -hold 0.100 [get_clocks clk]\n"
            "set_input_delay -clock clk -max 2.500 $inputs\n"
            "set_input_delay -clock clk -min 2.500 $inputs\n"
            "set_output_delay -clock clk -max 0.500 $outputs\n"
            "set_output_delay -clock clk -min 0.000 $outputs\n",
            encoding="utf-8",
        )
        (rdir / "effective_constraints_routed.xdc").write_text(
            f"create_clock -period {p_str} -name clk [get_ports clk]\n",
            encoding="utf-8",
        )
        start_pin = r.get("all_start", "rst_n")
        end_pin = r.get("all_end", "in_ready")
        (rdir / "route_metrics.txt").write_text(
            f"ALL_SETUP|slack={float(r['wns_all']):.3f}|req={p_str}|datapath=5.000|levels=3|group=clk|start={start_pin}|end={end_pin}\n"
            f"ALL_HOLD|slack={float(r['whs_all']):.3f}|req=0.000|datapath=0.300|levels=1|group=clk|start=u_dut/a/C|end=u_dut/b/D\n"
            f"REG2REG_CLK_SETUP|slack={float(r['wns_r2r']):.3f}|req={p_str}|datapath=4.500|levels=4|group=clk|start=u_dut/a/C|end=u_dut/b/D\n"
            f"REG2REG_ANY_SETUP|slack={float(r['wns_r2r']):.3f}|req={p_str}|datapath=4.500|levels=4|group=clk|start=u_dut/a/C|end=u_dut/b/D\n"
            f"REG2REG_CLK_HOLD|slack={float(r['whs_r2r']):.3f}|req=0.000|datapath=0.300|levels=1|group=clk|start=u_dut/a/C|end=u_dut/b/D\n",
            encoding="utf-8",
        )
        grp = "G0" if p_str == "5.000" else ("G1" if r["place_dir"] == "Default" and r["route_dir"] == "Default" else "G2")
        (rdir / "execution.json").write_text(json.dumps({"group": grp, "run_id": run_id}), encoding="utf-8")


def test_tw2_publish_rules_and_cli_nonzero(tmp_path: Path) -> None:
    """T-W2 + R2/R3: Publish rules, strict 8-run enforcement per period, and Windows cp1252-safe CLI output."""
    p_star = 6.8

    # (a) 8/8 @ P*
    a = mod.apply_whole_design_publish_rule(p_star, _make_g2_rows(p_star, 8, 8))
    assert a["exit_code"] == 0
    assert math.isclose(a["published_period_ns"], 6.8, abs_tol=1e-6)
    assert "8/8" in a["statement"]

    # (b) 7/8 @ P*, 8/8 @ P*+0.2
    b = mod.apply_whole_design_publish_rule(p_star, _make_g2_rows(p_star, 7, 8))
    assert b["exit_code"] == 0
    assert math.isclose(b["published_period_ns"], 6.8, abs_tol=1e-6)
    assert "7/8" in b["statement"]
    assert math.isclose(b["guaranteed_period_ns"], 7.0, abs_tol=1e-6)

    # (c) 5/8 @ P*, 6/8 @ P*+0.2
    c = mod.apply_whole_design_publish_rule(p_star, _make_g2_rows(p_star, 5, 6))
    assert c["exit_code"] == 0
    assert math.isclose(c["published_period_ns"], 7.0, abs_tol=1e-6)
    assert "6/8" in c["statement"]

    # (d) 5/8 @ P*, 5/8 @ P*+0.2 -> "chưa xác định", exit != 0 (direct + CLI subprocess)
    d = mod.apply_whole_design_publish_rule(p_star, _make_g2_rows(p_star, 5, 5))
    assert d["exit_code"] != 0
    assert "chưa xác định" in d["statement"]

    # R3: Reject invalid run count (< 8 or > 8 per period, or contaminated by po1 / io_mode=B)
    g2_7rows = [r for r in _make_g2_rows(p_star, 8, 8) if not (r["period_ns"] == "6.800" and r["place_dir"] == "Default")]
    assert len([r for r in g2_7rows if r["period_ns"] == "6.800"]) == 7
    r_7 = mod.apply_whole_design_publish_rule(p_star, g2_7rows)
    assert r_7["exit_code"] != 0 and r_7["status"] == "INVALID_COUNT" and "7/8" in r_7["statement"]

    g2_9rows = _make_g2_rows(p_star, 8, 8) + [{**_make_g2_rows(p_star, 8, 8)[0], "place_dir": "ExtraPlace"}]
    r_9 = mod.apply_whole_design_publish_rule(p_star, g2_9rows)
    assert r_9["exit_code"] != 0 and r_9["status"] == "INVALID_COUNT" and "9/8" in r_9["statement"]

    # 7 valid A/po0 rows + 1 po1 row must NOT pass as 8 rows
    g2_po1 = g2_7rows + [{**_make_g2_rows(p_star, 8, 8)[0], "physopt": 1}]
    r_po1 = mod.apply_whole_design_publish_rule(p_star, g2_po1)
    assert r_po1["exit_code"] != 0 and r_po1["status"] == "INVALID_COUNT"

    g0_row = {
        "variant": "mo4", "period_ns": "5.000", "io_mode": "A", "place_dir": "Default",
        "route_dir": "Explore", "physopt": 0, "lut": 1695, "ff": 1648, "dsp": 0, "bram": 0,
        "wns_all": -1.912, "whs_all": 0.032, "wns_r2r": 0.070, "whs_r2r": 0.032,
        "r2r_levels": 2, "r2r_datapath_ns": 4.628, "r2r_start": "a/C", "r2r_end": "in_ready",
        "unrouted_nets": 0, "drc_errors": 0, "runtime_s": 10.0, "pass_r2r": True,
    }
    g1_rows = [
        _make_g1_row(p, wns_all=(0.05 if p >= 6.8 else -0.10))
        for p in (6.0, 6.2, 6.4, 6.6, 6.8, 7.0, 7.2, 7.4, 7.6)
    ]

    # CLI check for case (d): nonzero exit WITHOUT UnicodeEncodeError / Traceback
    out_dir_d = tmp_path / "wd_undef"
    out_dir_d.mkdir(parents=True)
    rows_d = [g0_row, *g1_rows, *_make_g2_rows(p_star, 5, 5)]
    _write_valid_run_artifacts(out_dir_d, rows_d)
    pnr.write_summary_csv(out_dir_d / "summary.csv", rows_d)
    res_d = subprocess.run(
        [sys.executable, str(SCRIPTS_DIR / "summarize_mo_whole_design.py"), "--out-dir", str(out_dir_d)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    combined_d = res_d.stdout + res_d.stderr
    assert res_d.returncode != 0
    assert "UnicodeEncodeError" not in combined_d and "Traceback" not in combined_d
    assert "chưa xác định" in combined_d

    # CLI PASS check for case (a): 8/8 @ P* exits cleanly with code 0 even under Windows cp1252!
    out_dir_a = tmp_path / "wd_pass"
    out_dir_a.mkdir(parents=True)
    rows_a = [g0_row, *g1_rows, *_make_g2_rows(p_star, 8, 8)]
    _write_valid_run_artifacts(out_dir_a, rows_a)
    pnr.write_summary_csv(out_dir_a / "summary.csv", rows_a)
    res_a = subprocess.run(
        [sys.executable, str(SCRIPTS_DIR / "summarize_mo_whole_design.py"), "--out-dir", str(out_dir_a)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    combined_a = res_a.stdout + res_a.stderr
    assert res_a.returncode == 0, combined_a
    assert "UnicodeEncodeError" not in combined_a and "Traceback" not in combined_a
    assert "M1-C [PASS]" in combined_a and "8/8" in combined_a


def test_r8_p_star_consistency_between_runner_and_summarizer() -> None:
    """R8: run_pnr_sweep.select_g1_p_star and summarize_mo_whole_design.select_monotonic_p_star match when all fail & on extended 7.8-10.0 ns."""
    # Case 1: All G1 periods fail -> both return None, non_monotonic=False
    all_fail = [_make_g1_row(p, wns_all=-0.10) for p in (6.0, 6.2, 6.4, 6.6, 6.8, 7.0, 7.2, 7.4, 7.6)]
    p1, nm1, _ = pnr.select_g1_p_star(all_fail)
    s1 = mod.select_monotonic_p_star(all_fail, variant="mo4")
    assert p1 is None and s1["p_star_ns"] is None
    assert nm1 is False and s1["non_monotonic"] is False

    # Case 2: Extended 7.8..10.0 ns monotonic pass at 8.5 ns
    ext_mono = all_fail + [
        _make_g1_row(p, wns_all=(0.05 if p >= 8.5 else -0.05))
        for p in (7.8, 8.0, 8.5, 9.0, 10.0)
    ]
    p2, nm2, _ = pnr.select_g1_p_star(ext_mono)
    s2 = mod.select_monotonic_p_star(ext_mono, variant="mo4")
    assert math.isclose(p2, 8.5, abs_tol=1e-6) and math.isclose(s2["p_star_ns"], 8.5, abs_tol=1e-6)
    assert nm2 is False and s2["non_monotonic"] is False

    # Case 3: Extended 7.8..10.0 ns non-monotonic (8.0 pass, 8.5 fail, 9.0..10.0 pass -> 9.0 ns)
    ext_non = all_fail + [
        _make_g1_row(p, wns_all=(0.05 if (p == 8.0 or p >= 9.0) else -0.05))
        for p in (7.8, 8.0, 8.5, 9.0, 10.0)
    ]
    p3, nm3, _ = pnr.select_g1_p_star(ext_non)
    s3 = mod.select_monotonic_p_star(ext_non, variant="mo4")
    assert math.isclose(p3, 9.0, abs_tol=1e-6) and math.isclose(s3["p_star_ns"], 9.0, abs_tol=1e-6)
    assert nm3 is True and s3["non_monotonic"] is True


def test_tw3_whole_design_requires_all_three_conditions() -> None:
    """T-W3: Whole-design PASS requires WNS_all >= 0, WNS_R2R >= 0, AND WHS >= 0."""
    assert mod.is_pass_whole_design({"wns_all": 0.01, "wns_r2r": -0.01, "whs_all": 0.02, "whs_r2r": 0.02}) is False
    assert mod.is_pass_whole_design({"wns_all": -0.01, "wns_r2r": 0.01, "whs_all": 0.02, "whs_r2r": 0.02}) is False
    assert mod.is_pass_whole_design({"wns_all": 0.01, "wns_r2r": 0.01, "whs_all": -0.001, "whs_r2r": 0.02}) is False
    assert mod.is_pass_whole_design({"wns_all": 0.01, "wns_r2r": 0.01, "whs_all": 0.02, "whs_r2r": -0.001}) is False
    assert mod.is_pass_whole_design({"wns_all": 0.01, "wns_r2r": 0.01, "whs_all": 0.02, "whs_r2r": 0.02}) is True


def test_path_classifier_and_g_group_builders() -> None:
    """Verify path classification (in->out, in->reg, reg->out, reg->reg) and G0..G3 sweep builders."""
    assert mod.classify_path_type("rst_n", "in_ready") == "in→out"
    assert mod.classify_path_type("cfg_n[0]", "u_dut/reg/D") == "in→reg"
    assert mod.classify_path_type("u_dut/busy_q/C", "in_ready") == "reg→out"
    assert mod.classify_path_type("u_dut/a/C", "u_dut/b/D") == "reg→reg"

    g0 = pnr.build_g0_points()
    g1 = pnr.build_g1_points()
    g2 = pnr.build_g2_points(6.8)
    g3 = pnr.build_g3_points()

    assert len(g0) == 1 and g0[0].run_id == "mo4_5p000_A_Default_Explore_po0"
    assert len(g1) == 9 and all(p.period_ns >= 6.0 for p in g1)
    assert len(g2) == 16 and {p.period_str for p in g2} == {"6.800", "7.000"}
    assert len(g3) == 18 and {p.variant for p in g3} == {"mo1", "mo2"}
