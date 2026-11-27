#!/usr/bin/env python3
"""Unit tests (T-U1, T-U2, and report parsers) for scripts/summarize_mac_f_mo_ppa.py."""

from __future__ import annotations

import math
from pathlib import Path
import sys
import tempfile

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import summarize_mac_f_mo_ppa as mod  # noqa: E402


def test_tu1_throughput_and_area_time() -> None:
    """T-U1: f=150 MHz, tx/cycle=0.2 -> 30.0 M MAC/s; LUT=2000 -> 66666.667 LUT*ns/MAC."""
    tp = mod.calc_throughput_mmac_s(150.0, 0.2)
    lut_ns = mod.calc_lut_ns_per_mac(2000, 150.0, 0.2)
    assert math.isclose(tp, 30.0, rel_tol=1e-9, abs_tol=1e-9)
    assert math.isclose(lut_ns, 2000.0 * (1000.0 / 150.0) / 0.2, rel_tol=1e-9, abs_tol=1e-9)
    assert round(lut_ns) == 66667


def test_tu2_energy_per_mac() -> None:
    """T-U2: P_dyn=6 mW @ 100 MHz, tx/cycle=0.2 -> 0.300 nJ/MAC."""
    e = mod.calc_energy_nj_per_mac(6.0, 0.2)
    assert math.isclose(e, 0.300, rel_tol=1e-9, abs_tol=1e-9)

    # Cross-check frozen MAC-F baseline: 4 mW, 100000 / 1803500 -> 0.7214 nJ/MAC
    e_macf = mod.calc_energy_nj_per_mac(4.0, 100000.0 / 1803500.0)
    assert math.isclose(e_macf, 0.7214, abs_tol=1e-4)


def test_parse_power_and_hier_utilization() -> None:
    """Verify synthetic Vivado power report and hierarchical utilization mul_iter_core counting."""
    sample_pwr = """
+--------------------------+--------------+
| Total On-Chip Power (W)  | 0.075        |
| Dynamic (W)              | 0.007        |
| Device Static (W)        | 0.068        |
| Confidence Level         | Medium       |
+--------------------------+--------------+
"""
    sample_hier = """
+---------------------------+-----------------------+------------+------------+---------+------+-----+--------+--------+--------------+
|          Instance         |         Module        | Total LUTs | Logic LUTs | LUTRAMs | SRLs | FFs | RAMB36 | RAMB18 | DSP48 Blocks |
+---------------------------+-----------------------+------------+------------+---------+------+-----+--------+--------+--------------+
| mac_f_mo_ppa_top          |                 (top) |       1650 |       1650 |       0 |    0 | 1403|      0 |      0 |            0 |
|   u_dut                   |        posit_mac_f_mo |       1650 |       1650 |       0 |    0 | 1403|      0 |      0 |            0 |
|     u_wrapper             |     mac_f_mo_wrapper  |       1650 |       1650 |       0 |    0 | 1403|      0 |      0 |            0 |
|       gen_lane[0].u_core  |     mul_iter_core_mo  |        130 |        130 |       0 |    0 |  112|      0 |      0 |            0 |
|         (gen_lane[0].u_core) |  mul_iter_core_mo  |        110 |        110 |       0 |    0 |  112|      0 |      0 |            0 |
|       gen_lane[1].u_core  | mul_iter_core_mo__0   |        131 |        131 |       0 |    0 |  112|      0 |      0 |            0 |
|         (gen_lane[1].u_core) | mul_iter_core_mo__0 |       111 |        111 |       0 |    0 |  112|      0 |      0 |            0 |
|       gen_lane[2].u_core  | mul_iter_core_mo__1   |        129 |        129 |       0 |    0 |  112|      0 |      0 |            0 |
|       gen_lane[3].u_core  | mul_iter_core_mo__2   |        130 |        130 |       0 |    0 |  112|      0 |      0 |            0 |
|       u_add               |         posit_add_mo  |        420 |        420 |       0 |    0 |  220|      0 |      0 |            0 |
+---------------------------+-----------------------+------------+------------+---------+------+-----+--------+--------+--------------+
"""
    with tempfile.TemporaryDirectory() as td:
        td_path = Path(td)
        pwr_p = td_path / "power_100mhz.rpt"
        hier_p = td_path / "util_hier.rpt"
        pwr_p.write_text(sample_pwr, encoding="utf-8")
        hier_p.write_text(sample_hier, encoding="utf-8")

        pw = mod.parse_power_report(pwr_p)
        assert math.isclose(pw["p_dyn_mw"], 7.0, abs_tol=1e-6)
        assert pw["confidence"] == "Medium"

        cnt, matched = mod.count_mul_core_instances(hier_p)
        assert cnt == 4
        assert len(matched) == 4


