#!/usr/bin/env python3
"""Unit tests (T-U1..T-U3) for scripts/run_pnr_sweep.py."""

from __future__ import annotations

import csv
import math
from pathlib import Path
import statistics
import sys
import tempfile

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import run_fmax_sweep  # noqa: E402
import run_pnr_sweep  # noqa: E402


CSV_FIELDS = [
    "variant",
    "period_ns",
    "io_mode",
    "place_dir",
    "route_dir",
    "physopt",
    "lut",
    "ff",
    "dsp",
    "bram",
    "wns_all",
    "whs_all",
    "wns_r2r",
    "whs_r2r",
    "r2r_levels",
    "r2r_datapath_ns",
    "r2r_start",
    "r2r_end",
    "unrouted_nets",
    "drc_errors",
    "runtime_s",
    "pass_r2r",
]


def _make_metrics_text(
    *,
    wns_all: float,
    whs_all: float,
    wns_r2r: float,
    whs_r2r: float,
    period_ns: float = 6.500,
) -> str:
    return "\n".join(
        [
            (
                f"ALL_SETUP|slack={wns_all:.3f}|req={period_ns:.3f}|datapath=3.500|"
                "levels=3|group=clk|start=u_dut/p2_valid_q_reg/C|end=in_ready"
            ),
            (
                f"ALL_HOLD|slack={whs_all:.3f}|req=0.000|datapath=0.391|"
                "levels=0|group=clk|start=u_dut/s3_reg/C|end=u_dut/s4_reg/D"
            ),
            (
                f"REG2REG_CLK_SETUP|slack={wns_r2r:.3f}|req={period_ns:.3f}|datapath=5.728|"
                "levels=8|group=clk|start=u_dut/acc_q_reg[0]/C|end=u_dut/s1_reg[0]/D"
            ),
            (
                f"REG2REG_ANY_SETUP|slack={wns_r2r:.3f}|req={period_ns:.3f}|datapath=5.728|"
                "levels=8|group=clk|start=u_dut/acc_q_reg[0]/C|end=u_dut/s1_reg[0]/D"
            ),
            (
                f"REG2REG_CLK_HOLD|slack={whs_r2r:.3f}|req=0.000|datapath=0.391|"
                "levels=0|group=clk|start=u_dut/s3_reg/C|end=u_dut/s4_reg/D"
            ),
        ]
    )


def _parse_synthetic_metrics(
    *,
    wns_all: float,
    whs_all: float,
    wns_r2r: float,
    whs_r2r: float,
) -> dict[str, dict[str, str]]:
    with tempfile.TemporaryDirectory() as tmpdir:
        metrics_path = Path(tmpdir) / "route_metrics.txt"
        metrics_path.write_text(
            _make_metrics_text(
                wns_all=wns_all,
                whs_all=whs_all,
                wns_r2r=wns_r2r,
                whs_r2r=whs_r2r,
            )
            + "\n",
            encoding="utf-8",
        )
        return run_fmax_sweep.parse_metrics_file(metrics_path)


def test_tu1_pass_r2r_positive_ignores_negative_wns_all() -> None:
    """T-U1 (pass case): wns_r2r >= 0 with clean hold/route/DRC passes even when wns_all < 0."""
    assert (
        run_pnr_sweep.classify_pass_r2r(
            wns_all=-0.513,
            wns_r2r=0.001,
            whs_r2r=0.010,
            whs_all=0.010,
            unrouted_nets=0,
            drc_errors=0,
        )
        is True
    )

    metrics = _parse_synthetic_metrics(
        wns_all=-0.513,
        whs_all=0.010,
        wns_r2r=0.001,
        whs_r2r=0.010,
    )
    row = run_pnr_sweep.evaluate_metrics_row(metrics, unrouted_nets=0, drc_errors=0)
    assert row["pass_r2r"] is True
    assert math.isclose(row["wns_r2r"], 0.001, abs_tol=1e-9)
    assert math.isclose(row["wns_all"], -0.513, abs_tol=1e-9)


def test_tu1_pass_r2r_negative_fails_even_with_positive_wns_all() -> None:
    """T-U1 (fail cases): negative wns_r2r, unrouted nets, or DRC errors must fail."""
    assert (
        run_pnr_sweep.classify_pass_r2r(
            wns_all=0.200,
            wns_r2r=-0.001,
            whs_r2r=0.010,
            whs_all=0.010,
            unrouted_nets=0,
            drc_errors=0,
        )
        is False
    )

    assert (
        run_pnr_sweep.classify_pass_r2r(
            wns_all=0.200,
            wns_r2r=0.010,
            whs_r2r=0.010,
            whs_all=0.010,
            unrouted_nets=1,
            drc_errors=0,
        )
        is False
    )
    assert (
        run_pnr_sweep.classify_pass_r2r(
            wns_all=0.200,
            wns_r2r=0.010,
            whs_r2r=0.010,
            whs_all=0.010,
            unrouted_nets=0,
            drc_errors=1,
        )
        is False
    )

    metrics = _parse_synthetic_metrics(
        wns_all=0.200,
        whs_all=0.010,
        wns_r2r=-0.001,
        whs_r2r=0.010,
    )
    row = run_pnr_sweep.evaluate_metrics_row(metrics, unrouted_nets=0, drc_errors=0)
    assert row["pass_r2r"] is False


