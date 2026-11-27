#!/usr/bin/env python3
"""Run and summarize multi-strategy PnR + phys_opt_design sweeps on Artix-7."""

from __future__ import annotations

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
import csv
from dataclasses import dataclass
from datetime import datetime
import json
import os
from pathlib import Path
import re
import statistics
import subprocess
import sys
import tempfile
import time

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from run_fmax_sweep import (  # noqa: E402
    DEFAULT_VIVADO,
    PUBLISH_ROOT,
    REPO_ROOT,
    build_manifest,
    parse_drc_errors,
    parse_metrics_file,
    parse_r2r_detail,
    parse_route_status,
    parse_utilization,
    sha256_file,
    verify_manifest,
    write_json,
)

FILELIST = "rtl/mac_active.f"
MO_FILELIST = "rtl/mac_f_mo_active.f"
MO_TOP_FILE = "tb/mac_f_mo_ppa_top.sv"
MO_VARIANTS: tuple[str, ...] = ("mo1", "mo2", "mo4")
TCL_SCRIPT = "syn/route_mac_pnr_sweep.tcl"
GUARDED_FORBIDDEN = (
    "syn/route_mac_fmax.tcl",
    "syn/route_mac_100mhz.tcl",
    "scripts/run_fmax_sweep.py",
    "syn/constraints/a35t_clock.xdc",
    "syn/constraints/a35t_benchmark_100mhz.xdc",
)

M2_SLOW_PERIODS: tuple[float, ...] = (6.800, 7.000, 7.400)
M2_MID_PERIODS: tuple[float, ...] = (6.200, 6.000)
M2_FAST_PERIODS: tuple[float, ...] = (5.400, 5.000)
F4_PERIODS: tuple[float, ...] = (5.000, 5.200, 5.400, 5.600, 5.800)
F4_VARIANTS: tuple[str, ...] = ("mo1", "mo2")
G0_REF = {
    "variant": "mo4",
    "period_ns": "5.000",
    "place_dir": "Default",
    "route_dir": "Explore",
    "lut": 1695,
    "ff": 1648,
    "wns_r2r": 0.070,
    "tol": 0.005,
}
G1_PERIODS: tuple[float, ...] = (6.000, 6.200, 6.400, 6.600, 6.800, 7.000, 7.200, 7.400, 7.600)
G1_EXT_PERIODS: tuple[float, ...] = (7.800, 8.000, 8.500, 9.000, 10.000)
G3_PERIODS: tuple[float, ...] = (6.000, 6.200, 6.400, 6.600, 6.800, 7.000, 7.200, 7.400, 7.600)
G3_VARIANTS: tuple[str, ...] = ("mo1", "mo2")
M3_TOP4_COMBOS: tuple[tuple[str, str], ...] = (
    ("Explore", "Explore"),
    ("ExtraNetDelay_high", "Explore"),
    ("ExtraPostPlacementOpt", "Explore"),
    ("AltSpreadLogic_medium", "Explore"),
)

# Validated against Vivado 2026.1 for xc7a35tcpg236-1 (tool_help.txt):
# SpreadLogic_high does not exist for 7-series (only SSI_SpreadLogic_high); replaced by AltSpreadLogic_medium.
PLACE_SET: tuple[str, ...] = (
    "Default",
    "Explore",
    "ExtraNetDelay_high",
    "ExtraNetDelay_low",
    "ExtraPostPlacementOpt",
    "ExtraTimingOpt",
    "AltSpreadLogic_high",
    "AltSpreadLogic_medium",
)

S2_PERIODS: tuple[float, ...] = (6.200, 6.000, 5.800)
S4B_PERIODS: tuple[float, ...] = (5.600, 5.400)
S3_REF_CSV = REPO_ROOT / "results" / "pnr_sweep_20261120" / "summary.csv"
S4_REPRO_COMBOS: tuple[tuple[str, str], ...] = (
    ("Explore", "Explore"),
    ("ExtraNetDelay_high", "Explore"),
    ("ExtraPostPlacementOpt", "Explore"),
)

S0_REFS = {
    "f": {"period_ns": "6.500", "lut": 1225, "ff": 781, "wns_r2r": 0.632, "tol": 0.005},
    "nf": {"period_ns": "7.400", "lut": 1599, "ff": 916, "wns_r2r": 0.209, "tol": 0.005},
}