def test_real_t9_and_fp32_baselines() -> None:
    """Ensure real T9 summary and FP32 baseline files parse cleanly."""
    t9 = mod.parse_t9_summary(mod.DEFAULT_T9_SUMMARY)
    assert math.isclose(t9["n12"][4]["tx_per_cycle"], 100000.0 / 241122.0, rel_tol=1e-9)
    assert math.isclose(t9["rnd"][4]["tx_per_cycle"], 100000.0 / 221605.0, rel_tol=1e-9)

    base = mod.parse_fp32_baselines(mod.DEFAULT_FP32_DIR)
    assert base["mac_f"]["lut"] == 1221
    assert base["mac_f"]["ff"] == 781
    assert math.isclose(base["mac_f"]["p_dyn_mw"], 4.0, abs_tol=1e-6)
    assert base["fp32_0dsp"]["lut"] == 993
    assert base["fp32_0dsp"]["dsp"] == 0
    assert base["fp32_fma_med"]["dsp"] == 2
    assert base["fp32_fma_full"]["dsp"] == 4


def _make_mo_row(
    *,
    group: str,
    variant: str,
    period_ns: float,
    passed: bool,
    wns_r2r: float | None = None,
    idx: int = 0,
) -> dict:
    if wns_r2r is None:
        wns_r2r = 0.050 if passed else -0.050
    return {
        "group": group,
        "variant": variant,
        "period_ns": f"{period_ns:.3f}",
        "io_mode": "A",
        "place_dir": f"Dir{idx}",
        "route_dir": "Explore",
        "physopt": 0,
        "lut": 1700,
        "ff": 1648,
        "dsp": 0,
        "bram": 0,
        "wns_all": -1.5,
        "whs_all": 0.030,
        "wns_r2r": wns_r2r,
        "whs_r2r": 0.030,
        "r2r_levels": 3,
        "r2r_datapath_ns": 4.5,
        "r2r_start": "start_reg/C",
        "r2r_end": "end_reg/D",
        "unrouted_nets": 0,
        "drc_errors": 0,
        "runtime_s": 100.0,
        "pass_r2r": passed,
    }


def _make_f_group_rows(group: str, period_ns: float, pass_count: int) -> list[dict]:
    return [
        _make_mo_row(
            group=group,
            variant="mo4",
            period_ns=period_ns,
            passed=(i < pass_count),
            wns_r2r=(0.010 * (i + 1) if i < pass_count else -0.020),
            idx=i,
        )
        for i in range(8)
    ]