def test_tu2_negative_hold_fails() -> None:
    """T-U2: any hold violation (whs_all < 0 or whs_r2r < 0) must fail pass_r2r."""
    # Case A: whs_all < 0 with positive wns_r2r and whs_r2r
    assert (
        run_pnr_sweep.classify_pass_r2r(
            wns_r2r=0.500,
            whs_r2r=0.010,
            whs_all=-0.002,
            unrouted_nets=0,
            drc_errors=0,
        )
        is False
    )
    metrics_a = _parse_synthetic_metrics(
        wns_all=-0.200,
        whs_all=-0.002,
        wns_r2r=0.500,
        whs_r2r=0.010,
    )
    row_a = run_pnr_sweep.evaluate_metrics_row(metrics_a, unrouted_nets=0, drc_errors=0)
    assert row_a["pass_r2r"] is False

    # Case B: whs_r2r < 0 with positive wns_r2r and whs_all
    assert (
        run_pnr_sweep.classify_pass_r2r(
            wns_r2r=0.500,
            whs_r2r=-0.002,
            whs_all=0.010,
            unrouted_nets=0,
            drc_errors=0,
        )
        is False
    )
    metrics_b = _parse_synthetic_metrics(
        wns_all=0.100,
        whs_all=0.010,
        wns_r2r=0.500,
        whs_r2r=-0.002,
    )
    row_b = run_pnr_sweep.evaluate_metrics_row(metrics_b, unrouted_nets=0, drc_errors=0)
    assert row_b["pass_r2r"] is False


def test_tu3_wns_stats_and_fake_csv() -> None:
    """T-U3: min/median/max/std and pass count on direct rows and loaded summary.csv."""
    wns_values = [0.1, 0.3, 0.2, -0.1]
    rows = []
    for idx, wns in enumerate(wns_values):
        passed = run_pnr_sweep.classify_pass_r2r(
            wns_all=-0.500,
            wns_r2r=wns,
            whs_r2r=0.040,
            whs_all=0.040,
            unrouted_nets=0,
            drc_errors=0,
        )
        rows.append(
            {
                "variant": "f",
                "period_ns": "6.500",
                "io_mode": "A",
                "place_dir": f"Dir{idx}",
                "route_dir": "Explore",
                "physopt": 0,
                "lut": 1225,
                "ff": 781,
                "dsp": 0,
                "bram": 0,
                "wns_all": -0.500,
                "whs_all": 0.040,
                "wns_r2r": wns,
                "whs_r2r": 0.040,
                "r2r_levels": 8,
                "r2r_datapath_ns": 5.728,
                "r2r_start": "start_reg/C",
                "r2r_end": "end_reg/D",
                "unrouted_nets": 0,
                "drc_errors": 0,
                "runtime_s": 120.0,
                "pass_r2r": passed,
            }
        )

    assert [r["pass_r2r"] for r in rows] == [True, True, True, False]

    stats = run_pnr_sweep.compute_wns_stats(rows)
    expected_std = statistics.stdev(wns_values)
    assert stats["total"] == 4
    assert stats["passed"] == 3
    assert math.isclose(stats["pass_rate"], 0.75, abs_tol=1e-9)
    assert math.isclose(stats["min"], -0.1, abs_tol=1e-9)
    assert math.isclose(stats["median"], 0.15, abs_tol=1e-9)
    assert math.isclose(stats["max"], 0.3, abs_tol=1e-9)
    assert math.isclose(stats["std"], expected_std, abs_tol=1e-9)

    with tempfile.TemporaryDirectory() as tmpdir:
        csv_path = Path(tmpdir) / "summary.csv"
        with csv_path.open("w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=CSV_FIELDS)
            writer.writeheader()
            for r in rows:
                writer.writerow(
                    {
                        **r,
                        "wns_all": f"{r['wns_all']:.3f}",
                        "whs_all": f"{r['whs_all']:.3f}",
                        "wns_r2r": f"{r['wns_r2r']:.3f}",
                        "whs_r2r": f"{r['whs_r2r']:.3f}",
                        "r2r_datapath_ns": f"{r['r2r_datapath_ns']:.3f}",
                        "runtime_s": f"{r['runtime_s']:.2f}",
                        "pass_r2r": "true" if r["pass_r2r"] else "false",
                    }
                )

        loaded_rows = run_pnr_sweep.load_summary_csv(csv_path)
        loaded_stats = run_pnr_sweep.compute_wns_stats(loaded_rows)
        assert loaded_stats["total"] == 4
        assert loaded_stats["passed"] == 3
        assert math.isclose(loaded_stats["pass_rate"], 0.75, abs_tol=1e-9)
        assert math.isclose(loaded_stats["min"], -0.1, abs_tol=1e-9)
        assert math.isclose(loaded_stats["median"], 0.15, abs_tol=1e-9)
        assert math.isclose(loaded_stats["max"], 0.3, abs_tol=1e-9)
        assert math.isclose(loaded_stats["std"], expected_std, abs_tol=1e-9)