SUMMARY_FIELDS = [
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


@dataclass(frozen=True)
class SweepPoint:
    group: str
    variant: str
    period_ns: float
    io_mode: str
    place_dir: str
    route_dir: str
    physopt: int

    @property
    def period_str(self) -> str:
        return f"{self.period_ns:.3f}"

    @property
    def run_id(self) -> str:
        return (
            f"{self.variant}_{self.period_str.replace('.', 'p')}_{self.io_mode}_"
            f"{self.place_dir}_{self.route_dir}_po{self.physopt}"
        )


def route_for_place(place_dir: str) -> str:
    return "NoTimingRelaxation" if place_dir == "ExtraTimingOpt" else "Explore"


def classify_pass_r2r(
    *,
    wns_r2r: float,
    whs_r2r: float,
    whs_all: float,
    unrouted_nets: int,
    drc_errors: int,
    wns_all: float | None = None,
) -> bool:
    """Classify R2R timing closure strictly on R2R setup, global/R2R hold, routing, and DRC."""
    _ = wns_all  # Excluded intentionally for io_mode A due to in_ready output path.
    return (
        (wns_r2r >= 0.0)
        and (whs_r2r >= 0.0)
        and (whs_all >= 0.0)
        and (unrouted_nets == 0)
        and (drc_errors == 0)
    )


def evaluate_metrics_row(
    metrics: dict[str, dict[str, str]],
    unrouted_nets: int,
    drc_errors: int,
) -> dict:
    """Parse metric dictionary from run_fmax_sweep.parse_metrics_file into typed metrics + pass_r2r."""
    required = ("ALL_SETUP", "ALL_HOLD", "REG2REG_CLK_SETUP", "REG2REG_ANY_SETUP", "REG2REG_CLK_HOLD")
    has_empty = any(k not in metrics or "EMPTY" in metrics[k] for k in required)
    if has_empty:
        raise ValueError(f"Missing or EMPTY metrics sections: {metrics}")

    wns_all = float(metrics["ALL_SETUP"]["slack"])
    whs_all = float(metrics["ALL_HOLD"]["slack"])
    wns_r2r = float(metrics["REG2REG_CLK_SETUP"]["slack"])
    whs_r2r = float(metrics["REG2REG_CLK_HOLD"]["slack"])
    pass_r2r = classify_pass_r2r(
        wns_all=wns_all,
        wns_r2r=wns_r2r,
        whs_r2r=whs_r2r,
        whs_all=whs_all,
        unrouted_nets=unrouted_nets,
        drc_errors=drc_errors,
    )
    return {
        "wns_all": wns_all,
        "whs_all": whs_all,
        "wns_r2r": wns_r2r,
        "whs_r2r": whs_r2r,
        "r2r_levels": int(metrics["REG2REG_CLK_SETUP"]["levels"]),
        "r2r_datapath_ns": float(metrics["REG2REG_CLK_SETUP"]["datapath"]),
        "r2r_start": metrics["REG2REG_CLK_SETUP"]["start"],
        "r2r_end": metrics["REG2REG_CLK_SETUP"]["end"],
        "unrouted_nets": unrouted_nets,
        "drc_errors": drc_errors,
        "has_empty": has_empty,
        "pass_r2r": pass_r2r,
    }


def compute_wns_stats(rows: list[dict]) -> dict:
    """Compute pass counts and sample WNS R2R statistics (min, median, max, sample stdev)."""
    if not rows:
        return {
            "total": 0,
            "passed": 0,
            "pass_rate": 0.0,
            "min": None,
            "median": None,
            "max": None,
            "std": None,
        }
    vals = [float(r["wns_r2r"]) for r in rows]
    total = len(rows)
    passed = sum(1 for r in rows if bool(r["pass_r2r"]))
    return {
        "total": total,
        "passed": passed,
        "pass_rate": passed / total,
        "min": min(vals),
        "median": statistics.median(vals),
        "max": max(vals),
        "std": statistics.stdev(vals) if total >= 2 else 0.0,
    }


def load_summary_csv(path: Path) -> list[dict]:
    """Load summary.csv with proper numeric and boolean field types."""
    rows: list[dict] = []
    with path.open("r", newline="", encoding="utf-8") as fh:
        for raw in csv.DictReader(fh):
            rows.append(
                {
                    "variant": raw["variant"],
                    "period_ns": raw["period_ns"],
                    "io_mode": raw["io_mode"],
                    "place_dir": raw["place_dir"],
                    "route_dir": raw["route_dir"],
                    "physopt": int(raw["physopt"]),
                    "lut": int(raw["lut"]),
                    "ff": int(raw["ff"]),
                    "dsp": int(raw["dsp"]),
                    "bram": int(raw["bram"]),
                    "wns_all": float(raw["wns_all"]),
                    "whs_all": float(raw["whs_all"]),
                    "wns_r2r": float(raw["wns_r2r"]),
                    "whs_r2r": float(raw["whs_r2r"]),
                    "r2r_levels": int(raw["r2r_levels"]),
                    "r2r_datapath_ns": float(raw["r2r_datapath_ns"]),
                    "r2r_start": raw["r2r_start"],
                    "r2r_end": raw["r2r_end"],
                    "unrouted_nets": int(raw["unrouted_nets"]),
                    "drc_errors": int(raw["drc_errors"]),
                    "runtime_s": float(raw["runtime_s"]) if raw.get("runtime_s") not in (None, "", "NA") else 0.0,
                    "pass_r2r": str(raw["pass_r2r"]).strip().lower() in ("true", "1", "yes"),
                }
            )
    return rows


def _read_filelist(filelist_rel: str) -> list[str]:
    return [
        ln.strip()
        for ln in (REPO_ROOT / filelist_rel).read_text(encoding="ascii").splitlines()
        if ln.strip() and not ln.strip().startswith("#")
    ]


def collect_source_files(include_mo: bool = False) -> tuple[list[str], list[str]]:
    rtl_files = _read_filelist(FILELIST)
    rtl_and_tb = [
        *rtl_files,
        FILELIST,
        "rtl/posit_mac.vh",
        "tb/week13_fused_ppa_top.sv",
        "tb/prepack_nf_ppa_top.sv",
    ]
    extra_mo: list[str] = []
    if include_mo:
        extra_mo = [*_read_filelist(MO_FILELIST), MO_FILELIST, MO_TOP_FILE]
    all_tracked = list(dict.fromkeys([*rtl_and_tb, *extra_mo, TCL_SCRIPT, *GUARDED_FORBIDDEN]))
    return rtl_and_tb, all_tracked


def compute_source_hashes(include_mo: bool = False) -> dict:
    rtl_and_tb, all_tracked = collect_source_files(include_mo=include_mo)
    live_hashes = {rel: sha256_file(REPO_ROOT / rel) for rel in all_tracked}
    publish_mismatches: list[str] = []
    if PUBLISH_ROOT.is_dir():
        for rel in rtl_and_tb:
            pub_file = PUBLISH_ROOT / rel
            pub_hash = sha256_file(pub_file) if pub_file.is_file() else None
            if pub_hash != live_hashes[rel]:
                publish_mismatches.append(rel)
    return {
        "repo_root": str(REPO_ROOT),
        "publish_root": str(PUBLISH_ROOT) if PUBLISH_ROOT.is_dir() else None,
        "rtl_and_tb_count": len(rtl_and_tb),
        "include_mo": include_mo,
        "publish_mismatches": publish_mismatches,
        "sha256": live_hashes,
    }


def verify_source_freeze(expected_record: dict) -> tuple[bool, list[str]]:
    errors: list[str] = []
    for rel, expected in expected_record["sha256"].items():
        target = REPO_ROOT / rel
        if not target.is_file():
            errors.append(f"Missing tracked file: {rel}")
            continue
        actual = sha256_file(target)
        if actual != expected:
            errors.append(f"SHA-256 changed for {rel}: expected {expected}, got {actual}")
    if expected_record.get("publish_mismatches"):
        errors.append(f"Publish mismatch: {expected_record['publish_mismatches']}")
    return len(errors) == 0, errors


def build_s0_points() -> list[SweepPoint]:
    return [
        SweepPoint("S0", "f", 6.500, "A", "Default", "Default", 0),
        SweepPoint("S0", "nf", 7.400, "A", "Default", "Default", 0),
    ]


def build_s1_points() -> list[SweepPoint]:
    pts: list[SweepPoint] = []
    for variant, period in (("f", 6.500), ("nf", 7.400)):
        for physopt in (0, 1):
            for place_dir in PLACE_SET:
                pts.append(
                    SweepPoint(
                        "S1",
                        variant,
                        period,
                        "A",
                        place_dir,
                        route_for_place(place_dir),
                        physopt,
                    )
                )
    return pts


def select_s2_top3(rows: list[dict]) -> list[tuple[str, str]]:
    """Select top 3 (place_dir, route_dir) from S1 f 6.500 po1."""
    cands = [
        r
        for r in rows
        if r["group"] == "S1"
        and r["variant"] == "f"
        and r["period_ns"] == "6.500"
        and r["io_mode"] == "A"
        and r["physopt"] == 1
    ]
    if len(cands) < 3:
        raise RuntimeError(f"Need >= 3 S1 f 6.500 po1 runs to select S2 top 3, found {len(cands)}")
    place_order = {name: i for i, name in enumerate(PLACE_SET)}
    cands.sort(
        key=lambda r: (
            -int(bool(r["pass_r2r"])),
            -float(r["wns_r2r"]),
            int(r["lut"]),
            int(r["ff"]),
            place_order.get(r["place_dir"], 999),
        )
    )
    return [(r["place_dir"], r["route_dir"]) for r in cands[:3]]


def build_s2_points(top3: list[tuple[str, str]]) -> list[SweepPoint]:
    pts: list[SweepPoint] = []
    for period in S2_PERIODS:
        for place_dir, route_dir in top3:
            pts.append(SweepPoint("S2", "f", period, "A", place_dir, route_dir, 1))
    return pts


def select_s3_period(rows: list[dict], top3: list[tuple[str, str]]) -> float | None:
    """Smallest period in S2 where at least 1 of the top3 combos passed R2R."""
    top3_set = set(top3)
    for period in sorted(S2_PERIODS):
        p_str = f"{period:.3f}"
        hits = [
            r
            for r in rows
            if r["variant"] == "f"
            and r["period_ns"] == p_str
            and r["io_mode"] == "A"
            and r["physopt"] == 1
            and (r["place_dir"], r["route_dir"]) in top3_set
            and bool(r["pass_r2r"])
        ]
        if hits:
            return period
    return None


def build_s3_points(top3: list[tuple[str, str]], period: float) -> list[SweepPoint]:
    return [
        SweepPoint("S3", "f", period, "A", place_dir, route_dir, 0)
        for place_dir, route_dir in top3
    ]


def build_s4a_points() -> list[SweepPoint]:
    return [
        SweepPoint("S4a", "f", 5.800, "A", place_dir, route_for_place(place_dir), 0)
        for place_dir in PLACE_SET
    ]


def select_s4b_top3(rows: list[dict]) -> list[tuple[str, str]]:
    """Select top 3 (place_dir, route_dir) from S4a (f, 5.800 ns, po0) by WNS R2R."""
    cands = [
        r
        for r in rows
        if r["group"] == "S4a"
        and r["variant"] == "f"
        and r["period_ns"] == "5.800"
        and r["io_mode"] == "A"
        and r["physopt"] == 0
    ]
    if len(cands) < 3:
        raise RuntimeError(f"Need >= 3 S4a runs to select S4b top 3, found {len(cands)}")
    place_order = {name: i for i, name in enumerate(PLACE_SET)}
    cands.sort(
        key=lambda r: (
            -int(bool(r["pass_r2r"])),
            -float(r["wns_r2r"]),
            int(r["lut"]),
            int(r["ff"]),
            place_order.get(r["place_dir"], 999),
        )
    )
    return [(r["place_dir"], r["route_dir"]) for r in cands[:3]]


def build_s4b_points(top3: list[tuple[str, str]]) -> list[SweepPoint]:
    return [
        SweepPoint("S4b", "f", period, "A", place_dir, route_dir, 0)
        for period in S4B_PERIODS
        for place_dir, route_dir in top3
    ]


def build_s4c_points() -> list[SweepPoint]:
    return [
        SweepPoint("S4c", "f", 6.000, "A", place_dir, route_for_place(place_dir), 0)
        for place_dir in PLACE_SET
    ]


def build_tc01_points() -> list[SweepPoint]:
    return [SweepPoint("TC01", "f", 6.500, "A", "Default", "Default", 0)]


def build_m0_points() -> list[SweepPoint]:
    return [SweepPoint("M0", variant, 10.000, "A", "Default", "Default", 0) for variant in MO_VARIANTS]


def build_m1_points() -> list[SweepPoint]:
    return [SweepPoint("M1", variant, 6.500, "A", "Default", "Default", 0) for variant in MO_VARIANTS]


def build_c1_points() -> list[SweepPoint]:
    return [SweepPoint("C1", variant, 5.000, "A", "Default", "Default", 0) for variant in MO_VARIANTS]


def build_p0_points() -> list[SweepPoint]:
    return [SweepPoint("P0", "f", 10.000, "A", "Default", "Default", 0)]


def verify_plan7_p0_row(row: dict | None) -> tuple[bool, str]:
    if row is None:
        return False, "Missing P0 run f_10p000_A_Default_Default_po0"
    ok = (
        row["dsp"] == 0
        and row["bram"] == 0
        and row["unrouted_nets"] == 0
        and row["drc_errors"] == 0
        and abs(row["lut"] - 1221) <= 10
        and row["ff"] == 781
        and row["wns_r2r"] > 0.0
        and bool(row["pass_r2r"])
    )
    msg = (
        f"LUT={row['lut']}/1221(±10), FF={row['ff']}/781, DSP={row['dsp']}, "
        f"BRAM={row['bram']}, WNS_R2R={row['wns_r2r']:+.3f} ns, "
        f"unrouted={row['unrouted_nets']}, DRC={row['drc_errors']}"
    )
    return ok, msg


def build_f0_points() -> list[SweepPoint]:
    return [SweepPoint("F0", "f", 6.500, "A", "Default", "Default", 0)]


def build_f1_points() -> list[SweepPoint]:
    return [
        SweepPoint("F1", "mo4", 5.000, "A", place_dir, route_for_place(place_dir), 0)
        for place_dir in PLACE_SET
    ]


def build_f2_points() -> list[SweepPoint]:
    return [
        SweepPoint("F2", "mo4", 5.200, "A", place_dir, route_for_place(place_dir), 0)
        for place_dir in PLACE_SET
    ]


def build_f3_points() -> list[SweepPoint]:
    return [
        SweepPoint("F3", "mo4", 5.400, "A", place_dir, route_for_place(place_dir), 0)
        for place_dir in PLACE_SET
    ]


def build_f4_points() -> list[SweepPoint]:
    return [
        SweepPoint("F4", variant, period, "A", "Default", "Default", 0)
        for variant in F4_VARIANTS
        for period in F4_PERIODS
    ]


def build_f5_points() -> list[SweepPoint]:
    return [SweepPoint("F5", variant, 10.000, "A", "Default", "Default", 0) for variant in MO_VARIANTS]


def build_g0_points() -> list[SweepPoint]:
    return [SweepPoint("G0", "mo4", 5.000, "A", "Default", "Explore", 0)]


def verify_plan10_g0_row(row: dict | None) -> tuple[bool, str]:
    if row is None:
        return False, "Missing G0 signoff check run mo4_5p000_A_Default_Explore_po0"
    ok = (
        row["dsp"] == 0
        and row["bram"] == 0
        and row["unrouted_nets"] == 0
        and row["drc_errors"] == 0
        and row["lut"] == G0_REF["lut"]
        and row["ff"] == G0_REF["ff"]
        and abs(row["wns_r2r"] - G0_REF["wns_r2r"]) <= G0_REF["tol"]
        and bool(row["pass_r2r"])
    )
    msg = (
        f"LUT={row['lut']}/{G0_REF['lut']}, FF={row['ff']}/{G0_REF['ff']}, "
        f"DSP={row['dsp']}, BRAM={row['bram']}, "
        f"WNS_R2R={row['wns_r2r']:+.3f} (ref +{G0_REF['wns_r2r']:.3f})"
    )
    return ok, msg


def is_pass_whole_design_row(row: dict) -> bool:
    """Whole-design closure requires WNS_all >= 0, WNS_R2R >= 0, WHS >= 0, and clean route/DRC/resources."""
    return (
        (float(row["wns_all"]) >= 0.0)
        and (float(row["wns_r2r"]) >= 0.0)
        and (float(row["whs_all"]) >= 0.0)
        and (float(row["whs_r2r"]) >= 0.0)
        and (int(row.get("unrouted_nets", 0)) == 0)
        and (int(row.get("drc_errors", 0)) == 0)
        and (int(row.get("dsp", 0)) == 0)
        and (int(row.get("bram", 0)) == 0)
    )


def select_g1_p_star(rows: list[dict]) -> tuple[float | None, bool, str]:
    """Select smallest monotonic G1 period where it and all slower G1 periods close whole-design timing."""
    cands = [
        r
        for r in rows
        if r["variant"] == "mo4"
        and r["io_mode"] == "A"
        and r["place_dir"] == "Default"
        and r["route_dir"] == "Default"
        and int(r["physopt"]) == 0
        and float(r["period_ns"]) >= 6.0
    ]
    cands.sort(key=lambda r: float(r["period_ns"]))
    if not cands:
        return None, False, "No G1 rows available"

    passes = [is_pass_whole_design_row(r) for r in cands]
    non_monotonic = any(
        passes[j] and not passes[k]
        for j in range(len(cands))
        for k in range(j + 1, len(cands))
    )

    p_star: float | None = None
    for i in range(len(cands)):
        if all(passes[i:]):
            p_star = round(float(cands[i]["period_ns"]), 3)
            break

    status_str = ", ".join(
        f"{float(r['period_ns']):.3f}:{'PASS' if ok else 'FAIL'}(wns_all={float(r['wns_all']):+.3f})"
        for r, ok in zip(cands, passes)
    )
    if p_star is None:
        return None, non_monotonic, f"No monotonic G1 P* found [{status_str}]"
    return p_star, non_monotonic, f"P*={p_star:.3f} ns (non_monotonic={non_monotonic}) [{status_str}]"


def build_g1_points() -> list[SweepPoint]:
    return [SweepPoint("G1", "mo4", period, "A", "Default", "Default", 0) for period in G1_PERIODS]


def build_g1_ext_points() -> list[SweepPoint]:
    return [SweepPoint("G1", "mo4", period, "A", "Default", "Default", 0) for period in G1_EXT_PERIODS]


def build_g2_points(p_star: float) -> list[SweepPoint]:
    periods = (round(p_star, 3), round(p_star + 0.2, 3))
    return [
        SweepPoint("G2", "mo4", period, "A", place_dir, route_for_place(place_dir), 0)
        for period in periods
        for place_dir in PLACE_SET
    ]


def build_g3_points() -> list[SweepPoint]:
    return [
        SweepPoint("G3", variant, period, "A", "Default", "Default", 0)
        for variant in G3_VARIANTS
        for period in G3_PERIODS
    ]


def select_m3_period(rows: list[dict], override: float | None = None) -> float | None:
    """Select smallest passing Fmax period (< 10 ns) for mo4 across M1/M2."""
    if override is not None:
        return override
    passed = [
        float(r["period_ns"])
        for r in rows
        if r["variant"] == "mo4"
        and r["io_mode"] == "A"
        and int(r["physopt"]) == 0
        and float(r["period_ns"]) < 10.0
        and bool(r["pass_r2r"])
    ]
    return min(passed) if passed else None


def build_m3_points(period_ns: float) -> list[SweepPoint]:
    return [
        SweepPoint("M3", "mo4", period_ns, "A", place_dir, route_dir, physopt)
        for physopt in (0, 1)
        for place_dir, route_dir in M3_TOP4_COMBOS
    ]


def verify_mo_tc01_row(row: dict | None) -> tuple[bool, str]:
    f_ref = S0_REFS["f"]
    if row is None:
        return False, "Missing TC01 run f_6p500_A_Default_Default_po0"
    ok = (
        row["lut"] == f_ref["lut"]
        and row["ff"] == f_ref["ff"]
        and abs(row["wns_r2r"] - f_ref["wns_r2r"]) <= f_ref["tol"]
        and bool(row["pass_r2r"])
    )
    msg = (
        f"LUT={row['lut']}/{f_ref['lut']}, FF={row['ff']}/{f_ref['ff']}, "
        f"WNS_R2R={row['wns_r2r']:+.3f} (ref +{f_ref['wns_r2r']:.3f})"
    )
    return ok, msg


def load_s3_references(ref_csv: Path = S3_REF_CSV) -> dict[tuple[str, str], dict]:
    """Load the 3 S3 reference rows (f, 5.800 ns, po0) from results/pnr_sweep_20261120/summary.csv."""
    if not ref_csv.is_file():
        raise RuntimeError(f"Missing S3 reference CSV for TC-09: {ref_csv}")
    refs: dict[tuple[str, str], dict] = {}
    for r in load_summary_csv(ref_csv):
        key = (r["place_dir"], r["route_dir"])
        if (
            r["variant"] == "f"
            and r["period_ns"] == "5.800"
            and r["io_mode"] == "A"
            and r["physopt"] == 0
            and key in S4_REPRO_COMBOS
        ):
            refs[key] = r
    return refs


def check_tc09_repro(rows: list[dict], ref_csv: Path = S3_REF_CSV, tol: float = 0.005) -> tuple[bool, str]:
    """Verify 3 S4a runs reproduce S3 reference LUT, FF, and WNS R2R within tolerance."""
    refs = load_s3_references(ref_csv)
    by_combo = {
        (r["place_dir"], r["route_dir"]): r
        for r in rows
        if r["variant"] == "f" and r["period_ns"] == "5.800" and r["io_mode"] == "A" and r["physopt"] == 0
    }
    ok_all = True
    parts: list[str] = []
    for combo in S4_REPRO_COMBOS:
        ref = refs.get(combo)
        cur = by_combo.get(combo)
        if ref is None or cur is None:
            ok_all = False
            parts.append(f"{combo[0]}: missing(cur={cur is not None}, ref={ref is not None})")
            continue
        match = (
            cur["lut"] == ref["lut"]
            and cur["ff"] == ref["ff"]
            and abs(cur["wns_r2r"] - ref["wns_r2r"]) <= tol
        )
        ok_all &= match
        parts.append(
            f"{combo[0]}: LUT={cur['lut']}/{ref['lut']}, FF={cur['ff']}/{ref['ff']}, "
            f"WNS={cur['wns_r2r']:+.3f} (ref {ref['wns_r2r']:+.3f})"
        )
    return ok_all, "; ".join(parts)


def run_vivado_point(
    point: SweepPoint,
    out_root: Path,
    vivado_bin: Path,
    src_idx_sha: str,
    jobs: int,
    force: bool = False,
) -> dict:
    run_dir = out_root / point.run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    exec_json = run_dir / "execution.json"
    metrics_txt = run_dir / "route_metrics.txt"
    physopt_txt = run_dir / "physopt_log.txt"
    console_log = run_dir / "console.log"

    if not force and exec_json.is_file() and metrics_txt.is_file():
        if point.physopt == 0 or physopt_txt.is_file():
            prev = json.loads(exec_json.read_text(encoding="utf-8"))
            if prev.get("exit_code") == 0 and prev.get("completion_marker_found"):
                print(f"[SKIP EXISTING] {point.run_id}", flush=True)
                return prev

    cmd = [
        str(vivado_bin),
        "-mode",
        "batch",
        "-notrace",
        "-nojournal",
        "-log",
        "vivado.log",
        "-source",
        str(REPO_ROOT / TCL_SCRIPT),
        "-tclargs",
        point.variant,
        point.period_str,
        point.io_mode,
        point.place_dir,
        point.route_dir,
        str(point.physopt),
    ]

    print(f"[RUN START] {point.group} | {point.run_id}", flush=True)
    t0 = time.perf_counter()
    # Keep TEMP/APPDATA/LOCALAPPDATA out of run_dir and pre-create Xilinx dirs so
    # Vivado's setupEnv.bat (`mkdir -p "%APPDATA%/Xilinx/Vivado"`) never leaves `-p/`.
    with tempfile.TemporaryDirectory(prefix=f"vivado_{point.run_id}_") as tmp_root_str:
        tmp_root = Path(tmp_root_str)
        tmp_dir = tmp_root / "tmp"
        appdata_dir = tmp_root / "appdata"
        localappdata_dir = tmp_root / "localappdata"
        for d in (
            tmp_dir,
            appdata_dir / "Xilinx" / "Vivado",
            appdata_dir / "Xilinx" / "PlanAhead",
            localappdata_dir,
        ):
            d.mkdir(parents=True, exist_ok=True)

        env = dict(
            os.environ,
            TEMP=str(tmp_dir),
            TMP=str(tmp_dir),
            APPDATA=str(appdata_dir),
            LOCALAPPDATA=str(localappdata_dir),
            XILINX_LOCAL_USER_DATA="no",
        )
        proc = subprocess.run(
            cmd,
            cwd=str(run_dir),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
    elapsed = round(time.perf_counter() - t0, 2)
    console_log.write_text(proc.stdout, encoding="utf-8", errors="replace")

    ver_match = re.search(r"Vivado\s+v[0-9.]+[^\r\n]*", proc.stdout)
    vivado_version = ver_match.group(0).strip() if ver_match else "unknown"
    marker = (
        f"MAC_PNR_SWEEP_COMPLETE variant={point.variant} period_ns={point.period_str} "
        f"io={point.io_mode} place={point.place_dir} route={point.route_dir} physopt={point.physopt}"
    )
    marker_found = marker in proc.stdout

    record = {
        "group": point.group,
        "run_id": point.run_id,
        "variant": point.variant,
        "period_ns": point.period_str,
        "io_mode": point.io_mode,
        "place_dir": point.place_dir,
        "route_dir": point.route_dir,
        "physopt": point.physopt,
        "jobs": jobs,
        "command": cmd,
        "cwd": str(run_dir),
        "exit_code": proc.returncode,
        "elapsed_seconds": elapsed,
        "vivado_version": vivado_version,
        "source_index_sha256": src_idx_sha,
        "completion_marker_found": marker_found,
    }
    write_json(exec_json, record)
    status = "OK" if (proc.returncode == 0 and marker_found) else f"FAIL(rc={proc.returncode})"
    print(f"[RUN DONE]  {point.run_id} -> {status} in {elapsed:.1f}s", flush=True)

    if proc.returncode != 0 or not marker_found:
        raise RuntimeError(f"Vivado run failed for {point.run_id}; check {console_log}")
    return record


def parse_clock_and_io_contract(run_dir: Path, expected_period: str, io_mode: str) -> tuple[bool, str]:
    xdc_path = run_dir / "constraints_used.xdc"
    eff_path = run_dir / "effective_constraints_routed.xdc"
    if not xdc_path.is_file() or not eff_path.is_file():
        return False, "Missing constraints_used.xdc or effective_constraints_routed.xdc"
    xdc_txt = xdc_path.read_text(encoding="utf-8", errors="replace")
    eff_txt = eff_path.read_text(encoding="utf-8", errors="replace")
    ok_period = f"-period {expected_period}" in xdc_txt and f"-period {expected_period}" in eff_txt
    ok_uncert = (
        "set_clock_uncertainty -setup 0.100" in xdc_txt
        and "set_clock_uncertainty -hold 0.100" in xdc_txt
    )
    ok_io = True
    if io_mode == "A":
        ok_io = (
            "set_input_delay -clock clk -max 2.500" in xdc_txt
            and "set_input_delay -clock clk -min 2.500" in xdc_txt
            and "set_output_delay -clock clk -max 0.500" in xdc_txt
            and "set_output_delay -clock clk -min 0.000" in xdc_txt
        )
    clks = re.findall(r"create_clock\b[^\r\n]*", eff_txt)
    ok_single = len(clks) == 1 and "-name clk" in clks[0]
    if not (ok_period and ok_uncert and ok_io and ok_single):
        return False, (
            f"Clock/IO contract failed (period={ok_period}, uncert={ok_uncert}, "
            f"io={ok_io}, single_clk={ok_single})"
        )
    return True, "OK"


def parse_physopt_console_cells(console_log: Path) -> tuple[int, int]:
    """Count added/removed cells strictly from standalone phys_opt_design command blocks."""
    if not console_log.is_file():
        return 0, 0
    lines = console_log.read_text(encoding="utf-8", errors="replace").splitlines()
    in_physopt = False
    block_lines: list[str] = []
    blocks: list[list[str]] = []

    for ln in lines:
        if ln.startswith("Command: phys_opt_design"):
            in_physopt = True
            block_lines = [ln]
            continue
        if in_physopt:
            block_lines.append(ln)
            if ln.startswith("phys_opt_design: Time") or ln.startswith("Command: "):
                blocks.append(block_lines)
                in_physopt = False
                block_lines = []
    if in_physopt and block_lines:
        blocks.append(block_lines)

    added_total = 0
    removed_total = 0
    for blk in blocks:
        blk_txt = "\n".join(blk)
        # Prefer Vivado summary table Total row if present
        m_total = re.search(r"^\|\s*Total\s*\|\s*(\d+)\s*\|\s*(\d+)\s*\|", blk_txt, re.MULTILINE)
        if m_total:
            added_total += int(m_total.group(1))
            removed_total += int(m_total.group(2))
            continue
        for m_c in re.finditer(r"Created\s+(\d+)\s+new\s+(?:cell|instance)", blk_txt):
            added_total += int(m_c.group(1))
        for m_d in re.finditer(r"deleted\s+(\d+)\s+existing\s+(?:cell|instance)", blk_txt):
            removed_total += int(m_d.group(1))
    return added_total, removed_total


def parse_kv_file(path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    if not path.is_file():
        return out
    for ln in path.read_text(encoding="utf-8", errors="replace").splitlines():
        ln = ln.strip()
        if not ln or ln.startswith("#") or "=" not in ln:
            continue
        k, v = ln.split("=", 1)
        out[k.strip()] = v.strip()
    return out


def collect_run_row(point: SweepPoint, out_root: Path) -> dict | None:
    run_dir = out_root / point.run_id
    metrics_path = run_dir / "route_metrics.txt"
    if not metrics_path.is_file():
        return None

    metrics = parse_metrics_file(metrics_path)
    util = parse_utilization(run_dir / "route_utilization.rpt")
    rstatus = parse_route_status(run_dir / "route_status.rpt")
    drc_errs = parse_drc_errors(run_dir / "route_drc.rpt")
    eval_row = evaluate_metrics_row(metrics, rstatus["unrouted_nets"], len(drc_errs))
    clk_ok, clk_msg = parse_clock_and_io_contract(run_dir, point.period_str, point.io_mode)
    r2r_detail = parse_r2r_detail(run_dir / "route_reg2reg_setup_clk.rpt")

    exec_info = {}
    exec_file = run_dir / "execution.json"
    if exec_file.is_file():
        exec_info = json.loads(exec_file.read_text(encoding="utf-8"))

    physopt_info = parse_kv_file(run_dir / "physopt_log.txt")

    return {
        "group": exec_info.get("group", point.group),
        "run_id": point.run_id,
        "variant": point.variant,
        "period_ns": point.period_str,
        "io_mode": point.io_mode,
        "place_dir": point.place_dir,
        "route_dir": point.route_dir,
        "physopt": point.physopt,
        "lut": util["lut"],
        "ff": util["ff"],
        "dsp": util["dsp"],
        "bram": util["bram"],
        **eval_row,
        "routing_errors": rstatus["routing_errors"],
        "drc_error_msgs": drc_errs,
        "clk_ok": clk_ok,
        "clk_msg": clk_msg,
        "runtime_s": float(exec_info.get("elapsed_seconds", 0.0)),
        "jobs": exec_info.get("jobs", 1),
        "vivado_version": exec_info.get("vivado_version", "unknown"),
        "detail": r2r_detail,
        "physopt_info": physopt_info,
    }


def enrich_physopt_logs(rows: list[dict], out_root: Path) -> None:
    """Idempotently update physopt_log.txt with console cell counts and LUT/FF deltas vs physopt=0."""
    by_key = {
        (r["variant"], r["period_ns"], r["io_mode"], r["place_dir"], r["route_dir"], r["physopt"]): r
        for r in rows
    }

    for r in rows:
        if r["physopt"] != 1:
            continue
        run_dir = out_root / r["run_id"]
        log_path = run_dir / "physopt_log.txt"
        if not log_path.is_file():
            continue

        added_cells, removed_cells = parse_physopt_console_cells(run_dir / "console.log")
        ref = by_key.get((r["variant"], r["period_ns"], r["io_mode"], r["place_dir"], r["route_dir"], 0))
        if ref is not None:
            ref_id = ref["run_id"]
            dlut = f"{r['lut'] - ref['lut']:+d}"
            dff = f"{r['ff'] - ref['ff']:+d}"
            dwns = f"{r['wns_r2r'] - ref['wns_r2r']:+.3f}"
        else:
            ref_id = "NA"
            dlut = "NA"
            dff = "NA"
            dwns = "NA"

        raw_lines = log_path.read_text(encoding="utf-8", errors="replace").splitlines()
        base_lines: list[str] = []
        for ln in raw_lines:
            base_lines.append(ln)
            if ln.strip() == "# --- TCL PHYSOPT LOG END ---":
                break
        if not base_lines or base_lines[-1].strip() != "# --- TCL PHYSOPT LOG END ---":
            base_lines = [ln for ln in raw_lines if not ln.startswith(("log_physopt_", "vs_po0_"))]
            base_lines.append("# --- TCL PHYSOPT LOG END ---")

        extra_lines = [
            f"log_physopt_added_cells_total={added_cells}",
            f"log_physopt_removed_cells_total={removed_cells}",
            f"vs_po0_ref_run_id={ref_id}",
            f"vs_po0_delta_lut={dlut}",
            f"vs_po0_delta_ff={dff}",
            f"vs_po0_delta_wns_r2r={dwns}",
        ]
        log_path.write_text("\n".join(base_lines + extra_lines) + "\n", encoding="utf-8")
        r["physopt_info"] = parse_kv_file(log_path)


def collect_execution_records(out_root: Path) -> list[dict]:
    records: list[dict] = []
    for d in sorted(out_root.iterdir()):
        if not d.is_dir():
            continue
        ef = d / "execution.json"
        if ef.is_file():
            records.append(json.loads(ef.read_text(encoding="utf-8")))
    return records


def evaluate_test_cases(
    rows: list[dict],
    exec_records: list[dict],
    out_root: Path,
    src_record: dict,
    manifest: dict,
    meta: dict,
) -> list[dict]:
    tcs: list[dict] = []

    # TC-01: Source freeze
    freeze_ok, freeze_errs = verify_source_freeze(src_record)
    tcs.append(
        {
            "id": "TC-01",
            "name": "Đóng băng nguồn",
            "pass": freeze_ok,
            "detail": (
                "SHA-256 nguồn khớp 100% trước/sau và khớp .github-publish-Project"
                if freeze_ok
                else "; ".join(freeze_errs)
            ),
        }
    )

    # TC-02: Reproduce S0 baseline
    by_id = {r["run_id"]: r for r in rows}
    f_ref = S0_REFS["f"]
    nf_ref = S0_REFS["nf"]
    f_s0 = by_id.get("f_6p500_A_Default_Default_po0")
    nf_s0 = by_id.get("nf_7p400_A_Default_Default_po0")
    if f_s0 is None or nf_s0 is None:
        tc02_ok = False
        tc02_msg = f"Thiếu lượt S0 (f={f_s0 is not None}, nf={nf_s0 is not None})"
    else:
        f_ok = (
            f_s0["lut"] == f_ref["lut"]
            and f_s0["ff"] == f_ref["ff"]
            and abs(f_s0["wns_r2r"] - f_ref["wns_r2r"]) <= f_ref["tol"]
        )
        nf_ok = (
            nf_s0["lut"] == nf_ref["lut"]
            and nf_s0["ff"] == nf_ref["ff"]
            and abs(nf_s0["wns_r2r"] - nf_ref["wns_r2r"]) <= nf_ref["tol"]
        )
        tc02_ok = f_ok and nf_ok
        tc02_msg = (
            f"F: LUT={f_s0['lut']}/{f_ref['lut']}, FF={f_s0['ff']}/{f_ref['ff']}, "
            f"WNS_R2R={f_s0['wns_r2r']:+.3f} (mốc +{f_ref['wns_r2r']:.3f}); "
            f"NF: LUT={nf_s0['lut']}/{nf_ref['lut']}, FF={nf_s0['ff']}/{nf_ref['ff']}, "
            f"WNS_R2R={nf_s0['wns_r2r']:+.3f} (mốc +{nf_ref['wns_r2r']:.3f})"
        )
    tcs.append({"id": "TC-02", "name": "Tái lập mốc S0", "pass": tc02_ok, "detail": tc02_msg})

    # TC-03: Clock & IO contract
    bad_clk = [r["run_id"] for r in rows if not r["clk_ok"]]
    tc03_ok = len(rows) > 0 and len(bad_clk) == 0
    tcs.append(
        {
            "id": "TC-03",
            "name": "Hợp đồng clock",
            "pass": tc03_ok,
            "detail": (
                f"Tất cả {len(rows)} lượt đúng period/uncertainty/IO và chỉ có 1 clock 'clk'"
                if tc03_ok
                else f"Lỗi ở: {bad_clk}"
            ),
        }
    )

    # TC-04: Clean route & DRC
    bad_route = [
        r["run_id"]
        for r in rows
        if r["unrouted_nets"] != 0 or r["routing_errors"] != 0 or r["drc_errors"] != 0
    ]
    tc04_ok = len(rows) > 0 and len(bad_route) == 0
    tcs.append(
        {
            "id": "TC-04",
            "name": "Route sạch",
            "pass": tc04_ok,
            "detail": (
                f"Tất cả {len(rows)} lượt có 0 net chưa route, 0 lỗi định tuyến, 0 lỗi DRC Error"
                if tc04_ok
                else f"Lỗi ở: {bad_route}"
            ),
        }
    )

    # TC-05: Resources (DSP=0, BRAM=0)
    bad_res = [r["run_id"] for r in rows if r["dsp"] != 0 or r["bram"] != 0]
    tc05_ok = len(rows) > 0 and len(bad_res) == 0
    tcs.append(
        {
            "id": "TC-05",
            "name": "Tài nguyên",
            "pass": tc05_ok,
            "detail": f"Tất cả {len(rows)} lượt đạt DSP=0, BRAM=0" if tc05_ok else f"Vi phạm ở: {bad_res}",
        }
    )

    # TC-06: Matrix completeness & execution.json for all attempts
    expected_s0 = {p.run_id for p in build_s0_points()}
    expected_s1 = {p.run_id for p in build_s1_points()}
    done_ids = {r["run_id"] for r in rows if not r["has_empty"]}
    failed_execs = [
        f"{rec['run_id']}(rc={rec.get('exit_code')})"
        for rec in exec_records
        if rec.get("exit_code") != 0 or not rec.get("completion_marker_found")
    ]
    s0_done = len(expected_s0 & done_ids)
    s1_done = len(expected_s1 & done_ids)
    s2_done = sum(1 for r in rows if r["group"] == "S2" and not r["has_empty"])
    s3_done = sum(1 for r in rows if r["group"] == "S3" and not r["has_empty"])
    missing_exec_dirs = [
        d.name
        for d in sorted(out_root.iterdir())
        if d.is_dir() and not (d / "execution.json").is_file()
    ]
    tc06_ok = (
        s0_done == len(expected_s0)
        and s1_done == len(expected_s1)
        and len(failed_execs) == 0
        and len(missing_exec_dirs) == 0
    )
    tc06_msg = (
        f"S0={s0_done}/{len(expected_s0)}, S1={s1_done}/{len(expected_s1)}, "
        f"S2={s2_done}/9, S3={s3_done}/{3 if meta.get('s3_period_ns') else 0}; "
        f"failed_exec={failed_execs}, missing_exec_dir={missing_exec_dirs}"
    )
    tcs.append({"id": "TC-06", "name": "Đủ ma trận", "pass": tc06_ok, "detail": tc06_msg})

    # TC-07: Evidence & manifest
    req_files = ("tool_help.txt", "source_sha256.json", "manifest.json", "summary.csv", "summary.md")
    missing_req = [f for f in req_files if not (out_root / f).is_file()]
    man_ok, man_errs = verify_manifest(out_root, manifest)
    tc07_ok = len(missing_req) == 0 and man_ok
    tcs.append(
        {
            "id": "TC-07",
            "name": "Bằng chứng",
            "pass": tc07_ok,
            "detail": (
                f"Đủ các file tổng hợp và {len(manifest['evidence_sha256'])} hash trong manifest khớp 100%"
                if tc07_ok
                else f"missing={missing_req}, man_errs={man_errs[:3]}"
            ),
        }
    )

    # TC-08: physopt_log.txt & deltas vs po0
    po1_rows = [r for r in rows if r["physopt"] == 1]
    by_key = {
        (r["variant"], r["period_ns"], r["io_mode"], r["place_dir"], r["route_dir"], r["physopt"]): r
        for r in rows
    }
    bad_po_logs: list[str] = []
    req_po_keys = (
        "post_place_wns_r2r_before",
        "post_place_wns_r2r_after",
        "post_route_wns_r2r_before",
        "post_route_physopt",
        "post_route_wns_r2r_after",
        "post_place_replica_cells_added",
        "log_physopt_added_cells_total",
        "vs_po0_delta_lut",
        "vs_po0_delta_ff",
    )
    for r in po1_rows:
        info = r.get("physopt_info", {})
        missing_k = [k for k in req_po_keys if k not in info]
        has_po0 = (r["variant"], r["period_ns"], r["io_mode"], r["place_dir"], r["route_dir"], 0) in by_key
        missing_delta = has_po0 and (info.get("vs_po0_delta_lut") == "NA" or info.get("vs_po0_delta_ff") == "NA")
        if missing_k or missing_delta:
            bad_po_logs.append(r["run_id"])
    tc08_ok = len(po1_rows) > 0 and len(bad_po_logs) == 0
    tcs.append(
        {
            "id": "TC-08",
            "name": "Log phys_opt",
            "pass": tc08_ok,
            "detail": (
                f"Đủ physopt_log.txt cho cả {len(po1_rows)}/{len(po1_rows)} lượt physopt=1 (WNS trước/sau, post_route_physopt, cell nhân bản, delta LUT/FF)"
                if tc08_ok
                else f"Thiếu hoặc sai ở {len(bad_po_logs)} lượt: {bad_po_logs[:5]}"
            ),
        }
    )

    return tcs


def write_summary_csv(path: Path, rows: list[dict]) -> None:
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=SUMMARY_FIELDS)
        writer.writeheader()
        for r in rows:
            writer.writerow(
                {
                    "variant": r["variant"],
                    "period_ns": r["period_ns"],
                    "io_mode": r["io_mode"],
                    "place_dir": r["place_dir"],
                    "route_dir": r["route_dir"],
                    "physopt": r["physopt"],
                    "lut": r["lut"],
                    "ff": r["ff"],
                    "dsp": r["dsp"],
                    "bram": r["bram"],
                    "wns_all": f"{r['wns_all']:.3f}",
                    "whs_all": f"{r['whs_all']:.3f}",
                    "wns_r2r": f"{r['wns_r2r']:.3f}",
                    "whs_r2r": f"{r['whs_r2r']:.3f}",
                    "r2r_levels": r["r2r_levels"],
                    "r2r_datapath_ns": f"{r['r2r_datapath_ns']:.3f}",
                    "r2r_start": r["r2r_start"],
                    "r2r_end": r["r2r_end"],
                    "unrouted_nets": r["unrouted_nets"],
                    "drc_errors": r["drc_errors"],
                    "runtime_s": f"{r['runtime_s']:.2f}",
                    "pass_r2r": "true" if r["pass_r2r"] else "false",
                }
            )


def _fmt_float(val: float | None, signed: bool = False) -> str:
    if val is None:
        return "—"
    return f"{val:+.3f}" if signed else f"{val:.3f}"


def _s1_report_sentence(label: str, period_ns: float, stats: dict) -> str:
    mhz = 1000.0 / period_ns
    k = stats["passed"]
    n = stats["total"]
    if n == 0:
        return f"- **{label} @ {period_ns:.3f} ns ({mhz:.1f} MHz)**: chưa có dữ liệu S1."
    if k == n:
        return (
            f"- **{label} @ {period_ns:.3f} ns**: "
            f"`\"Fmax,R2R ≥ {mhz:.1f} MHz đạt ở {k}/{n} lượt P&R (WNS R2R từ {stats['min']:+.3f} đến {stats['max']:+.3f} ns)\"`."
        )
    if k * 2 >= n:
        return (
            f"- **{label} @ {period_ns:.3f} ns**: "
            f"`\"Fmax,R2R ≥ {mhz:.1f} MHz đạt ở {k}/{n} lượt ({100.0 * k / n:.1f}%); "
            f"con số {mhz:.1f} MHz là mức đạt được, không phải mức đảm bảo cho mọi chiến lược "
            f"(WNS R2R từ {stats['min']:+.3f} đến {stats['max']:+.3f} ns)\"`."
        )
    return (
        f"- **{label} @ {period_ns:.3f} ns**: chỉ đạt {k}/{n} lượt (< 50%). "
        f"Theo §7 cần hạ mức công bố xuống chu kỳ nhỏ nhất mà mọi lượt đều đạt (cân nhắc quét thêm 6,8 / 7,0 ns với `PLACE_SET × po0`)."
    )


def write_summary_md(
    path: Path,
    rows: list[dict],
    tcs: list[dict],
    out_root: Path,
    meta: dict,
) -> None:
    group_jobs = meta.get("group_jobs", {})
    jobs_desc = ", ".join(f"{g}: `--jobs {group_jobs[g]}`" for g in ("S0", "S1", "S2", "S3") if g in group_jobs)
    if not jobs_desc:
        jobs_desc = "chưa ghi"
    vivado_ver = next((r["vivado_version"] for r in rows if r.get("vivado_version")), "Vivado v2026.1")

    lines = [
        "# Tổng hợp quét đa chiến lược P&R kết hợp `phys_opt_design` (MAC-F & MAC-NF)",
        "",
        f"- Ngày tạo: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"- Công cụ & cấu hình: `{vivado_ver}`, part `xc7a35tcpg236-1`, OOC, `-max_dsp 0 -max_bram 0`, `general.maxThreads 4`",
        f"- Thư mục bằng chứng: `{out_root.relative_to(REPO_ROOT).as_posix()}`",
        f"- Số luồng song song mỗi nhóm: {jobs_desc}. **Lưu ý:** kết quả timing không phụ thuộc `--jobs`, nhưng `runtime_s` thì có — **không so sánh thời gian chạy giữa các nhóm**.",
        "",
        "## Ghi chú phương pháp & cấu hình (theo `tool_help.txt` và quyết định 20/11/2026)",
        "",
        "- **Quét đa chiến lược (multi-strategy):** `place_design -help` trong Vivado 2026.1 **không có tùy chọn seed** chính thức (`-seed`), nên mỗi điểm trong ma trận là một tổ hợp `(place_dir, route_dir, physopt)`.",
        "- **Điều chỉnh `PLACE_SET`:** Theo `tool_help.txt`, Vivado 2026.1 không hỗ trợ `SpreadLogic_high` cho 7-series (chỉ có `SSI_SpreadLogic_high` cho thiết bị đa SLR). Directive này được thay bằng **`AltSpreadLogic_medium`** để giữ đủ 8 chiến lược mỗi nhóm: `Default, Explore, ExtraNetDelay_high, ExtraNetDelay_low, ExtraPostPlacementOpt, ExtraTimingOpt, AltSpreadLogic_high, AltSpreadLogic_medium`.",
        "- **Quy tắc R2R & điều kiện `phys_opt_design` sau route:** Mọi kết luận dùng **WNS/WHS R2R** (`REG2REG_CLK_SETUP` / `REG2REG_CLK_HOLD`). Vì `wns_all` ở `io_mode A` luôn âm do đường ra cổng `in_ready`, điều kiện kích hoạt `phys_opt_design` sau route kiểm tra **`WNS R2R < 0`** (`post_route_physopt=0|1` trong `physopt_log.txt`).",
        "- **Độ lệch chuẩn:** Toàn bộ cột `Std` sử dụng **độ lệch chuẩn mẫu** (`statistics.stdev`, chia `n − 1`).",
        "",
        "## 1. Thống kê độ ổn định ở chu kỳ công bố (nhóm S1)",
        "",
        "| Lõi | Chu kỳ (ns) | `physopt` | Đạt / Tổng | Tỉ lệ đạt | WNS R2R Min (ns) | Median (ns) | Max (ns) | Std mẫu (ns) | ΔLUT TB vs po0 | ΔFF TB vs po0 |",
        "|---|---:|:---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]

    by_key = {
        (r["variant"], r["period_ns"], r["io_mode"], r["place_dir"], r["route_dir"], r["physopt"]): r
        for r in rows
    }

    s1_overall_stats: dict[str, dict] = {}
    for label, variant, p_str in (("MAC-F", "f", "6.500"), ("MAC-NF", "nf", "7.400")):
        s1_all = [r for r in rows if r["group"] == "S1" and r["variant"] == variant and r["period_ns"] == p_str]
        s1_overall_stats[variant] = compute_wns_stats(s1_all)
        for po_lbl, subset in (
            ("0", [r for r in s1_all if r["physopt"] == 0]),
            ("1", [r for r in s1_all if r["physopt"] == 1]),
            ("Tổng (0+1)", s1_all),
        ):
            st = compute_wns_stats(subset)
            dlut_str = "—"
            dff_str = "—"
            if po_lbl == "1" and subset:
                dluts, dffs = [], []
                for r in subset:
                    ref = by_key.get((r["variant"], r["period_ns"], r["io_mode"], r["place_dir"], r["route_dir"], 0))
                    if ref:
                        dluts.append(r["lut"] - ref["lut"])
                        dffs.append(r["ff"] - ref["ff"])
                if dluts:
                    dlut_str = f"{statistics.mean(dluts):+.1f}"
                    dff_str = f"{statistics.mean(dffs):+.1f}"
            rate_str = f"{100.0 * st['pass_rate']:.1f}%" if st["total"] else "—"
            lines.append(
                f"| {label} | {p_str} | {po_lbl} | {st['passed']}/{st['total']} | {rate_str} | "
                f"{_fmt_float(st['min'], True)} | {_fmt_float(st['median'], True)} | {_fmt_float(st['max'], True)} | "
                f"{_fmt_float(st['std'], False)} | {dlut_str} | {dff_str} |"
            )

    # Check phys_opt activity & degradation across all physopt=1 runs
    po1_all = [r for r in rows if r["physopt"] == 1]
    post_route_triggered = [r for r in po1_all if r.get("physopt_info", {}).get("post_route_physopt") == "1"]
    post_place_degraded = [r for r in po1_all if r.get("physopt_info", {}).get("post_place_degraded") == "1"]
    post_route_degraded = [r for r in po1_all if r.get("physopt_info", {}).get("post_route_degraded") == "1"]
    po1_worse_than_po0 = []
    for r in po1_all:
        ref = by_key.get((r["variant"], r["period_ns"], r["io_mode"], r["place_dir"], r["route_dir"], 0))
        if ref and r["wns_r2r"] < ref["wns_r2r"]:
            po1_worse_than_po0.append((r, ref))

    lines.extend(["", "### Nhận xét hoạt động của `phys_opt_design`", ""])
    pr_trig_ids = ", ".join(f"`{r['run_id']}`" for r in post_route_triggered)
    lines.append(
        f"- Số lượt kích hoạt `phys_opt_design` sau route (`post_route_physopt=1`, điều kiện `WNS R2R < 0`): "
        f"**{len(post_route_triggered)}/{len(po1_all)}** lượt"
        + (f" ({pr_trig_ids})." if post_route_triggered else ".")
    )
    if post_place_degraded or post_route_degraded:
        deg_unique = list({r["run_id"]: r for r in post_place_degraded + post_route_degraded}.values())
        deg_items = [
            f"`{r['run_id']}` (post-place Δ={r['physopt_info'].get('post_place_wns_r2r_delta', 'NA')}, "
            f"post-route Δ={r['physopt_info'].get('post_route_wns_r2r_delta', 'NA')})"
            for r in deg_unique
        ]
        lines.append(f"- Lượt có WNS R2R nội bước giảm sau khi gọi `phys_opt_design` (vẫn giữ kết quả cuối theo chốt): {', '.join(deg_items)}.")
    else:
        lines.append("- Không có lượt nào bị giảm WNS R2R ngay sau bước `phys_opt_design` (`post_place_degraded=0`, `post_route_degraded=0` ở mọi lượt).")
    if po1_worse_than_po0:
        worse_str = ", ".join(
            f"`{r['run_id']}` ({r['wns_r2r']:+.3f} vs po0 {ref['wns_r2r']:+.3f}, Δ={r['wns_r2r']-ref['wns_r2r']:+.3f} ns)"
            for r, ref in po1_worse_than_po0
        )
        lines.append(f"- So với lượt `physopt=0` cùng chiến lược đặt/định tuyến, các lượt sau có WNS R2R cuối thấp hơn (vẫn giữ nguyên số đo thật): {worse_str}.")

    # Section 2: S2 & S3
    lines.extend(["", "## 2. Kết luận trần Fmax (nhóm S2) và tách đóng góp `phys_opt_design` (nhóm S3)", ""])
    top3 = meta.get("s2_top3") or []
    if top3:
        top3_str = ", ".join(f"`{p}/{rt}`" for p, rt in top3)
        lines.append(f"- **Top 3 tổ hợp từ S1 (`f`, 6,500 ns, `po1`):** {top3_str}.")

    s2_rows = [r for r in rows if r["group"] == "S2"]
    s3_rows = [r for r in rows if r["group"] == "S3"]
    if s2_rows:
        lines.extend(
            [
                "",
                "| Chu kỳ S2 (ns) | Fmax tương ứng (MHz) | Đạt / Tổng | WNS R2R Min (ns) | Median (ns) | Max (ns) | Std mẫu (ns) | Đủ ngưỡng §7 (≥ 2/3) |",
                "|---:|---:|---:|---:|---:|---:|---:|:---:|",
            ]
        )
        min_any_p = None
        min_2of3_p = None
        min_all_p = None
        for p in sorted(S2_PERIODS, reverse=True):
            p_str = f"{p:.3f}"
            sub = [r for r in s2_rows if r["period_ns"] == p_str]
            st = compute_wns_stats(sub)
            mhz = 1000.0 / p
            ok_2of3 = st["total"] > 0 and st["passed"] >= 2
            if st["passed"] >= 1:
                min_any_p = p
            if ok_2of3:
                min_2of3_p = p
            if st["total"] > 0 and st["passed"] == st["total"]:
                min_all_p = p
            lines.append(
                f"| {p_str} | {mhz:.2f} | {st['passed']}/{st['total']} | "
                f"{_fmt_float(st['min'], True)} | {_fmt_float(st['median'], True)} | "
                f"{_fmt_float(st['max'], True)} | {_fmt_float(st['std'], False)} | "
                f"{'ĐẠT' if ok_2of3 else 'KHÔNG'} |"
            )

        lines.append("")
        if min_any_p is not None:
            lines.append(
                f"- Chu kỳ nhỏ nhất của `MAC-F` có **ít nhất 1 lượt** S2 đạt: **{min_any_p:.3f} ns** ({1000.0 / min_any_p:.2f} MHz)."
            )
        else:
            lines.append("- Không có lượt S2 nào đạt ở cả 3 mức 6,200 / 6,000 / 5,800 ns.")
        if min_2of3_p is not None:
            lines.append(
                f"- Chu kỳ nhỏ nhất của `MAC-F` đạt **ngưỡng §7 (≥ 2/3 lượt)**: **{min_2of3_p:.3f} ns** ({1000.0 / min_2of3_p:.2f} MHz)."
            )
        else:
            lines.append("- Không có mức S2 nào đạt ngưỡng công bố ≥ 2/3 lượt theo §7.")
        if min_all_p is not None:
            lines.append(
                f"- Chu kỳ nhỏ nhất của `MAC-F` mà **mọi lượt (3/3)** trong nhóm S2 đều đạt: **{min_all_p:.3f} ns** ({1000.0 / min_all_p:.2f} MHz)."
            )
        else:
            lines.append("- Không có mức chu kỳ nào trong nhóm S2 đạt trọn vẹn 3/3 lượt.")

    if s3_rows:
        s3_p = meta.get("s3_period_ns")
        lines.extend(
            [
                "",
                f"### Đối chiếu S2 (`po1`) vs S3 (`po0`) tại chu kỳ {s3_p:.3f} ns ({1000.0 / s3_p:.2f} MHz)",
                "",
                "| Place / Route | WNS R2R `po0` (ns) | WNS R2R `po1` (ns) | ΔWNS (`po1 − po0`) | Pass `po0` → `po1` | LUT `po0` → `po1` (Δ) | FF `po0` → `po1` (Δ) | `post_route_physopt` |",
                "|---|---:|---:|---:|:---:|---|---|:---:|",
            ]
        )
        for r3 in s3_rows:
            r2 = by_key.get(("f", r3["period_ns"], "A", r3["place_dir"], r3["route_dir"], 1))
            if r2:
                dwns = r2["wns_r2r"] - r3["wns_r2r"]
                dlut = r2["lut"] - r3["lut"]
                dff = r2["ff"] - r3["ff"]
                pr_flag = r2.get("physopt_info", {}).get("post_route_physopt", "?")
                lines.append(
                    f"| `{r3['place_dir']}/{r3['route_dir']}` | {r3['wns_r2r']:+.3f} | {r2['wns_r2r']:+.3f} | "
                    f"{dwns:+.3f} | {'PASS' if r3['pass_r2r'] else 'FAIL'} → {'PASS' if r2['pass_r2r'] else 'FAIL'} | "
                    f"{r3['lut']} → {r2['lut']} ({dlut:+d}) | {r3['ff']} → {r2['ff']} ({dff:+d}) | {pr_flag} |"
                )

    # Section 3: Detailed table
    lines.extend(
        [
            "",
            "## 3. Bảng kết quả chi tiết toàn bộ các lượt chạy",
            "",
            "| Nhóm | Lõi | Chu kỳ (ns) | Place | Route | `po` | LUT | FF | WNS toàn TK | WNS R2R | WHS R2R | Levels | Datapath (ns) | Post-route `po` | ΔLUT vs po0 | ΔFF vs po0 | Pass R2R | Đường găng R2R (`start -> end`) |",
            "|---|---|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---:|:---:|---:|---:|:---:|---|",
        ]
    )
    for r in rows:
        pinfo = r.get("physopt_info", {})
        pr_po = pinfo.get("post_route_physopt", "—") if r["physopt"] == 1 else "—"
        dlut_c = pinfo.get("vs_po0_delta_lut", "—") if r["physopt"] == 1 else "—"
        dff_c = pinfo.get("vs_po0_delta_ff", "—") if r["physopt"] == 1 else "—"
        lines.append(
            f"| {r['group']} | {r['variant'].upper()} | {r['period_ns']} | {r['place_dir']} | {r['route_dir']} | "
            f"{r['physopt']} | {r['lut']} | {r['ff']} | {r['wns_all']:+.3f} | {r['wns_r2r']:+.3f} | "
            f"{r['whs_r2r']:+.3f} | {r['r2r_levels']} | {r['r2r_datapath_ns']:.3f} | {pr_po} | {dlut_c} | {dff_c} | "
            f"{'PASS' if r['pass_r2r'] else 'FAIL'} | `{r['r2r_start']}` → `{r['r2r_end']}` |"
        )

    # Section 4: Test Cases TC-01..TC-08
    lines.extend(
        [
            "",
            "## 4. Kết quả kiểm tra Test Cases (TC-01..TC-08)",
            "",
            "| ID | Kiểm tra | Trạng thái | Chi tiết |",
            "|---|---|:---:|---|",
        ]
    )
    for tc in tcs:
        st = "PASS" if tc["pass"] else "FAIL"
        lines.append(f"| {tc['id']} | {tc['name']} | **{st}** | {tc['detail']} |")

    # Section 5: Report sentences per §7
    lines.extend(["", "## 5. Câu đề xuất cho báo cáo (theo §7)", ""])
    lines.append(_s1_report_sentence("MAC-F", 6.500, s1_overall_stats.get("f", compute_wns_stats([]))))
    lines.append(_s1_report_sentence("MAC-NF", 7.400, s1_overall_stats.get("nf", compute_wns_stats([]))))
    if s2_rows:
        best_2of3 = None
        best_2of3_cnt = (0, 0)
        for p in sorted(S2_PERIODS):
            sub = [r for r in s2_rows if r["period_ns"] == f"{p:.3f}"]
            st = compute_wns_stats(sub)
            if st["total"] > 0 and st["passed"] >= 2:
                best_2of3 = p
                best_2of3_cnt = (st["passed"], st["total"])
                break
        if best_2of3 is not None:
            mhz = 1000.0 / best_2of3
            lines.append(
                f"- **MAC-F với `phys_opt_design` (S2):** "
                f"`\"có thể nâng lên {mhz:.1f} MHz ({best_2of3:.3f} ns) khi bật phys_opt_design (đạt {best_2of3_cnt[0]}/{best_2of3_cnt[1]} lượt trong nhóm top-3 S2)\"`."
            )
        else:
            lines.append(
                "- **MAC-F với `phys_opt_design` (S2):** không đạt ≥ 2/3 lượt ở các chu kỳ 6,200 / 6,000 / 5,800 ns, nên **không** viết câu nâng trần Fmax."
            )

    lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def evaluate_test_cases_s4(
    rows: list[dict],
    exec_records: list[dict],
    out_root: Path,
    src_record: dict,
    manifest: dict,
    meta: dict,
) -> list[dict]:
    """Evaluate TC-01, TC-03..TC-11 for the S4 sweep directory."""
    tcs: list[dict] = []

    # TC-01: Source freeze
    freeze_ok, freeze_errs = verify_source_freeze(src_record)
    tcs.append(
        {
            "id": "TC-01",
            "name": "Đóng băng nguồn",
            "pass": freeze_ok,
            "detail": (
                "SHA-256 nguồn khớp 100% trước/sau và khớp .github-publish-Project"
                if freeze_ok
                else "; ".join(freeze_errs)
            ),
        }
    )

    # TC-03: Clock & IO contract
    bad_clk = [r["run_id"] for r in rows if not r["clk_ok"]]
    tc03_ok = len(rows) > 0 and len(bad_clk) == 0
    tcs.append(
        {
            "id": "TC-03",
            "name": "Hợp đồng clock",
            "pass": tc03_ok,
            "detail": (
                f"Tất cả {len(rows)} lượt đúng period/uncertainty/IO và chỉ có 1 clock 'clk'"
                if tc03_ok
                else f"Lỗi ở: {bad_clk}"
            ),
        }
    )

    # TC-04: Clean route & DRC
    bad_route = [
        r["run_id"]
        for r in rows
        if r["unrouted_nets"] != 0 or r["routing_errors"] != 0 or r["drc_errors"] != 0
    ]
    tc04_ok = len(rows) > 0 and len(bad_route) == 0
    tcs.append(
        {
            "id": "TC-04",
            "name": "Route sạch",
            "pass": tc04_ok,
            "detail": (
                f"Tất cả {len(rows)} lượt có 0 net chưa route, 0 lỗi định tuyến, 0 lỗi DRC Error"
                if tc04_ok
                else f"Lỗi ở: {bad_route}"
            ),
        }
    )

    # TC-05: Resources (DSP=0, BRAM=0)
    bad_res = [r["run_id"] for r in rows if r["dsp"] != 0 or r["bram"] != 0]
    tc05_ok = len(rows) > 0 and len(bad_res) == 0
    tcs.append(
        {
            "id": "TC-05",
            "name": "Tài nguyên",
            "pass": tc05_ok,
            "detail": f"Tất cả {len(rows)} lượt đạt DSP=0, BRAM=0" if tc05_ok else f"Vi phạm ở: {bad_res}",
        }
    )

    # TC-06: Matrix completeness & execution.json
    expected_s4a = {p.run_id for p in build_s4a_points()}
    done_ids = {r["run_id"] for r in rows if not r["has_empty"]}
    s4a_done = len(expected_s4a & done_ids)
    s4a_rows = [r for r in rows if r["group"] == "S4a"]
    s4a_passed = sum(1 for r in s4a_rows if bool(r["pass_r2r"]))
    s4b_done = sum(1 for r in rows if r["group"] == "S4b" and not r["has_empty"])
    s4c_done = sum(1 for r in rows if r["group"] == "S4c" and not r["has_empty"])
    need_s4c = bool(meta.get("s4c_triggered", False)) or (s4a_done == 8 and s4a_passed < 6)
    failed_execs = [
        f"{rec['run_id']}(rc={rec.get('exit_code')})"
        for rec in exec_records
        if rec.get("exit_code") != 0 or not rec.get("completion_marker_found")
    ]
    missing_exec_dirs = [
        d.name
        for d in sorted(out_root.iterdir())
        if d.is_dir() and not (d / "execution.json").is_file()
    ]
    tc06_ok = (
        s4a_done == 8
        and s4b_done == 6
        and (not need_s4c or s4c_done == 8)
        and len(failed_execs) == 0
        and len(missing_exec_dirs) == 0
    )
    s4c_note = f"{s4c_done}/8" if need_s4c else "bỏ qua (S4a >= 6/8)"
    tcs.append(
        {
            "id": "TC-06",
            "name": "Đủ ma trận",
            "pass": tc06_ok,
            "detail": (
                f"S4a={s4a_done}/8 (đạt {s4a_passed}/8), S4b={s4b_done}/6, S4c={s4c_note}; "
                f"failed_exec={failed_execs}, missing_exec_dir={missing_exec_dirs}"
            ),
        }
    )

    # TC-07: Evidence & manifest
    req_files = ("tool_help.txt", "source_sha256.json", "manifest.json", "summary.csv", "summary.md")
    missing_req = [f for f in req_files if not (out_root / f).is_file()]
    man_ok, man_errs = verify_manifest(out_root, manifest)
    tc07_ok = len(missing_req) == 0 and man_ok
    tcs.append(
        {
            "id": "TC-07",
            "name": "Bằng chứng",
            "pass": tc07_ok,
            "detail": (
                f"Đủ các file tổng hợp và {len(manifest['evidence_sha256'])} hash trong manifest khớp 100%"
                if tc07_ok
                else f"missing={missing_req}, man_errs={man_errs[:3]}"
            ),
        }
    )

    # TC-08: phys_opt N/A in S4
    po1_cnt = sum(1 for r in rows if r["physopt"] == 1)
    tc08_ok = po1_cnt == 0
    tcs.append(
        {
            "id": "TC-08",
            "name": "Log phys_opt",
            "pass": tc08_ok,
            "detail": (
                "N/A — S4 chạy 100% luồng chuẩn physopt=0 (0 lượt physopt=1)"
                if tc08_ok
                else f"Phát hiện {po1_cnt} lượt physopt=1 ngoài phạm vi S4"
            ),
        }
    )

    # TC-09: Exact repro of 3 S3 reference runs
    tc09_ok, tc09_msg = check_tc09_repro(rows)
    tcs.append({"id": "TC-09", "name": "Tái lập S3", "pass": tc09_ok, "detail": tc09_msg})

    # TC-10: Runner hygiene (no -p/, appdata/, localappdata/, tmp/ in run dirs)
    dirty_subdirs = [
        f"{d.name}/{sub}"
        for d in sorted(out_root.iterdir())
        if d.is_dir()
        for sub in ("-p", "appdata", "localappdata", "tmp")
        if (d / sub).exists()
    ]
    tc10_ok = len(rows) > 0 and len(dirty_subdirs) == 0
    tcs.append(
        {
            "id": "TC-10",
            "name": "Vệ sinh runner",
            "pass": tc10_ok,
            "detail": (
                f"0 thư mục rác (-p/, appdata/, localappdata/, tmp/) trong cả {len(rows)} thư mục lượt chạy"
                if tc10_ok
                else f"Phát hiện thư mục rác: {dirty_subdirs[:10]}"
            ),
        }
    )

    # TC-11: Critical paths of S4a + repeated start -> end pairs (>= 2 times)
    missing_paths = [
        r["run_id"]
        for r in s4a_rows
        if not r.get("r2r_start") or not r.get("r2r_end") or int(r.get("r2r_levels", -1)) < 0
    ]
    pair_counts = Counter((r["r2r_start"], r["r2r_end"]) for r in s4a_rows if r.get("r2r_start") and r.get("r2r_end"))
    repeated = [(pair, cnt) for pair, cnt in pair_counts.most_common() if cnt >= 2]
    rep_desc = (
        "; ".join(f"{sp} -> {ep} ({cnt} lần)" for (sp, ep), cnt in repeated)
        if repeated
        else "Không có cặp start -> end nào lặp >= 2 lần (8/8 đường găng khác nhau)"
    )
    tc11_ok = len(s4a_rows) == 8 and len(missing_paths) == 0
    tcs.append(
        {
            "id": "TC-11",
            "name": "Đường găng S4a",
            "pass": tc11_ok,
            "detail": (
                f"Đủ 8/8 đường găng + level; lặp >= 2 lần: {rep_desc}"
                if tc11_ok
                else f"Thiếu đường găng S4a: count={len(s4a_rows)}, missing={missing_paths}"
            ),
        }
    )

    return tcs


def write_summary_md_s4(
    path: Path,
    rows: list[dict],
    tcs: list[dict],
    out_root: Path,
    meta: dict,
) -> None:
    group_jobs = meta.get("group_jobs", {})
    jobs_desc = ", ".join(
        f"{g}: `--jobs {group_jobs[g]}`" for g in ("S4a", "S4b", "S4c") if g in group_jobs
    )
    if not jobs_desc:
        jobs_desc = "chưa ghi"
    vivado_ver = next((r["vivado_version"] for r in rows if r.get("vivado_version")), "Vivado v2026.1")

    s4a_rows = [r for r in rows if r["group"] == "S4a"]
    s4b_rows = [r for r in rows if r["group"] == "S4b"]
    s4c_rows = [r for r in rows if r["group"] == "S4c"]
    st_s4a = compute_wns_stats(s4a_rows)

    lines = [
        "# Tổng hợp S4: Xác nhận Fmax,R2R chính thức 172,4 MHz (5,8 ns) cho MAC-F",
        "",
        f"- Ngày tạo: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"- Công cụ & cấu hình: `{vivado_ver}`, part `xc7a35tcpg236-1`, OOC, `-max_dsp 0 -max_bram 0`, `general.maxThreads 4`, luồng chuẩn `physopt = 0`",
        f"- Thư mục bằng chứng: `{out_root.relative_to(REPO_ROOT).as_posix()}`",
        f"- Số luồng song song mỗi nhóm: {jobs_desc}. **Lưu ý:** kết quả timing không phụ thuộc `--jobs`, nhưng `runtime_s` thì có — **không so sánh thời gian chạy giữa các nhóm**.",
        "- **Độ lệch chuẩn & phương pháp:** dùng **độ lệch chuẩn mẫu** (`statistics.stdev`, `n − 1`); `place_design` không có tùy chọn seed (`quét đa chiến lược`); `PLACE_SET` gồm 8 chiến lược (`Default, Explore, ExtraNetDelay_high, ExtraNetDelay_low, ExtraPostPlacementOpt, ExtraTimingOpt, AltSpreadLogic_high, AltSpreadLogic_medium`).",
        "",
        "## 1. Kết quả S4a — MAC-F @ 5,800 ns (172,41 MHz), đủ 8 chiến lược (`physopt = 0`)",
        "",
        "| Lõi | Chu kỳ (ns) | `physopt` | Đạt / Tổng | Tỉ lệ đạt | WNS R2R Min (ns) | Median (ns) | Max (ns) | Std mẫu (ns) | Dải LUT | Dải FF |",
        "|---|---:|:---:|---:|---:|---:|---:|---:|---:|---|---|",
    ]
    if s4a_rows:
        luts = [r["lut"] for r in s4a_rows]
        ffs = [r["ff"] for r in s4a_rows]
        lut_rng = f"{min(luts)}–{max(luts)}" if min(luts) != max(luts) else str(luts[0])
        ff_rng = f"{min(ffs)}–{max(ffs)}" if min(ffs) != max(ffs) else str(ffs[0])
        lines.append(
            f"| MAC-F | 5.800 | 0 | {st_s4a['passed']}/{st_s4a['total']} | {100.0 * st_s4a['pass_rate']:.1f}% | "
            f"{_fmt_float(st_s4a['min'], True)} | {_fmt_float(st_s4a['median'], True)} | "
            f"{_fmt_float(st_s4a['max'], True)} | {_fmt_float(st_s4a['std'], False)} | {lut_rng} | {ff_rng} |"
        )

    # 1.1 Critical paths (TC-11)
    lines.extend(
        [
            "",
            "### 1.1 Đường găng R2R của 8 lượt S4a (TC-11)",
            "",
            "| Place | Route | LUT | FF | WNS R2R (ns) | WHS R2R (ns) | Levels | Datapath (ns) | Pass | Đường găng R2R (`start -> end`) |",
            "|---|---|---:|---:|---:|---:|---:|---:|:---:|---|",
        ]
    )
    for r in s4a_rows:
        lines.append(
            f"| {r['place_dir']} | {r['route_dir']} | {r['lut']} | {r['ff']} | {r['wns_r2r']:+.3f} | "
            f"{r['whs_r2r']:+.3f} | {r['r2r_levels']} | {r['r2r_datapath_ns']:.3f} | "
            f"{'PASS' if r['pass_r2r'] else 'FAIL'} | `{r['r2r_start']}` → `{r['r2r_end']}` |"
        )

    pair_counts = Counter((r["r2r_start"], r["r2r_end"]) for r in s4a_rows if r.get("r2r_start") and r.get("r2r_end"))
    repeated = [(pair, cnt) for pair, cnt in pair_counts.most_common() if cnt >= 2]
    lines.append("")
    if repeated:
        rep_txt = "; ".join(f"`{sp}` → `{ep}` ({cnt} lần)" for (sp, ep), cnt in repeated)
        lines.append(f"- **Cặp `start → end` xuất hiện ≥ 2 lần:** {rep_txt}.")
    else:
        lines.append("- **Cặp `start → end` xuất hiện ≥ 2 lần:** không có (cả 8 lượt cho cặp điểm đầu–cuối khác nhau).")

    # Section 2: S4b & S4c
    lines.extend(["", "## 2. Khảo sát dư địa S4b (tham khảo) và S4c (nếu kích hoạt)", ""])
    top3_s4b = meta.get("s4b_top3") or []
    if top3_s4b:
        lines.append(
            "- **Top 3 chiến lược tốt nhất từ S4a (chọn theo WNS R2R):** "
            + ", ".join(f"`{p}/{rt}`" for p, rt in top3_s4b)
            + "."
        )

    p56_pass = 0
    p54_pass = 0
    if s4b_rows:
        lines.extend(
            [
                "",
                "| Chu kỳ S4b (ns) | Fmax tương ứng (MHz) | Đạt / Tổng | WNS R2R Min (ns) | Median (ns) | Max (ns) | Std mẫu (ns) |",
                "|---:|---:|---:|---:|---:|---:|---:|",
            ]
        )
        for p in S4B_PERIODS:
            p_str = f"{p:.3f}"
            sub = [r for r in s4b_rows if r["period_ns"] == p_str]
            st = compute_wns_stats(sub)
            if p_str == "5.600":
                p56_pass = st["passed"]
            elif p_str == "5.400":
                p54_pass = st["passed"]
            lines.append(
                f"| {p_str} | {1000.0 / p:.2f} | {st['passed']}/{st['total']} | "
                f"{_fmt_float(st['min'], True)} | {_fmt_float(st['median'], True)} | "
                f"{_fmt_float(st['max'], True)} | {_fmt_float(st['std'], False)} |"
            )

        lines.append("")
        if p54_pass >= 1:
            lines.append(
                "- **Nhận xét S4b (chỉ tham khảo, không dùng công bố):** tại `5,400 ns` (`185,19 MHz`) vẫn còn "
                f"{p54_pass}/3 lượt đạt → **chưa phải trần** đo được."
            )
        elif p56_pass >= 1:
            lines.append(
                "- **Nhận xét S4b (chỉ tham khảo, không dùng công bố):** `5,600 ns` (`178,57 MHz`) đạt "
                f"{p56_pass}/3 lượt, `5,400 ns` (`185,19 MHz`) đạt 0/3 → **trần quan sát nằm giữa 5,600 ns và 5,400 ns**."
            )
        elif st_s4a["passed"] >= 1:
            lines.append(
                "- **Nhận xét S4b (chỉ tham khảo, không dùng công bố):** cả `5,600 ns` và `5,400 ns` đều đạt 0/3 lượt → "
                "**trần quan sát nằm giữa 5,800 ns và 5,600 ns**."
            )

    if s4c_rows:
        st_s4c = compute_wns_stats(s4c_rows)
        lines.extend(
            [
                "",
                f"- **S4c (`MAC-F @ 6,000 ns`, 8 chiến lược, `po0`):** đạt **{st_s4c['passed']}/{st_s4c['total']}** "
                f"(WNS R2R min `{_fmt_float(st_s4c['min'], True)}`, median `{_fmt_float(st_s4c['median'], True)}`, "
                f"max `{_fmt_float(st_s4c['max'], True)}`, std `{_fmt_float(st_s4c['std'], False)}` ns).",
            ]
        )
    else:
        lines.append(
            f"- **S4c (`6,000 ns`):** không chạy (S4a đạt `{st_s4a['passed']}/8 ≥ 6/8` theo §11.2)."
        )

    # Section 3: Detailed table
    lines.extend(
        [
            "",
            "## 3. Bảng kết quả chi tiết toàn bộ các lượt chạy S4",
            "",
            "| Nhóm | Lõi | Chu kỳ (ns) | Place | Route | `po` | LUT | FF | WNS toàn TK | WNS R2R | WHS R2R | Levels | Datapath (ns) | Pass R2R | Đường găng R2R (`start -> end`) |",
            "|---|---|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---:|:---:|---|",
        ]
    )
    for r in rows:
        lines.append(
            f"| {r['group']} | {r['variant'].upper()} | {r['period_ns']} | {r['place_dir']} | {r['route_dir']} | "
            f"{r['physopt']} | {r['lut']} | {r['ff']} | {r['wns_all']:+.3f} | {r['wns_r2r']:+.3f} | "
            f"{r['whs_r2r']:+.3f} | {r['r2r_levels']} | {r['r2r_datapath_ns']:.3f} | "
            f"{'PASS' if r['pass_r2r'] else 'FAIL'} | `{r['r2r_start']}` → `{r['r2r_end']}` |"
        )

    # Section 4: Test cases
    lines.extend(
        [
            "",
            "## 4. Kết quả kiểm tra Test Cases (TC-01, TC-03..TC-11)",
            "",
            "| ID | Kiểm tra | Trạng thái | Chi tiết |",
            "|---|---|:---:|---|",
        ]
    )
    for tc in tcs:
        st = "PASS" if tc["pass"] else "FAIL"
        lines.append(f"| {tc['id']} | {tc['name']} | **{st}** | {tc['detail']} |")

    # Section 5: Publication rules §11.4
    lines.extend(["", "## 5. Đề xuất công bố theo quy tắc §11.4", ""])
    k = st_s4a["passed"]
    if k == 8:
        lines.append(
            f'- **Công bố chính thức:** `"Fmax,R2R ≥ 172,4 MHz (5,8 ns), đạt ở 8/8 chiến lược đặt với luồng chuẩn '
            f'(không phys_opt), WNS R2R {st_s4a["min"]:+.3f} … {st_s4a["max"]:+.3f} ns (trung vị {st_s4a["median"]:+.3f} ns, '
            f'độ lệch chuẩn mẫu {st_s4a["std"]:.3f} ns)."` **Đây là Fmax chính thức.**'
        )
    elif k >= 6:
        lines.append(
            f'- **Công bố chính thức:** `"Fmax,R2R ≥ 172,4 MHz (5,8 ns), đạt ở {k}/8 chiến lược đặt '
            f'(WNS R2R {st_s4a["min"]:+.3f} … {st_s4a["max"]:+.3f} ns); mức đảm bảo cho mọi chiến lược là 153,8 MHz (S1 16/16)."`'
        )
    else:
        st_s4c = compute_wns_stats(s4c_rows)
        if st_s4c["total"] == 8 and st_s4c["passed"] >= 6:
            lines.append(
                f'- **Không công bố 172,4 MHz là chính thức** (S4a chỉ đạt {k}/8). '
                f'Fmax chính thức hạ về **166,7 MHz (6,0 ns)** (S4c đạt {st_s4c["passed"]}/8; 172,4 MHz chỉ đạt với một số chiến lược).'
            )
        else:
            lines.append(
                f'- **Không công bố 172,4 MHz là chính thức** (S4a đạt {k}/8, S4c đạt {st_s4c["passed"]}/{st_s4c["total"]}). '
                f'Fmax chính thức giữ ở **153,8 MHz (6,5 ns, S1 đạt 16/16)**.'
            )

    if s4b_rows:
        if p54_pass >= 1:
            lines.append("- **Ghi chú S4b:** `chưa phải trần` (vẫn đạt ở 5,400 ns; S4b chỉ dùng tham khảo, không dùng công bố).")
        elif p56_pass >= 1:
            lines.append("- **Ghi chú S4b:** `trần quan sát nằm giữa 5,600 ns (178,57 MHz) và 5,400 ns (185,19 MHz)` (chỉ tham khảo).")
        else:
            lines.append("- **Ghi chú S4b:** `trần quan sát nằm giữa 5,800 ns (172,41 MHz) và 5,600 ns (178,57 MHz)` (chỉ tham khảo).")

    lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def _load_or_init_meta(meta_path: Path) -> dict:
    if meta_path.is_file():
        data = json.loads(meta_path.read_text(encoding="utf-8"))
        data.setdefault("group_jobs", {})
        data.setdefault("s2_top3", [])
        data.setdefault("s3_period_ns", None)
        data.setdefault("s4b_top3", [])
        data.setdefault("s4c_triggered", False)
        data.setdefault("m2_points", [])
        data.setdefault("m3_period_ns", None)
        data.setdefault("f3_triggered", False)
        data.setdefault("f3_reason", "")
        data.setdefault("g1_extended", False)
        data.setdefault("g1_p_star_ns", None)
        data.setdefault("g1_non_monotonic", False)
        data.setdefault("g2_periods_ns", [])
        data.setdefault("g2_reason", "")
        return data
    return {
        "group_jobs": {},
        "s2_top3": [],
        "s3_period_ns": None,
        "s4b_top3": [],
        "s4c_triggered": False,
        "m2_points": [],
        "m3_period_ns": None,
        "f3_triggered": False,
        "f3_reason": "",
        "g1_extended": False,
        "g1_p_star_ns": None,
        "g1_non_monotonic": False,
        "g2_periods_ns": [],
        "g2_reason": "",
    }


def _run_points(
    points: list[SweepPoint],
    out_root: Path,
    vivado_bin: Path,
    src_idx_sha: str,
    jobs: int,
    force: bool,
) -> list[dict]:
    records: list[dict] = []
    if not points:
        return records
    if jobs <= 1:
        for p in points:
            records.append(run_vivado_point(p, out_root, vivado_bin, src_idx_sha, jobs, force=force))
    else:
        with ThreadPoolExecutor(max_workers=jobs) as pool:
            futs = {
                pool.submit(run_vivado_point, p, out_root, vivado_bin, src_idx_sha, jobs, force): p
                for p in points
            }
            for fut in as_completed(futs):
                records.append(fut.result())
    return records


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--groups",
        nargs="+",
        default=["S0", "S1", "S2", "S3"],
        choices=[
            "S0", "S1", "S2", "S3", "S4a", "S4b", "S4c",
            "TC01", "M0", "M1", "M2", "M3", "C1",
            "F0", "F1", "F2", "F3", "F4", "F5",
            "G0", "G1", "G2", "G3",
            "P0",
        ],
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=REPO_ROOT / "results" / f"pnr_sweep_{datetime.now().strftime('%Y%m%d')}",
    )
    parser.add_argument("--vivado", type=Path, default=DEFAULT_VIVADO)
    parser.add_argument("--jobs", type=int, default=1)
    parser.add_argument("--m3-period", type=float, default=None)
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--summarize-only", action="store_true")
    args = parser.parse_args()

    out_root = args.out_dir.resolve()
    out_root.mkdir(parents=True, exist_ok=True)
    vivado_bin = args.vivado.resolve(strict=True)

    meta_path = out_root / "sweep_meta.json"
    meta = _load_or_init_meta(meta_path)
    p_groups = {"P0"}
    g_groups = {"G0", "G1", "G2", "G3"}
    mo_groups = {"TC01", "M0", "M1", "M2", "M3", "C1", "F0", "F1", "F2", "F3", "F4", "F5", "G0", "G1", "G2", "G3", "P0"}
    f_groups = {"F0", "F1", "F2", "F3", "F4", "F5"}
    existing_execs = collect_execution_records(out_root) if (out_root.is_dir() and args.summarize_only) else []
    is_mo_mode = (
        any(g in mo_groups for g in args.groups)
        or (args.summarize_only and any(k in mo_groups for k in meta.get("group_jobs", {})))
        or (args.summarize_only and any(rec.get("group", "") in mo_groups for rec in existing_execs))
    )
    is_g_mode = (
        any(g in g_groups for g in args.groups)
        or (args.summarize_only and any(k in g_groups for k in meta.get("group_jobs", {})))
        or (args.summarize_only and any(rec.get("group", "") in g_groups for rec in existing_execs))
    )
    is_p_mode = (
        any(g in p_groups for g in args.groups)
        or (args.summarize_only and any(k in p_groups for k in meta.get("group_jobs", {})))
        or (args.summarize_only and any(rec.get("group", "") in p_groups for rec in existing_execs))
    )
    is_f_mode = (
        any(g in f_groups for g in args.groups)
        or (args.summarize_only and any(k in f_groups for k in meta.get("group_jobs", {})))
        or (args.summarize_only and any(rec.get("group", "") in f_groups for rec in existing_execs))
    )

    src_record = compute_source_hashes(include_mo=is_mo_mode)
    src_sha_file = out_root / "source_sha256.json"
    if src_sha_file.is_file() and not args.force:
        existing_src = json.loads(src_sha_file.read_text(encoding="utf-8"))
        ok, errs = verify_source_freeze(existing_src)
        if not ok:
            raise RuntimeError(f"TC-01 pre-run check failed vs existing source_sha256.json: {errs}")
        src_record = existing_src
    else:
        if src_record["publish_mismatches"]:
            raise RuntimeError(
                f"TC-01 failed: live RTL differs from .github-publish-Project: {src_record['publish_mismatches']}"
            )
        write_json(src_sha_file, src_record)
    src_idx_sha = sha256_file(src_sha_file)

    s0_points = build_s0_points()
    s1_points = build_s1_points()
    s2_points: list[SweepPoint] = []
    s3_points: list[SweepPoint] = []

    s4a_points = build_s4a_points()
    s4b_points: list[SweepPoint] = []
    s4c_points: list[SweepPoint] = []

    tc01_points = build_tc01_points()
    p0_points = build_p0_points()
    m0_points = build_m0_points()
    m1_points = build_m1_points()
    c1_points = build_c1_points()
    f0_points = build_f0_points()
    f1_points = build_f1_points()
    f2_points = build_f2_points()
    f3_points = build_f3_points()
    f4_points = build_f4_points()
    f5_points = build_f5_points()
    g0_points = build_g0_points()
    g1_points = build_g1_points()
    g1_ext_points = build_g1_ext_points()
    g2_points: list[SweepPoint] = []
    g3_points = build_g3_points()
    m2_points: list[SweepPoint] = []
    m3_points: list[SweepPoint] = []

    if not args.summarize_only:
        if "S0" in args.groups:
            meta["group_jobs"]["S0"] = args.jobs
            _run_points(s0_points, out_root, vivado_bin, src_idx_sha, args.jobs, args.force)
            s0_rows = [r for p in s0_points if (r := collect_run_row(p, out_root)) is not None]
            by_id = {r["run_id"]: r for r in s0_rows}
            f_s0 = by_id.get("f_6p500_A_Default_Default_po0")
            nf_s0 = by_id.get("nf_7p400_A_Default_Default_po0")
            f_ref, nf_ref = S0_REFS["f"], S0_REFS["nf"]
            f_ok = (
                f_s0 is not None
                and f_s0["lut"] == f_ref["lut"]
                and f_s0["ff"] == f_ref["ff"]
                and abs(f_s0["wns_r2r"] - f_ref["wns_r2r"]) <= f_ref["tol"]
            )
            nf_ok = (
                nf_s0 is not None
                and nf_s0["lut"] == nf_ref["lut"]
                and nf_s0["ff"] == nf_ref["ff"]
                and abs(nf_s0["wns_r2r"] - nf_ref["wns_r2r"]) <= nf_ref["tol"]
            )
            print(f"[TC-02 CHECK] F={f_ok} NF={nf_ok}", flush=True)
            if not (f_ok and nf_ok):
                write_json(meta_path, meta)
                print("STOPPING: TC-02 failed on S0 baseline!", file=sys.stderr)
                return 2

        if "S1" in args.groups:
            meta["group_jobs"]["S1"] = args.jobs
            _run_points(s1_points, out_root, vivado_bin, src_idx_sha, args.jobs, args.force)

        if "S2" in args.groups:
            meta["group_jobs"]["S2"] = args.jobs
            s1_rows_done = [r for p in s1_points if (r := collect_run_row(p, out_root)) is not None]
            top3 = select_s2_top3(s1_rows_done)
            meta["s2_top3"] = [list(item) for item in top3]
            print(f"[S2 SELECTION] Top 3 from S1 f 6.500 po1: {top3}", flush=True)
            s2_points = build_s2_points(top3)
            _run_points(s2_points, out_root, vivado_bin, src_idx_sha, args.jobs, args.force)

        if "S3" in args.groups:
            meta["group_jobs"]["S3"] = args.jobs
            if not meta.get("s2_top3"):
                s1_rows_done = [r for p in s1_points if (r := collect_run_row(p, out_root)) is not None]
                meta["s2_top3"] = [list(item) for item in select_s2_top3(s1_rows_done)]
            top3 = [(a, b) for a, b in meta["s2_top3"]]
            s2_candidates = build_s2_points(top3)
            s2_rows_done = [r for p in s2_candidates if (r := collect_run_row(p, out_root)) is not None]
            s3_period = select_s3_period(s2_rows_done, top3)
            meta["s3_period_ns"] = s3_period
            if s3_period is None:
                print("[S3 NOTE] No S2 period passed R2R; skipping S3 runs.", flush=True)
            else:
                print(f"[S3 SELECTION] Smallest passed S2 period: {s3_period:.3f} ns", flush=True)
                s3_points = build_s3_points(top3, s3_period)
                _run_points(s3_points, out_root, vivado_bin, src_idx_sha, args.jobs, args.force)

        if "S4a" in args.groups:
            meta["group_jobs"]["S4a"] = args.jobs
            _run_points(s4a_points, out_root, vivado_bin, src_idx_sha, args.jobs, args.force)
            s4a_rows = [r for p in s4a_points if (r := collect_run_row(p, out_root)) is not None]
            tc09_ok, tc09_msg = check_tc09_repro(s4a_rows)
            print(f"[TC-09 CHECK] pass={tc09_ok} | {tc09_msg}", flush=True)
            if not tc09_ok:
                write_json(meta_path, meta)
                print("STOPPING: TC-09 failed on S4a vs S3 reference!", file=sys.stderr)
                return 2

        if "S4b" in args.groups:
            meta["group_jobs"]["S4b"] = args.jobs
            s4a_rows_done = [r for p in s4a_points if (r := collect_run_row(p, out_root)) is not None]
            top3_s4b = select_s4b_top3(s4a_rows_done)
            meta["s4b_top3"] = [list(item) for item in top3_s4b]
            print(f"[S4b SELECTION] Top 3 from S4a: {top3_s4b}", flush=True)
            s4b_points = build_s4b_points(top3_s4b)
            _run_points(s4b_points, out_root, vivado_bin, src_idx_sha, args.jobs, args.force)

        if "S4c" in args.groups:
            s4a_rows_done = [r for p in s4a_points if (r := collect_run_row(p, out_root)) is not None]
            s4a_passed = sum(1 for r in s4a_rows_done if bool(r["pass_r2r"]))
            if s4a_passed < 6:
                meta["group_jobs"]["S4c"] = args.jobs
                meta["s4c_triggered"] = True
                print(f"[S4c TRIGGER] S4a achieved {s4a_passed}/8 (< 6/8); running S4c @ 6.000 ns.", flush=True)
                s4c_points = build_s4c_points()
                _run_points(s4c_points, out_root, vivado_bin, src_idx_sha, args.jobs, args.force)
            else:
                meta["s4c_triggered"] = False
                print(f"[S4c SKIP] S4a achieved {s4a_passed}/8 (>= 6/8); skipping S4c per §11.2.", flush=True)

        if "TC01" in args.groups:
            meta["group_jobs"]["TC01"] = args.jobs
            _run_points(tc01_points, out_root, vivado_bin, src_idx_sha, args.jobs, args.force)
            tc01_row = collect_run_row(tc01_points[0], out_root)
            tc01_ok, tc01_msg = verify_mo_tc01_row(tc01_row)
            print(f"[PLAN3 TC-01 CHECK] pass={tc01_ok} | {tc01_msg}", flush=True)
            if not tc01_ok:
                write_json(meta_path, meta)
                print("STOPPING: Plan 3 TC-01 failed on f 6.500 baseline!", file=sys.stderr)
                return 2

        if "C1" in args.groups:
            meta["group_jobs"]["C1"] = args.jobs
            _run_points(c1_points, out_root, vivado_bin, src_idx_sha, args.jobs, args.force)

        if "P0" in args.groups:
            meta["group_jobs"]["P0"] = args.jobs
            _run_points(p0_points, out_root, vivado_bin, src_idx_sha, args.jobs, args.force)
            p0_row = collect_run_row(p0_points[0], out_root)
            p0_ok, p0_msg = verify_plan7_p0_row(p0_row)
            print(f"[PLAN7 P0/TC-P0 CHECK] pass={p0_ok} | {p0_msg}", flush=True)
            if not p0_ok:
                write_json(meta_path, meta)
                print("STOPPING: Plan 7 TC-P0 failed on P0 f 10.000 baseline!", file=sys.stderr)
                return 2

        if "F0" in args.groups:
            meta["group_jobs"]["F0"] = args.jobs
            _run_points(f0_points, out_root, vivado_bin, src_idx_sha, args.jobs, args.force)
            f0_row = collect_run_row(f0_points[0], out_root)
            f0_ok, f0_msg = verify_mo_tc01_row(f0_row)
            print(f"[PLAN6 F0/TC-D CHECK] pass={f0_ok} | {f0_msg}", flush=True)
            if not f0_ok:
                write_json(meta_path, meta)
                print("STOPPING: Plan 6 TC-D failed on F0 f 6.500 baseline!", file=sys.stderr)
                return 2

        if "F1" in args.groups:
            meta["group_jobs"]["F1"] = args.jobs
            _run_points(f1_points, out_root, vivado_bin, src_idx_sha, args.jobs, args.force)

        if "F2" in args.groups:
            meta["group_jobs"]["F2"] = args.jobs
            _run_points(f2_points, out_root, vivado_bin, src_idx_sha, args.jobs, args.force)

        if "F3" in args.groups:
            f2_rows_done = [r for p in f2_points if (r := collect_run_row(p, out_root)) is not None]
            f2_passed = sum(1 for r in f2_rows_done if bool(r["pass_r2r"]))
            if len(f2_rows_done) < len(f2_points) or f2_passed < len(f2_points):
                meta["group_jobs"]["F3"] = args.jobs
                meta["f3_triggered"] = True
                reason = f"F2 passed {f2_passed}/{len(f2_points)} (< 8/8); running F3 @ 5.400 ns."
                meta["f3_reason"] = reason
                print(f"[F3 TRIGGER] {reason}", flush=True)
                _run_points(f3_points, out_root, vivado_bin, src_idx_sha, args.jobs, args.force)
            else:
                meta["f3_triggered"] = False
                reason = f"F2 passed {f2_passed}/{len(f2_points)} (8/8); skipping F3 per Plan 6 §5."
                meta["f3_reason"] = reason
                print(f"[F3 SKIP] {reason}", flush=True)

        if "F4" in args.groups:
            meta["group_jobs"]["F4"] = args.jobs
            _run_points(f4_points, out_root, vivado_bin, src_idx_sha, args.jobs, args.force)

        if "F5" in args.groups:
            meta["group_jobs"]["F5"] = args.jobs
            _run_points(f5_points, out_root, vivado_bin, src_idx_sha, args.jobs, args.force)

        if "G0" in args.groups:
            meta["group_jobs"]["G0"] = args.jobs
            _run_points(g0_points, out_root, vivado_bin, src_idx_sha, args.jobs, args.force)
            g0_row = collect_run_row(g0_points[0], out_root)
            g0_ok, g0_msg = verify_plan10_g0_row(g0_row)
            print(f"[PLAN10 G0/M1-A CHECK] pass={g0_ok} | {g0_msg}", flush=True)
            if not g0_ok:
                write_json(meta_path, meta)
                print("STOPPING: Plan 10 M1-A failed on G0 mo4 5.000 Default/Explore signoff check!", file=sys.stderr)
                return 2

        if "G1" in args.groups:
            meta["group_jobs"]["G1"] = args.jobs
            _run_points(g1_points, out_root, vivado_bin, src_idx_sha, args.jobs, args.force)
            g1_rows = [r for p in g1_points if (r := collect_run_row(p, out_root)) is not None]
            p_star, non_mono, g1_reason = select_g1_p_star(g1_rows)
            if p_star is None:
                print(f"[G1 FALLBACK] No passing period up to 7.6 ns ({g1_reason}); running G1_EXT 7.8..10.0 ns.", flush=True)
                meta["g1_extended"] = True
                _run_points(g1_ext_points, out_root, vivado_bin, src_idx_sha, args.jobs, args.force)
                g1_rows = [r for p in [*g1_points, *g1_ext_points] if (r := collect_run_row(p, out_root)) is not None]
                p_star, non_mono, g1_reason = select_g1_p_star(g1_rows)
            meta["g1_p_star_ns"] = p_star
            meta["g1_non_monotonic"] = non_mono
            meta["g2_reason"] = g1_reason
            print(f"[G1 SELECTION] {g1_reason}", flush=True)
            inter_rows = [
                r
                for p in [*g0_points, *g1_points, *(g1_ext_points if meta.get("g1_extended") else [])]
                if (r := collect_run_row(p, out_root)) is not None
            ]
            write_summary_csv(out_root / "summary.csv", inter_rows)

        if "G2" in args.groups:
            meta["group_jobs"]["G2"] = args.jobs
            summary_csv = out_root / "summary.csv"
            if summary_csv.is_file():
                g1_cands = load_summary_csv(summary_csv)
            else:
                g1_cands = [r for p in [*g1_points, *g1_ext_points] if (r := collect_run_row(p, out_root)) is not None]
            p_star, non_mono, g2_reason = select_g1_p_star(g1_cands)
            meta["g1_p_star_ns"] = p_star
            meta["g1_non_monotonic"] = non_mono
            meta["g2_reason"] = g2_reason
            if p_star is None:
                write_json(meta_path, meta)
                raise RuntimeError(f"No passing G1 period found for mo4 whole-design; cannot run G2 ({g2_reason})")
            meta["g2_periods_ns"] = [round(p_star, 3), round(p_star + 0.2, 3)]
            print(f"[G2 SELECTION] {g2_reason} -> G2 periods={meta['g2_periods_ns']}", flush=True)
            g2_points = build_g2_points(p_star)
            _run_points(g2_points, out_root, vivado_bin, src_idx_sha, args.jobs, args.force)

        if "G3" in args.groups:
            meta["group_jobs"]["G3"] = args.jobs
            _run_points(g3_points, out_root, vivado_bin, src_idx_sha, args.jobs, args.force)

        if "M0" in args.groups:
            meta["group_jobs"]["M0"] = args.jobs
            _run_points(m0_points, out_root, vivado_bin, src_idx_sha, args.jobs, args.force)

        if "M1" in args.groups:
            meta["group_jobs"]["M1"] = args.jobs
            _run_points(m1_points, out_root, vivado_bin, src_idx_sha, args.jobs, args.force)

        if "M2" in args.groups:
            meta["group_jobs"]["M2"] = args.jobs
            m1_rows_done = [r for p in m1_points if (r := collect_run_row(p, out_root)) is not None]
            m1_by_v = {r["variant"]: r for r in m1_rows_done}
            missing_m1 = [v for v in MO_VARIANTS if v not in m1_by_v]
            if missing_m1:
                write_json(meta_path, meta)
                raise RuntimeError(f"M2 requires completed M1 rows; missing {missing_m1}")

            m2_specs: list[tuple[str, float]] = list(
                tuple(item) for item in meta.get("m2_points", [])
            )
            stage_a: list[SweepPoint] = []
            passed_m1: list[str] = []
            for v in MO_VARIANTS:
                if bool(m1_by_v[v]["pass_r2r"]):
                    passed_m1.append(v)
                    stage_a.append(SweepPoint("M2", v, 5.800, "A", "Default", "Default", 0))
                    if [v, 5.800] not in [list(x) for x in m2_specs]:
                        m2_specs.append((v, 5.800))
                else:
                    for p_slow in M2_SLOW_PERIODS:
                        stage_a.append(SweepPoint("M2", v, p_slow, "A", "Default", "Default", 0))
                        if [v, p_slow] not in [list(x) for x in m2_specs]:
                            m2_specs.append((v, p_slow))
            _run_points(stage_a, out_root, vivado_bin, src_idx_sha, args.jobs, args.force)

            stage_b: list[SweepPoint] = []
            passed_5p8: list[str] = []
            for v in passed_m1:
                r_5p8 = collect_run_row(SweepPoint("M2", v, 5.800, "A", "Default", "Default", 0), out_root)
                if r_5p8 and bool(r_5p8["pass_r2r"]):
                    passed_5p8.append(v)
                    for p_fast in M2_FAST_PERIODS:
                        stage_b.append(SweepPoint("M2", v, p_fast, "A", "Default", "Default", 0))
                        if [v, p_fast] not in [list(x) for x in m2_specs]:
                            m2_specs.append((v, p_fast))
                else:
                    for p_mid in M2_MID_PERIODS:
                        stage_b.append(SweepPoint("M2", v, p_mid, "A", "Default", "Default", 0))
                        if [v, p_mid] not in [list(x) for x in m2_specs]:
                            m2_specs.append((v, p_mid))
            _run_points(stage_b, out_root, vivado_bin, src_idx_sha, args.jobs, args.force)

            stage_c: list[SweepPoint] = []
            for v in passed_5p8:
                r_5p4 = collect_run_row(SweepPoint("M2", v, 5.400, "A", "Default", "Default", 0), out_root)
                r_5p0 = collect_run_row(SweepPoint("M2", v, 5.000, "A", "Default", "Default", 0), out_root)
                if r_5p4 and not bool(r_5p4["pass_r2r"]):
                    stage_c.append(SweepPoint("M2", v, 5.600, "A", "Default", "Default", 0))
                    if [v, 5.600] not in [list(x) for x in m2_specs]:
                        m2_specs.append((v, 5.600))
                elif r_5p4 and bool(r_5p4["pass_r2r"]) and r_5p0 and not bool(r_5p0["pass_r2r"]):
                    stage_c.append(SweepPoint("M2", v, 5.200, "A", "Default", "Default", 0))
                    if [v, 5.200] not in [list(x) for x in m2_specs]:
                        m2_specs.append((v, 5.200))
            _run_points(stage_c, out_root, vivado_bin, src_idx_sha, args.jobs, args.force)

            meta["m2_points"] = [[v, float(p)] for v, p in m2_specs]
            m2_points = [SweepPoint("M2", v, float(p), "A", "Default", "Default", 0) for v, p in m2_specs]

        if "M3" in args.groups:
            meta["group_jobs"]["M3"] = args.jobs
            if not m2_points and meta.get("m2_points"):
                m2_points = [
                    SweepPoint("M2", v, float(p), "A", "Default", "Default", 0)
                    for v, p in meta["m2_points"]
                ]
            m12_rows = [
                r
                for p in [*m1_points, *m2_points]
                if (r := collect_run_row(p, out_root)) is not None
            ]
            m3_period = select_m3_period(m12_rows, override=args.m3_period)
            meta["m3_period_ns"] = m3_period
            if m3_period is None:
                write_json(meta_path, meta)
                raise RuntimeError("No passing M1/M2 period found for mo4; cannot run M3")
            print(f"[M3 SELECTION] mo4 target period: {m3_period:.3f} ns ({1000.0 / m3_period:.2f} MHz)", flush=True)
            m3_points = build_m3_points(m3_period)
            _run_points(m3_points, out_root, vivado_bin, src_idx_sha, args.jobs, args.force)

        write_json(meta_path, meta)

    exec_records_pre = collect_execution_records(out_root)
    is_s4_mode = (
        any(g.startswith("S4") for g in args.groups)
        or (args.summarize_only and any(k.startswith("S4") for k in meta.get("group_jobs", {})))
        or (args.summarize_only and any(rec.get("group", "").startswith("S4") for rec in exec_records_pre))
    )

    if is_p_mode and not is_f_mode:
        write_json(meta_path, meta)
        canonical_points = [*p0_points]
    elif is_g_mode:
        if not g2_points and meta.get("g2_periods_ns"):
            g2_points = build_g2_points(float(meta["g2_periods_ns"][0]))
        write_json(meta_path, meta)
        raw_g_points = [
            *g0_points,
            *g1_points,
            *(g1_ext_points if meta.get("g1_extended") else []),
            *g2_points,
            *g3_points,
        ]
        seen_g: set[str] = set()
        canonical_points = []
        for p in raw_g_points:
            if p.run_id not in seen_g:
                canonical_points.append(p)
                seen_g.add(p.run_id)
    elif is_f_mode:
        write_json(meta_path, meta)
        canonical_points = [
            *f0_points,
            *f1_points,
            *f2_points,
            *(f3_points if meta.get("f3_triggered") else []),
            *f4_points,
            *f5_points,
        ]
    elif is_mo_mode:
        if not m2_points and meta.get("m2_points"):
            m2_points = [
                SweepPoint("M2", v, float(p), "A", "Default", "Default", 0)
                for v, p in meta["m2_points"]
            ]
        if meta.get("m3_period_ns") is not None and not m3_points:
            m3_points = build_m3_points(float(meta["m3_period_ns"]))
        write_json(meta_path, meta)
        raw_mo_points = [*tc01_points, *m0_points, *m1_points, *m2_points, *m3_points, *c1_points, *f1_points]
        seen_mo: set[str] = set()
        canonical_points = []
        for p in raw_mo_points:
            if p.run_id not in seen_mo:
                canonical_points.append(p)
                seen_mo.add(p.run_id)
    elif is_s4_mode:
        if not meta.get("s4b_top3"):
            s4a_rows_avail = [r for p in s4a_points if (r := collect_run_row(p, out_root)) is not None]
            if len(s4a_rows_avail) >= 3:
                meta["s4b_top3"] = [list(item) for item in select_s4b_top3(s4a_rows_avail)]
        top3_s4b_pairs = [(a, b) for a, b in meta.get("s4b_top3", [])]
        if top3_s4b_pairs and not s4b_points:
            s4b_points = build_s4b_points(top3_s4b_pairs)
        if meta.get("s4c_triggered") and not s4c_points:
            s4c_points = build_s4c_points()

        write_json(meta_path, meta)
        canonical_points: list[SweepPoint] = [*s4a_points, *s4b_points, *s4c_points]
    else:
        # Assemble canonical list of points from static + meta + execution.json
        if not meta.get("s2_top3"):
            s1_rows_avail = [r for p in s1_points if (r := collect_run_row(p, out_root)) is not None]
            if len([r for r in s1_rows_avail if r["variant"] == "f" and r["physopt"] == 1]) >= 3:
                meta["s2_top3"] = [list(item) for item in select_s2_top3(s1_rows_avail)]

        top3_pairs = [(a, b) for a, b in meta.get("s2_top3", [])]
        if top3_pairs and not s2_points:
            s2_points = build_s2_points(top3_pairs)
        if meta.get("s3_period_ns") is None and s2_points:
            s2_rows_avail = [r for p in s2_points if (r := collect_run_row(p, out_root)) is not None]
            if s2_rows_avail:
                meta["s3_period_ns"] = select_s3_period(s2_rows_avail, top3_pairs)
        if top3_pairs and meta.get("s3_period_ns") is not None and not s3_points:
            s3_points = build_s3_points(top3_pairs, float(meta["s3_period_ns"]))

        write_json(meta_path, meta)
        canonical_points = [*s0_points, *s1_points, *s2_points, *s3_points]

    seen_ids = {p.run_id for p in canonical_points}
    for rec in exec_records_pre:
        rid = rec["run_id"]
        if rid not in seen_ids:
            canonical_points.append(
                SweepPoint(
                    rec["group"],
                    rec["variant"],
                    float(rec["period_ns"]),
                    rec["io_mode"],
                    rec["place_dir"],
                    rec["route_dir"],
                    int(rec["physopt"]),
                )
            )
            seen_ids.add(rid)

    rows: list[dict] = []
    for p in canonical_points:
        r = collect_run_row(p, out_root)
        if r is not None:
            rows.append(r)

    enrich_physopt_logs(rows, out_root)
    write_summary_csv(out_root / "summary.csv", rows)

    exec_records = collect_execution_records(out_root)
    manifest = build_manifest(out_root, src_idx_sha)
    if is_mo_mode:
        freeze_ok, freeze_errs = verify_source_freeze(src_record)
        bad_execs = [
            rec["run_id"]
            for rec in exec_records
            if rec.get("exit_code") != 0 or not rec.get("completion_marker_found")
        ]
        print(
            f"\n[PLAN 3 SWEEP] rows={len(rows)}, source_freeze={freeze_ok}, failed_exec={bad_execs}",
            flush=True,
        )
        if not freeze_ok:
            print(f"Freeze errors: {freeze_errs}", file=sys.stderr)
        return 0 if (freeze_ok and not bad_execs and len(rows) > 0) else 1
    elif is_s4_mode:
        write_summary_md_s4(out_root / "summary.md", rows, [], out_root, meta)
        tcs = evaluate_test_cases_s4(rows, exec_records, out_root, src_record, manifest, meta)
        write_summary_md_s4(out_root / "summary.md", rows, tcs, out_root, meta)
        tcs = evaluate_test_cases_s4(rows, exec_records, out_root, src_record, manifest, meta)
    else:
        write_summary_md(out_root / "summary.md", rows, [], out_root, meta)
        tcs = evaluate_test_cases(rows, exec_records, out_root, src_record, manifest, meta)
        write_summary_md(out_root / "summary.md", rows, tcs, out_root, meta)
        tcs = evaluate_test_cases(rows, exec_records, out_root, src_record, manifest, meta)

    print("\n=== TEST CASE SUMMARY ===", flush=True)
    all_pass = True
    for tc in tcs:
        st = "PASS" if tc["pass"] else "FAIL"
        if not tc["pass"]:
            all_pass = False
        print(f"{tc['id']} [{st}] {tc['name']}: {tc['detail']}", flush=True)

    return 0 if all_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