def test_tu3_publish_rule_cases() -> None:
    """T-U3: Plan 6 §3.4 publication rules for (a), (b), (c), (d), and undefined guarantee."""
    # (a) F1 7/8, F2 8/8 -> official 200 MHz "7/8", guaranteed 192,3 MHz
    rows_a = _make_f_group_rows("F1", 5.0, 7) + _make_f_group_rows("F2", 5.2, 8)
    res_a = mod.apply_publish_rule(rows_a)
    assert res_a["k1"] == 7 and res_a["k2"] == 8
    assert res_a["official_is_200mhz"] is True
    assert math.isclose(res_a["official_fmax_mhz"], 200.0, abs_tol=1e-6)
    assert "7/8" in res_a["statement"]
    assert math.isclose(res_a["guaranteed_fmax_mhz"], 1000.0 / 5.2, rel_tol=1e-9)
    assert "192,3 MHz" in res_a["guaranteed_label"]

    # (b) F1 6/8, F2 7/8, F3 8/8 -> official 200 MHz "6/8", guaranteed 185,2 MHz
    rows_b = _make_f_group_rows("F1", 5.0, 6) + _make_f_group_rows("F2", 5.2, 7) + _make_f_group_rows("F3", 5.4, 8)
    res_b = mod.apply_publish_rule(rows_b)
    assert res_b["k1"] == 6 and res_b["k2"] == 7 and res_b["k3"] == 8
    assert res_b["official_is_200mhz"] is True
    assert math.isclose(res_b["official_fmax_mhz"], 200.0, abs_tol=1e-6)
    assert "6/8" in res_b["statement"]
    assert math.isclose(res_b["guaranteed_fmax_mhz"], 1000.0 / 5.4, rel_tol=1e-9)
    assert "185,2 MHz" in res_b["guaranteed_label"]

    # (c) F1 5/8, F2 6/8, F3 8/8 -> official 192,3 MHz (5,2 ns), 200 MHz "đạt với một số chiến lược"
    rows_c = _make_f_group_rows("F1", 5.0, 5) + _make_f_group_rows("F2", 5.2, 6) + _make_f_group_rows("F3", 5.4, 8)
    res_c = mod.apply_publish_rule(rows_c)
    assert res_c["official_is_200mhz"] is False
    assert math.isclose(res_c["official_fmax_mhz"], 1000.0 / 5.2, rel_tol=1e-9)
    assert "192,3 MHz (5,2 ns)" in res_c["statement"]
    assert "đạt với một số chiến lược" in res_c["statement"]
    assert math.isclose(res_c["guaranteed_fmax_mhz"], 1000.0 / 5.4, rel_tol=1e-9)

    # (d) F1 8/8 -> official 200 MHz "8/8"
    rows_d = _make_f_group_rows("F1", 5.0, 8)
    res_d = mod.apply_publish_rule(rows_d)
    assert res_d["k1"] == 8
    assert res_d["official_is_200mhz"] is True
    assert math.isclose(res_d["official_fmax_mhz"], 200.0, abs_tol=1e-6)
    assert math.isclose(res_d["guaranteed_fmax_mhz"], 200.0, abs_tol=1e-6)
    assert "8/8" in res_d["statement"]
    assert res_d["undefined_guarantee"] is False

    # Undefined guarantee when F1=6/8, F2=7/8, F3=7/8
    rows_u = _make_f_group_rows("F1", 5.0, 6) + _make_f_group_rows("F2", 5.2, 7) + _make_f_group_rows("F3", 5.4, 7)
    res_u = mod.apply_publish_rule(rows_u)
    assert res_u["undefined_guarantee"] is True
    assert res_u["guaranteed_label"] == "chưa xác định"


def test_tu4_monotonic_fmax_mo1_mo2() -> None:
    """T-U4: Monotonic F4 Fmax selection requires all slower periods to also pass."""
    # Case 1: pass {5.4, 5.6, 5.8}, fail {5.0, 5.2} -> 5.4 ns (185.19 MHz), monotonic
    rows_mono = [
        _make_mo_row(group="F4", variant="mo1", period_ns=5.0, passed=False),
        _make_mo_row(group="F4", variant="mo1", period_ns=5.2, passed=False),
        _make_mo_row(group="F4", variant="mo1", period_ns=5.4, passed=True),
        _make_mo_row(group="F4", variant="mo1", period_ns=5.6, passed=True),
        _make_mo_row(group="F4", variant="mo1", period_ns=5.8, passed=True),
    ]
    res1 = mod.select_monotonic_fmax("mo1", rows_mono)
    assert math.isclose(res1["period_ns"], 5.4, rel_tol=1e-9)
    assert math.isclose(res1["fmax_mhz"], 1000.0 / 5.4, rel_tol=1e-9)
    assert res1["non_monotonic"] is False

    # Case 2: pass {5.2, 5.6, 5.8}, fail {5.0, 5.4} -> 5.6 ns (178.57 MHz), non_monotonic=True
    rows_non = [
        _make_mo_row(group="F4", variant="mo2", period_ns=5.0, passed=False),
        _make_mo_row(group="F4", variant="mo2", period_ns=5.2, passed=True),
        _make_mo_row(group="F4", variant="mo2", period_ns=5.4, passed=False),
        _make_mo_row(group="F4", variant="mo2", period_ns=5.6, passed=True),
        _make_mo_row(group="F4", variant="mo2", period_ns=5.8, passed=True),
    ]
    res2 = mod.select_monotonic_fmax("mo2", rows_non)
    assert math.isclose(res2["period_ns"], 5.6, rel_tol=1e-9)
    assert math.isclose(res2["fmax_mhz"], 1000.0 / 5.6, rel_tol=1e-9)
    assert res2["non_monotonic"] is True
    assert "không đơn điệu" in res2["note"]

