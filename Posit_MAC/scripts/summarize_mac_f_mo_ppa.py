#!/usr/bin/env python3
"""Summarize Plan 3 FPGA PPA, Fmax R2R, M3 stability, power, and throughput for posit_mac_f_mo."""

from __future__ import annotations

import argparse
from collections import Counter
import csv
from datetime import datetime
import json
from pathlib import Path
import re
import statistics
import sys

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from run_fmax_sweep import (  # noqa: E402
    REPO_ROOT,
    build_manifest,
    parse_utilization,
    sha256_file,
    verify_manifest,
)
from run_pnr_sweep import (  # noqa: E402
    S0_REFS,
    compute_wns_stats,
    load_summary_csv,
    parse_clock_and_io_contract,
    verify_mo_tc01_row,
    verify_source_freeze,
)

DEFAULT_T9_SUMMARY = REPO_ROOT / "results" / "mac_f_mo_opt_20261120" / "summary.md"
DEFAULT_FP32_DIR = REPO_ROOT / "results" / "fpga_power_and_fp32"
DEFAULT_PLAN3_CSV = REPO_ROOT / "results" / "mac_f_mo_ppa_20261120" / "comparison.csv"
DEFAULT_REPRO_CSV = REPO_ROOT / "results" / "mac_f_mo_200mhz_1b4_20261121" / "summary.csv"
EXPECTED_LANES = {"mo1": 1, "mo2": 2, "mo4": 4}
MAC_F_10NS_REFS = {"lut": 1221, "ff": 781}

COMPARISON_CSV_FIELDS = [
    "label",
    "lut",
    "ff",
    "dsp",
    "bram",
    "fmax_r2r_mhz",
    "fmax_note",
    "tx_per_cyc_n12",
    "tx_per_cyc_rnd",
    "throughput_n12_mmac_s",
    "throughput_rnd_mmac_s",
    "p_dyn_100mhz_mw",
    "nj_per_mac_n12",
    "nj_per_mac_rnd",
    "lut_ns_per_mac_n12",
    "lut_ns_per_mac_rnd",
    "source_note",
]


def calc_throughput_mmac_s(fmax_mhz: float, tx_per_cycle: float) -> float:
    """Compute independent-stream throughput (M MAC/s) = Fmax (MHz) * tx/cycle."""
    if fmax_mhz <= 0.0 or tx_per_cycle <= 0.0:
        raise ValueError(f"Positive inputs required: fmax_mhz={fmax_mhz}, tx_per_cycle={tx_per_cycle}")
    return fmax_mhz * tx_per_cycle


def calc_energy_nj_per_mac(
    p_dyn_mw: float,
    tx_per_cycle: float,
    meas_freq_mhz: float = 100.0,
) -> float:
    """Compute energy per MAC (nJ/MAC) = P_dyn (mW) / (meas_freq (MHz) * tx/cycle)."""
    if p_dyn_mw < 0.0 or tx_per_cycle <= 0.0 or meas_freq_mhz <= 0.0:
        raise ValueError(
            f"Invalid inputs: p_dyn_mw={p_dyn_mw}, tx_per_cycle={tx_per_cycle}, meas_freq_mhz={meas_freq_mhz}"
        )
    return p_dyn_mw / (meas_freq_mhz * tx_per_cycle)


def calc_lut_ns_per_mac(lut: int | float, fmax_mhz: float, tx_per_cycle: float) -> float:
    """Compute area-time product per MAC (LUT*ns/MAC) = LUT * (1000 / Fmax) / tx/cycle."""
    if lut <= 0 or fmax_mhz <= 0.0 or tx_per_cycle <= 0.0:
        raise ValueError(f"Positive inputs required: lut={lut}, fmax_mhz={fmax_mhz}, tx_per_cycle={tx_per_cycle}")
    return float(lut) * (1000.0 / fmax_mhz) / tx_per_cycle


def parse_power_report(path: Path) -> dict:
    """Parse Vivado vectorless report_power text for Dynamic/Static/Total power in W and mW."""
    txt = path.read_text(encoding="utf-8", errors="replace")

    def grab_float(label: str) -> float:
        m = re.search(rf"\|\s*{re.escape(label)}\s*\|\s*([0-9]+(?:\.[0-9]+)?)\s*\|", txt)
        if not m:
            raise ValueError(f"Field '{label}' not found in power report {path}")
        return float(m.group(1))

    def grab_str(label: str) -> str:
        m = re.search(rf"\|\s*{re.escape(label)}\s*\|\s*([^|\r\n]+?)\s*\|", txt)
        return m.group(1).strip() if m else "unknown"

    dyn_w = grab_float("Dynamic (W)")
    static_w = grab_float("Device Static (W)")
    total_w = grab_float("Total On-Chip Power (W)")
    return {
        "dynamic_w": dyn_w,
        "p_dyn_mw": round(dyn_w * 1000.0, 3),
        "static_w": static_w,
        "total_w": total_w,
        "confidence": grab_str("Confidence Level"),
    }


def parse_hier_utilization(path: Path) -> list[dict]:
    """Parse Vivado `report_utilization -hierarchical` table rows."""
    txt = path.read_text(encoding="utf-8", errors="replace")
    rows: list[dict] = []
    in_table = False
    for raw_ln in txt.splitlines():
        if not raw_ln.startswith("|"):
            if in_table and rows:
                break
            continue
        cols = [c for c in raw_ln.split("|")[1:-1]]
        if len(cols) < 10:
            continue
        first_stripped = cols[0].strip()
        if first_stripped == "Instance":
            in_table = True
            continue
        if not in_table:
            continue
        indent = len(cols[0]) - len(cols[0].lstrip(" "))
        rows.append(
            {
                "instance": first_stripped,
                "indent": indent,
                "module": cols[1].strip(),
                "total_luts": int(cols[2].strip()),
                "logic_luts": int(cols[3].strip()),
                "lutrams": int(cols[4].strip()),
                "srls": int(cols[5].strip()),
                "ffs": int(cols[6].strip()),
                "ramb36": int(cols[7].strip()),
                "ramb18": int(cols[8].strip()),
                "dsp": int(cols[9].strip()),
            }
        )
    if not rows:
        raise ValueError(f"No hierarchical utilization rows parsed from {path}")
    return rows


def count_mul_core_instances(util_hier_path: Path, instances_txt: Path | None = None) -> tuple[int, list[dict]]:
    """Count mul_iter_core* instances from hierarchical utilization report (excluding Vivado self-rows)."""
    hier_rows = parse_hier_utilization(util_hier_path)
    non_self = [r for r in hier_rows if not r["instance"].startswith("(")]
    mod_matched = [r for r in non_self if "mul_iter_core" in r["module"].lower()]
    matched = mod_matched if mod_matched else [
        r for r in non_self if re.search(r"(^|[./])u_core(\b|\[|$)", r["instance"].lower())
    ]

    if instances_txt is not None and instances_txt.is_file():
        inst_lines = [ln.strip() for ln in instances_txt.read_text(encoding="utf-8").splitlines() if ln.strip()]
        if len(inst_lines) != len(matched) and len(matched) == 0:
            # If Vivado flattened/renamed module in table, trust get_cells exact REF_NAME/ORIG_REF_NAME count.
            return len(inst_lines), [{"instance": ln.split("|", 1)[0], "module": ln} for ln in inst_lines]

    return len(matched), matched


def parse_t9_summary(path: Path) -> dict[str, dict[int | str, dict]]:
    """Parse Plan 2 T9 throughput/cycle table from results/mac_f_mo_*/summary.md."""
    txt = path.read_text(encoding="utf-8", errors="replace")
    data: dict[str, dict[int | str, dict]] = {"n12": {}, "rnd": {}}
    row_re = re.compile(
        r"^\|\s*`T9_(n12|rnd)`\s*\|\s*(\d+)\s*\|\s*(\d+)\s*\|\s*(\d+)\s*\|\s*([0-9.]+)\s*\|\s*([0-9.]+)\s*\|\s*\*\*([0-9.]+)×\*\*"
    )
    for ln in txt.splitlines():
        m = row_re.match(ln.strip())
        if not m:
            continue
        mode = m.group(1)
        lanes = int(m.group(2))
        dut_cyc = int(m.group(3))
        ref_cyc = int(m.group(4))
        dut_tp_md = float(m.group(5))
        ref_tp_md = float(m.group(6))
        data[mode][lanes] = {
            "dut_cycles": dut_cyc,
            "ref_cycles": ref_cyc,
            "tx_per_cycle": 100000.0 / dut_cyc,
            "tx_per_cycle_rounded": dut_tp_md,
            "ref_tx_per_cycle": 100000.0 / ref_cyc,
            "ref_tx_per_cycle_rounded": ref_tp_md,
        }
        data[mode]["ref"] = {
            "cycles": ref_cyc,
            "tx_per_cycle": 100000.0 / ref_cyc,
            "tx_per_cycle_rounded": ref_tp_md,
        }
    if len(data["n12"]) < 4 or len(data["rnd"]) < 4:
        raise ValueError(f"Incomplete T9 table in {path}: n12={list(data['n12'])}, rnd={list(data['rnd'])}")
    return data


def _parse_simple_kv_metrics(path: Path) -> dict[str, float]:
    out: dict[str, float] = {}
    for ln in path.read_text(encoding="utf-8", errors="replace").splitlines():
        ln = ln.strip()
        if "=" in ln:
            k, v = ln.split("=", 1)
            out[k.strip()] = float(v.strip())
    return out


def parse_fp32_baselines(fp32_dir: Path) -> dict[str, dict]:
    """Read frozen MAC-F (10 ns) + Xilinx FP32 0-DSP / FMA med / FMA full from results/fpga_power_and_fp32/."""
    mac_f_util = parse_utilization(fp32_dir / "mac_f_util.rpt")
    mac_f_pwr = parse_power_report(fp32_dir / "mac_f_power.rpt")

    fp32_specs = (
        ("fp32_0dsp", "Xilinx FP32 0-DSP", "fp32_nf_nodsp"),
        ("fp32_fma_med", "Xilinx FP32 FMA (med)", "fp32_fma_med"),
        ("fp32_fma_full", "Xilinx FP32 FMA (full)", "fp32_fma_full"),
    )
    baselines: dict[str, dict] = {
        "mac_f": {
            "label": "MAC-F (gốc)",
            **mac_f_util,
            **mac_f_pwr,
        }
    }
    for key, label, prefix in fp32_specs:
        util = parse_utilization(fp32_dir / f"{prefix}_util.rpt")
        pwr = parse_power_report(fp32_dir / f"{prefix}_power.rpt")
        met = _parse_simple_kv_metrics(fp32_dir / f"{prefix}_metrics.txt")
        # Built at 10.000 ns constraint; R2R critical path period = 10.000 - R2R_WNS
        min_period_ns = 10.0 - met["R2R_WNS"]
        fmax_est_mhz = 1000.0 / min_period_ns
        baselines[key] = {
            "label": label,
            **util,
            **pwr,
            "r2r_wns_10ns": met["R2R_WNS"],
            "all_wns_10ns": met["ALL_WNS"],
            "fmax_r2r_mhz": fmax_est_mhz,
            "tx_per_cycle": 1.0,  # II=1 fully pipelined on independent stream
        }
    return baselines


def _collect_all_rows_with_group(out_root: Path) -> list[dict]:
    """Load summary.csv and enrich group / runtime / r2r detail from per-run files."""
    rows = load_summary_csv(out_root / "summary.csv")
    for r in rows:
        run_id = (
            f"{r['variant']}_{r['period_ns'].replace('.', 'p')}_{r['io_mode']}_"
            f"{r['place_dir']}_{r['route_dir']}_po{r['physopt']}"
        )
        r["run_id"] = run_id
        run_dir = out_root / run_id
        exec_file = run_dir / "execution.json"
        if exec_file.is_file():
            ed = json.loads(exec_file.read_text(encoding="utf-8"))
            r["group"] = ed.get("group", "?")
        else:
            r["group"] = "?"
        plog = run_dir / "physopt_log.txt"
        r["physopt_info"] = {}
        if plog.is_file():
            for ln in plog.read_text(encoding="utf-8", errors="replace").splitlines():
                if "=" in ln and not ln.strip().startswith("#"):
                    k, v = ln.split("=", 1)
                    r["physopt_info"][k.strip()] = v.strip()
    return rows


def _is_plan6_rows(rows: list[dict]) -> bool:
    return any(r.get("group", "") in ("F0", "F1", "F2", "F3", "F4", "F5") for r in rows)


def _fmt_mhz_comma(mhz: float) -> str:
    return f"{mhz:.1f}".replace(".", ",")


def _fmt_period_comma(period_ns: float) -> str:
    return f"{period_ns:.1f}".replace(".", ",")


def apply_publish_rule(rows: list[dict]) -> dict:
    """Apply Plan 6 §3.4 publication rules for mo4 across F1 (5.0 ns), F2 (5.2 ns), F3 (5.4 ns)."""
    mo4_rows = [r for r in rows if r["variant"] == "mo4" and int(r.get("physopt", 0)) == 0]
    has_explicit_f = any(r.get("group") in ("F1", "F2", "F3") for r in mo4_rows)
    if has_explicit_f:
        f1_rows = [r for r in mo4_rows if r.get("group") == "F1"]
        f2_rows = [r for r in mo4_rows if r.get("group") == "F2"]
        f3_rows = [r for r in mo4_rows if r.get("group") == "F3"]
    else:
        f1_rows = [r for r in mo4_rows if abs(float(r["period_ns"]) - 5.0) < 1e-4]
        f2_rows = [r for r in mo4_rows if abs(float(r["period_ns"]) - 5.2) < 1e-4]
        f3_rows = [r for r in mo4_rows if abs(float(r["period_ns"]) - 5.4) < 1e-4]

    st1 = compute_wns_stats(f1_rows)
    st2 = compute_wns_stats(f2_rows)
    st3 = compute_wns_stats(f3_rows)
    k1, k2, k3 = st1["passed"], st2["passed"], st3["passed"]
    wmin = st1["min"] if st1["min"] is not None else 0.0
    wmed = st1["median"] if st1["median"] is not None else 0.0
    wmax = st1["max"] if st1["max"] is not None else 0.0
    wstd = st1["std"] if st1["std"] is not None else 0.0

    if k1 == 8:
        official_period_ns: float | None = 5.0
        official_fmax_mhz = 200.0
        official_is_200mhz = True
        guaranteed_period_ns: float | None = 5.0
        guaranteed_fmax_mhz: float | None = 200.0
        guaranteed_label = "200 MHz (5,0 ns, 8/8)"
        note_200mhz = "8/8 chiến lược (không phys_opt)"
        fmax_note = f"F1 8/8 @ 5,000 ns (không phys_opt), WNS R2R {wmin:+.3f} … {wmax:+.3f} ns"
        statement = (
            f'"Fmax,R2R ≥ 200 MHz, đạt 8/8 chiến lược (không phys_opt), WNS R2R '
            f'{wmin:+.3f} … {wmax:+.3f} ns (trung vị {wmed:+.3f} ns, độ lệch chuẩn mẫu {wstd:.3f} ns)." '
            "Đây là Fmax chính thức."
        )
        undefined_guarantee = False
    elif k1 in (6, 7):
        official_period_ns = 5.0
        official_fmax_mhz = 200.0
        official_is_200mhz = True
        guaranteed_period_ns = 5.2 if k2 == 8 else (5.4 if k3 == 8 else None)
        guaranteed_fmax_mhz = (1000.0 / guaranteed_period_ns) if guaranteed_period_ns else None
        guaranteed_label = (
            f"{_fmt_mhz_comma(guaranteed_fmax_mhz)} MHz ({_fmt_period_comma(guaranteed_period_ns)} ns, 8/8)"
            if guaranteed_period_ns and guaranteed_fmax_mhz
            else "chưa xác định"
        )
        note_200mhz = f"đạt ở {k1}/8 chiến lược"
        fmax_note = f"200 MHz ({note_200mhz}); mức đảm bảo mọi chiến lược: {guaranteed_label}"
        statement = (
            f'Công bố 200 MHz chính thức, {note_200mhz} (không phys_opt), WNS R2R '
            f'{wmin:+.3f} … {wmax:+.3f} ns (trung vị {wmed:+.3f} ns, độ lệch chuẩn mẫu {wstd:.3f} ns); '
            f'mức đảm bảo cho mọi chiến lược: {guaranteed_label}.'
        )
        undefined_guarantee = guaranteed_period_ns is None
    else:
        official_is_200mhz = False
        official_period_ns = 5.2 if k2 >= 6 else (5.4 if k3 >= 6 else None)
        official_fmax_mhz = (1000.0 / official_period_ns) if official_period_ns else 0.0
        guaranteed_period_ns = 5.2 if k2 == 8 else (5.4 if k3 == 8 else None)
        guaranteed_fmax_mhz = (1000.0 / guaranteed_period_ns) if guaranteed_period_ns else None
        guaranteed_label = (
            f"{_fmt_mhz_comma(guaranteed_fmax_mhz)} MHz ({_fmt_period_comma(guaranteed_period_ns)} ns, 8/8)"
            if guaranteed_period_ns and guaranteed_fmax_mhz
            else "chưa xác định"
        )
        note_200mhz = "đạt với một số chiến lược" if k1 > 0 else "không đạt"
        if official_period_ns is not None:
            off_str = f"{_fmt_mhz_comma(official_fmax_mhz)} MHz ({_fmt_period_comma(official_period_ns)} ns)"
            fmax_note = f"chính thức {off_str}; 200 MHz: {note_200mhz} ({k1}/8); đảm bảo: {guaranteed_label}"
            statement = (
                f'Không công bố 200 MHz là chính thức (F1 đạt {k1}/8). Fmax chính thức = {off_str}; '
                f'200 MHz chỉ "{note_200mhz}"; mức đảm bảo cho mọi chiến lược: {guaranteed_label}.'
            )
        else:
            fmax_note = f"chưa xác định (< 6/8 ở 5,2/5,4 ns); 200 MHz: {note_200mhz} ({k1}/8)"
            statement = (
                f"Không công bố 200 MHz là chính thức (F1={k1}/8, F2={k2}/8, F3={k3}/8). "
                "Fmax chính thức và mức đảm bảo: chưa xác định."
            )
        undefined_guarantee = guaranteed_period_ns is None

    return {
        "k1": k1,
        "n1": st1["total"],
        "k2": k2,
        "n2": st2["total"],
        "k3": k3,
        "n3": st3["total"],
        "f1_stats": st1,
        "f2_stats": st2,
        "f3_stats": st3,
        "official_period_ns": official_period_ns,
        "official_fmax_mhz": official_fmax_mhz,
        "official_is_200mhz": official_is_200mhz,
        "guaranteed_period_ns": guaranteed_period_ns,
        "guaranteed_fmax_mhz": guaranteed_fmax_mhz,
        "guaranteed_label": guaranteed_label,
        "note_200mhz": note_200mhz,
        "fmax_note": fmax_note,
        "statement": statement,
        "undefined_guarantee": undefined_guarantee,
    }


def select_monotonic_fmax(variant: str, rows: list[dict]) -> dict:
    """Select verified Fmax for mo1/mo2 as fastest period where all slower tested periods also pass."""
    f4_rows = [
        r
        for r in rows
        if r["variant"] == variant
        and r.get("group") == "F4"
        and int(r.get("physopt", 0)) == 0
        and float(r["period_ns"]) < 10.0
    ]
    cand = (
        f4_rows
        if f4_rows
        else [
            r
            for r in rows
            if r["variant"] == variant
            and int(r.get("physopt", 0)) == 0
            and float(r["period_ns"]) < 10.0
            and r.get("place_dir", "Default") == "Default"
        ]
    )
    by_period: dict[float, dict] = {}
    for r in cand:
        p = round(float(r["period_ns"]), 4)
        if p not in by_period:
            by_period[p] = r
    ordered = [by_period[p] for p in sorted(by_period)]

    if not ordered:
        f5_r = next(
            (r for r in rows if r["variant"] == variant and r.get("group") in ("F5", "M0") and bool(r["pass_r2r"])),
            None,
        )
        if f5_r:
            p10 = float(f5_r["period_ns"])
            return {
                "period_ns": p10,
                "fmax_mhz": 1000.0 / p10,
                "non_monotonic": False,
                "note": f"chỉ đạt 10,0 ns ({p10:.3f} ns)",
                "row": f5_r,
            }
        return {"period_ns": None, "fmax_mhz": 0.0, "non_monotonic": False, "note": "FAIL mọi chu kỳ", "row": None}

    best_row = None
    blocker_idx = len(ordered) - 1
    while blocker_idx >= 0 and bool(ordered[blocker_idx]["pass_r2r"]):
        best_row = ordered[blocker_idx]
        blocker_idx -= 1

    non_monotonic = any(bool(ordered[j]["pass_r2r"]) for j in range(0, blocker_idx)) if blocker_idx > 0 else False
    if best_row is not None:
        p_best = float(best_row["period_ns"])
        fmax_best = 1000.0 / p_best
        if non_monotonic:
            faster_ok = [
                f"{float(ordered[j]['period_ns']):.3f}"
                for j in range(0, blocker_idx)
                if bool(ordered[j]["pass_r2r"])
            ]
            blocker_p = float(ordered[blocker_idx]["period_ns"])
            note = f"F4 {p_best:.3f} ns (không đơn điệu: đạt {','.join(faster_ok)} nhưng trượt {blocker_p:.3f} ns)"
        else:
            note = f"F4 {p_best:.3f} ns (Default/Default, đơn điệu)"
        return {
            "period_ns": p_best,
            "fmax_mhz": fmax_best,
            "non_monotonic": non_monotonic,
            "note": note,
            "row": best_row,
        }

    # Even slowest F4 period failed -> fall back to F5/M0
    f5_r = next(
        (r for r in rows if r["variant"] == variant and r.get("group") in ("F5", "M0") and bool(r["pass_r2r"])),
        None,
    )
    any_fast = any(bool(r["pass_r2r"]) for r in ordered)
    if f5_r:
        p10 = float(f5_r["period_ns"])
        note = "F5 10.000 ns (không đơn điệu: trượt mức F4 chậm hơn)" if any_fast else "chỉ đạt F5 10.000 ns"
        return {"period_ns": p10, "fmax_mhz": 1000.0 / p10, "non_monotonic": any_fast, "note": note, "row": f5_r}
    return {"period_ns": None, "fmax_mhz": 0.0, "non_monotonic": any_fast, "note": "FAIL mọi chu kỳ", "row": None}


def _select_verified_fmax(variant: str, rows: list[dict]) -> dict:
    """Determine verified Fmax R2R from Plan 6 (F1..F4) or legacy Plan 3 (M1/M2/M3)."""
    if _is_plan6_rows(rows):
        if variant == "mo4":
            rule = apply_publish_rule(rows)
            return {
                "period_ns": rule["official_period_ns"],
                "fmax_mhz": rule["official_fmax_mhz"],
                "note": rule["fmax_note"],
                "publish_rule": rule,
                "row": None,
            }
        return select_monotonic_fmax(variant, rows)

    single_passed = [
        r
        for r in rows
        if r["variant"] == variant
        and r["group"] in ("M1", "M2")
        and bool(r["pass_r2r"])
        and float(r["period_ns"]) < 10.0
    ]
    if not single_passed:
        m0_r = next((r for r in rows if r["variant"] == variant and r["group"] == "M0"), None)
        if m0_r and bool(m0_r["pass_r2r"]):
            p = float(m0_r["period_ns"])
            return {"period_ns": p, "fmax_mhz": 1000.0 / p, "note": f"chỉ đạt M0 ({p:.3f} ns)", "row": m0_r}
        return {"period_ns": None, "fmax_mhz": 0.0, "note": "FAIL mọi chu kỳ", "row": None}

    best_single = min(single_passed, key=lambda r: float(r["period_ns"]))
    p_best = float(best_single["period_ns"])
    fmax_best = 1000.0 / p_best

    if variant == "mo4":
        m3_rows = [r for r in rows if r["variant"] == "mo4" and r["group"] == "M3"]
        if m3_rows:
            st = compute_wns_stats(m3_rows)
            p_m3 = float(m3_rows[0]["period_ns"])
            note = f"M1/M2 {p_best:.3f} ns; M3 {st['passed']}/{st['total']} @ {p_m3:.3f} ns"
            return {"period_ns": p_best, "fmax_mhz": fmax_best, "note": note, "row": best_single, "m3_stats": st}

    return {"period_ns": p_best, "fmax_mhz": fmax_best, "note": f"M1/M2 {p_best:.3f} ns (Default/Default)", "row": best_single}


def build_comparison_rows(
    *,
    rows: list[dict],
    m0_power: dict[str, dict],
    t9_data: dict[str, dict],
    baselines: dict[str, dict],
) -> list[dict]:
    """Assemble all comparison table entries for CSV and markdown."""
    comp: list[dict] = []
    res_grp = "F5" if any(r.get("group") == "F5" for r in rows) else "M0"

    def add_entry(
        *,
        label: str,
        lut: int,
        ff: int,
        dsp: int,
        bram: int,
        fmax_mhz: float,
        fmax_note: str,
        tp_n12: float,
        tp_rnd: float | None,
        p_dyn_mw: float,
        source_note: str,
    ) -> None:
        thr_n12 = calc_throughput_mmac_s(fmax_mhz, tp_n12)
        nj_n12 = calc_energy_nj_per_mac(p_dyn_mw, tp_n12)
        lutns_n12 = calc_lut_ns_per_mac(lut, fmax_mhz, tp_n12)
        thr_rnd = calc_throughput_mmac_s(fmax_mhz, tp_rnd) if tp_rnd is not None else None
        nj_rnd = calc_energy_nj_per_mac(p_dyn_mw, tp_rnd) if tp_rnd is not None else None
        lutns_rnd = calc_lut_ns_per_mac(lut, fmax_mhz, tp_rnd) if tp_rnd is not None else None
        comp.append(
            {
                "label": label,
                "lut": lut,
                "ff": ff,
                "dsp": dsp,
                "bram": bram,
                "fmax_r2r_mhz": fmax_mhz,
                "fmax_note": fmax_note,
                "tx_per_cyc_n12": tp_n12,
                "tx_per_cyc_rnd": tp_rnd if tp_rnd is not None else tp_n12,
                "throughput_n12_mmac_s": thr_n12,
                "throughput_rnd_mmac_s": thr_rnd if thr_rnd is not None else thr_n12,
                "p_dyn_100mhz_mw": p_dyn_mw,
                "nj_per_mac_n12": nj_n12,
                "nj_per_mac_rnd": nj_rnd if nj_rnd is not None else nj_n12,
                "lut_ns_per_mac_n12": lutns_n12,
                "lut_ns_per_mac_rnd": lutns_rnd if lutns_rnd is not None else lutns_n12,
                "source_note": source_note,
            }
        )

    mac_f = baselines["mac_f"]
    ref_n12 = t9_data["n12"]["ref"]["tx_per_cycle"]
    ref_rnd = t9_data["rnd"]["ref"]["tx_per_cycle"]

    add_entry(
        label="MAC-F gốc (mốc 6,5 ns)",
        lut=mac_f["lut"],
        ff=mac_f["ff"],
        dsp=mac_f["dsp"],
        bram=mac_f["bram"],
        fmax_mhz=1000.0 / 6.5,
        fmax_note="Plan 1 S1: 16/16 @ 6,500 ns",
        tp_n12=ref_n12,
        tp_rnd=ref_rnd,
        p_dyn_mw=mac_f["p_dyn_mw"],
        source_note="results/fpga_power_and_fp32/mac_f_* + T9 REF + Plan 1 S1",
    )
    add_entry(
        label="MAC-F gốc (S4 5,8 ns)",
        lut=mac_f["lut"],
        ff=mac_f["ff"],
        dsp=mac_f["dsp"],
        bram=mac_f["bram"],
        fmax_mhz=1000.0 / 5.8,
        fmax_note="Plan 1 S4 chính thức: 8/8 @ 5,800 ns",
        tp_n12=ref_n12,
        tp_rnd=ref_rnd,
        p_dyn_mw=mac_f["p_dyn_mw"],
        source_note="results/fpga_power_and_fp32/mac_f_* + T9 REF + Plan 1 S4",
    )

    m0_by_v = {r["variant"]: r for r in rows if r["group"] == res_grp}
    for variant in ("mo1", "mo2", "mo4"):
        lanes = EXPECTED_LANES[variant]
        m0_r = m0_by_v[variant]
        pwr = m0_power[variant]
        finfo = _select_verified_fmax(variant, rows)
        add_entry(
            label=f"`{variant}` (LANES={lanes})",
            lut=m0_r["lut"],
            ff=m0_r["ff"],
            dsp=m0_r["dsp"],
            bram=m0_r["bram"],
            fmax_mhz=finfo["fmax_mhz"],
            fmax_note=finfo["note"],
            tp_n12=t9_data["n12"][lanes]["tx_per_cycle"],
            tp_rnd=t9_data["rnd"][lanes]["tx_per_cycle"],
            p_dyn_mw=pwr["p_dyn_mw"],
            source_note=f"{res_grp} ({m0_r['lut']} LUT/{m0_r['ff']} FF) + power_100mhz.rpt + T9 LANES={lanes} + {finfo['note']}",
        )

    for key in ("fp32_0dsp", "fp32_fma_med", "fp32_fma_full"):
        b = baselines[key]
        add_entry(
            label=b["label"],
            lut=b["lut"],
            ff=b["ff"],
            dsp=b["dsp"],
            bram=b["bram"],
            fmax_mhz=b["fmax_r2r_mhz"],
            fmax_note=f"ước lượng từ WNS@10 ns (R2R={b['r2r_wns_10ns']:+.3f} ns)",
            tp_n12=1.0,
            tp_rnd=None,
            p_dyn_mw=b["p_dyn_mw"],
            source_note=f"results/fpga_power_and_fp32/{key}* (II=1 trên luồng độc lập; Fmax ước lượng từ WNS@10 ns)",
        )

    return comp


def evaluate_plan3_test_cases(
    *,
    rows: list[dict],
    out_root: Path,
    src_record: dict,
    m0_power: dict[str, dict],
    m0_hier: dict[str, dict],
    comp_rows: list[dict],
) -> tuple[list[dict], dict]:
    """Evaluate Plan 3 TC-01..TC-07 (reporting real numbers for TC-05/TC-06)."""
    tcs: list[dict] = []

    f_row = next(
        (
            r
            for r in rows
            if r["variant"] == "f"
            and r["period_ns"] == "6.500"
            and r["io_mode"] == "A"
            and r["place_dir"] == "Default"
            and r["route_dir"] == "Default"
            and int(r["physopt"]) == 0
        ),
        None,
    )
    tc01_ok, tc01_msg = verify_mo_tc01_row(f_row)
    tcs.append({"id": "TC-01", "name": "Không hỏng variant cũ", "pass": tc01_ok, "detail": tc01_msg})

    tc02_parts: list[str] = []
    tc02_ok = True
    for v, exp_lanes in EXPECTED_LANES.items():
        cnt = m0_hier[v]["mul_core_count"]
        if cnt != exp_lanes:
            tc02_ok = False
        tc02_parts.append(f"{v}={cnt}/{exp_lanes}")
    tcs.append(
        {
            "id": "TC-02",
            "name": "Ánh xạ LANES đúng",
            "pass": tc02_ok,
            "detail": f"Đếm instance mul_iter_core* trong M0: {', '.join(tc02_parts)}",
        }
    )

    bad_tc03 = [
        r["run_id"]
        for r in rows
        if r["dsp"] != 0 or r["bram"] != 0 or r["unrouted_nets"] != 0 or r["drc_errors"] != 0
    ]
    tc03_ok = len(rows) > 0 and len(bad_tc03) == 0
    tcs.append(
        {
            "id": "TC-03",
            "name": "0 DSP, 0 BRAM, route sạch",
            "pass": tc03_ok,
            "detail": (
                f"Tất cả {len(rows)} lượt đạt DSP=0, BRAM=0, 0 net chưa route, 0 lỗi DRC"
                if tc03_ok
                else f"Vi phạm ở: {bad_tc03}"
            ),
        }
    )

    bad_hold = [r["run_id"] for r in rows if r["whs_r2r"] < 0.0 or r["whs_all"] < 0.0]
    tc04_ok = len(rows) > 0 and len(bad_hold) == 0
    min_whs = min((r["whs_r2r"] for r in rows), default=0.0)
    tcs.append(
        {
            "id": "TC-04",
            "name": "Hold",
            "pass": tc04_ok,
            "detail": (
                f"Mọi {len(rows)} lượt có WHS R2R >= 0 và WHS toàn TK >= 0 (min WHS R2R={min_whs:+.3f} ns)"
                if tc04_ok
                else f"Âm hold ở: {bad_hold}"
            ),
        }
    )

    m0_mo1 = next((r for r in rows if r["group"] == "M0" and r["variant"] == "mo1"), None)
    assert m0_mo1 is not None
    lut_delta = (m0_mo1["lut"] - MAC_F_10NS_REFS["lut"]) / MAC_F_10NS_REFS["lut"] * 100.0
    ff_delta = (m0_mo1["ff"] - MAC_F_10NS_REFS["ff"]) / MAC_F_10NS_REFS["ff"] * 100.0
    tc05_ok = (lut_delta <= 15.0) and (ff_delta <= 15.0)
    tcs.append(
        {
            "id": "TC-05",
            "name": "mo1 ≈ MAC-F (mục tiêu ≤ +15%)",
            "pass": tc05_ok,
            "detail": (
                f"mo1={m0_mo1['lut']} LUT ({lut_delta:+.2f}% vs 1.221), "
                f"{m0_mo1['ff']} FF ({ff_delta:+.2f}% vs 781)"
            ),
        }
    )

    by_label = {c["label"]: c for c in comp_rows}
    macf_6p5 = by_label["MAC-F gốc (mốc 6,5 ns)"]
    macf_5p8 = by_label["MAC-F gốc (S4 5,8 ns)"]
    mo4_c = by_label["`mo4` (LANES=4)"]
    ratio_vs_6p5 = mo4_c["throughput_n12_mmac_s"] / macf_6p5["throughput_n12_mmac_s"]
    ratio_vs_5p8 = mo4_c["throughput_n12_mmac_s"] / macf_5p8["throughput_n12_mmac_s"]
    ratio_rnd_5p8 = mo4_c["throughput_rnd_mmac_s"] / macf_5p8["throughput_rnd_mmac_s"]
    tc06_ok = ratio_vs_6p5 >= 2.5 and ratio_vs_5p8 >= 2.5
    tcs.append(
        {
            "id": "TC-06",
            "name": "Thông lượng mo4 tăng thật (≥ 2,5× MAC-F)",
            "pass": tc06_ok,
            "detail": (
                f"mo4 n=12={mo4_c['throughput_n12_mmac_s']:.2f} M MAC/s: "
                f"{ratio_vs_6p5:.2f}× vs mốc 6,5 ns ({macf_6p5['throughput_n12_mmac_s']:.2f}), "
                f"{ratio_vs_5p8:.2f}× vs S4 5,8 ns ({macf_5p8['throughput_n12_mmac_s']:.2f}); "
                f"rnd={mo4_c['throughput_rnd_mmac_s']:.2f} ({ratio_rnd_5p8:.2f}×)"
            ),
        }
    )

    src_ok, src_errs = verify_source_freeze(src_record)
    pwr_ok = all(
        (out_root / f"{v}_10p000_A_Default_Default_po0" / f).is_file()
        for v in ("mo1", "mo2", "mo4")
        for f in ("power_100mhz.rpt", "util_hier.rpt")
    )
    req_top = [
        (out_root / f).is_file()
        for f in ("source_sha256.json", "manifest.json", "summary.csv", "comparison.csv")
    ]
    manifest = json.loads((out_root / "manifest.json").read_text(encoding="utf-8"))
    man_ok, man_errs = verify_manifest(out_root, manifest)
    tc07_ok = src_ok and pwr_ok and all(req_top) and man_ok
    tcs.append(
        {
            "id": "TC-07",
            "name": "Bằng chứng & manifest",
            "pass": tc07_ok,
            "detail": (
                f"source_sha256 khớp ({len(src_record['sha256'])} file), "
                f"manifest khớp 100% ({len(manifest['evidence_sha256'])} file), đủ 3 power/util_hier report"
                if tc07_ok
                else f"src_ok={src_ok} ({src_errs[:2]}), pwr_ok={pwr_ok}, req_top={req_top}, man_ok={man_ok} ({man_errs[:2]})"
            ),
        }
    )

    extra = {
        "lut_delta_pct": lut_delta,
        "ff_delta_pct": ff_delta,
        "ratio_vs_6p5": ratio_vs_6p5,
        "ratio_vs_5p8": ratio_vs_5p8,
        "ratio_rnd_5p8": ratio_rnd_5p8,
    }
    return tcs, extra


def _compute_plan3_deltas(comp_rows: list[dict], plan3_csv: Path) -> list[dict]:
    """Compute exact numeric deltas vs Plan 3 (Mốc 2) comparison.csv."""
    if not plan3_csv.is_file():
        return []
    p3_by_label: dict[str, dict] = {}
    with plan3_csv.open("r", newline="", encoding="utf-8") as fh:
        for raw in csv.DictReader(fh):
            p3_by_label[raw["label"]] = raw

    cur_by_label = {c["label"]: c for c in comp_rows}
    deltas: list[dict] = []
    for variant in ("mo1", "mo2", "mo4"):
        lanes = EXPECTED_LANES[variant]
        label = f"`{variant}` (LANES={lanes})"
        cur = cur_by_label.get(label)
        old = p3_by_label.get(label)
        if not cur or not old:
            continue
        p3_lut = int(old["lut"])
        p3_ff = int(old["ff"])
        p3_fmax = float(old["fmax_r2r_mhz"])
        p3_tp_n12 = float(old["throughput_n12_mmac_s"])
        p3_tp_rnd = float(old["throughput_rnd_mmac_s"])
        p3_pdyn = float(old["p_dyn_100mhz_mw"])
        p3_nj_n12 = float(old["nj_per_mac_n12"])
        p3_nj_rnd = float(old["nj_per_mac_rnd"])
        deltas.append(
            {
                "variant": variant,
                "label": label,
                "p3_lut": p3_lut,
                "cur_lut": cur["lut"],
                "d_lut": cur["lut"] - p3_lut,
                "d_lut_pct": (cur["lut"] - p3_lut) / p3_lut * 100.0,
                "p3_ff": p3_ff,
                "cur_ff": cur["ff"],
                "d_ff": cur["ff"] - p3_ff,
                "d_ff_pct": (cur["ff"] - p3_ff) / p3_ff * 100.0,
                "p3_fmax": p3_fmax,
                "cur_fmax": cur["fmax_r2r_mhz"],
                "d_fmax": cur["fmax_r2r_mhz"] - p3_fmax,
                "d_fmax_pct": (cur["fmax_r2r_mhz"] - p3_fmax) / p3_fmax * 100.0 if p3_fmax else 0.0,
                "p3_tp_n12": p3_tp_n12,
                "cur_tp_n12": cur["throughput_n12_mmac_s"],
                "d_tp_n12": cur["throughput_n12_mmac_s"] - p3_tp_n12,
                "d_tp_n12_pct": (cur["throughput_n12_mmac_s"] - p3_tp_n12) / p3_tp_n12 * 100.0,
                "p3_tp_rnd": p3_tp_rnd,
                "cur_tp_rnd": cur["throughput_rnd_mmac_s"],
                "d_tp_rnd": cur["throughput_rnd_mmac_s"] - p3_tp_rnd,
                "d_tp_rnd_pct": (cur["throughput_rnd_mmac_s"] - p3_tp_rnd) / p3_tp_rnd * 100.0,
                "p3_pdyn": p3_pdyn,
                "cur_pdyn": cur["p_dyn_100mhz_mw"],
                "d_pdyn": cur["p_dyn_100mhz_mw"] - p3_pdyn,
                "p3_nj_n12": p3_nj_n12,
                "cur_nj_n12": cur["nj_per_mac_n12"],
                "d_nj_n12": cur["nj_per_mac_n12"] - p3_nj_n12,
                "d_nj_n12_pct": (cur["nj_per_mac_n12"] - p3_nj_n12) / p3_nj_n12 * 100.0,
                "p3_nj_rnd": p3_nj_rnd,
                "cur_nj_rnd": cur["nj_per_mac_rnd"],
                "d_nj_rnd": cur["nj_per_mac_rnd"] - p3_nj_rnd,
                "d_nj_rnd_pct": (cur["nj_per_mac_rnd"] - p3_nj_rnd) / p3_nj_rnd * 100.0,
            }
        )
    return deltas


def evaluate_plan6_test_cases(
    *,
    rows: list[dict],
    out_root: Path,
    src_record: dict,
    m0_hier: dict[str, dict],
    comp_rows: list[dict],
    publish_rule: dict,
    plan3_deltas: list[dict],
    repro_csv: Path,
) -> tuple[list[dict], dict]:
    """Evaluate Plan 6 TC-D..TC-K."""
    tcs: list[dict] = []

    # TC-D: F0 baseline reproduction (f 6.500 ns Default/Default po0)
    f0_row = next(
        (
            r
            for r in rows
            if r["variant"] == "f"
            and r["period_ns"] == "6.500"
            and r["io_mode"] == "A"
            and r["place_dir"] == "Default"
            and r["route_dir"] == "Default"
            and int(r["physopt"]) == 0
        ),
        None,
    )
    tcd_ok, tcd_msg = verify_mo_tc01_row(f0_row)
    tcs.append({"id": "TC-D", "name": "Runner chưa hỏng (F0)", "pass": tcd_ok, "detail": tcd_msg})

    # TC-E: F1 reproduces locked baseline summary.csv within +-0.005 ns (exact LUT/FF)
    f1_rows = [r for r in rows if r["group"] == "F1" and r["variant"] == "mo4" and int(r["physopt"]) == 0]
    f1_by_key = {(r["place_dir"], r["route_dir"], int(r["physopt"])): r for r in f1_rows}
    if not repro_csv.is_file():
        tce_ok, tce_msg = False, f"Missing repro reference CSV: {repro_csv}"
    else:
        ref_rows = [
            r
            for r in load_summary_csv(repro_csv)
            if r["variant"] == "mo4" and r["period_ns"] == "5.000" and int(r["physopt"]) == 0
        ]
        mismatches: list[str] = []
        matched_cnt = 0
        for ref in ref_rows:
            key = (ref["place_dir"], ref["route_dir"], int(ref["physopt"]))
            cur = f1_by_key.get(key)
            if cur is None:
                mismatches.append(f"{ref['place_dir']}:missing")
                continue
            matched_cnt += 1
            if cur["lut"] != ref["lut"] or cur["ff"] != ref["ff"] or abs(cur["wns_r2r"] - ref["wns_r2r"]) > 0.005:
                mismatches.append(
                    f"{ref['place_dir']}(LUT {cur['lut']}/{ref['lut']}, FF {cur['ff']}/{ref['ff']}, "
                    f"WNS {cur['wns_r2r']:+.3f}/{ref['wns_r2r']:+.3f})"
                )
        tce_ok = len(ref_rows) > 0 and matched_cnt == len(ref_rows) and not mismatches
        tce_msg = (
            f"Khớp {matched_cnt}/{len(ref_rows)} tổ hợp F1 với {repro_csv.parent.name} (LUT/FF khớp tuyệt đối, |ΔWNS| ≤ 0.005 ns)"
            if tce_ok
            else f"Sai lệch tái lập ({matched_cnt}/{len(ref_rows)}): {'; '.join(mismatches[:4])}"
        )
    tcs.append({"id": "TC-E", "name": "Tái lập F1 chuẩn", "pass": tce_ok, "detail": tce_msg})

    # TC-F: Clean route, 0 DSP, 0 BRAM, 0 unrouted, 0 DRC, and clock/IO contract across all runs
    bad_res = [
        r["run_id"]
        for r in rows
        if r["dsp"] != 0 or r["bram"] != 0 or r["unrouted_nets"] != 0 or r["drc_errors"] != 0
    ]
    bad_clk: list[str] = []
    for r in rows:
        ok_c, msg_c = parse_clock_and_io_contract(out_root / r["run_id"], r["period_ns"], r["io_mode"])
        if not ok_c:
            bad_clk.append(f"{r['run_id']}({msg_c})")
    tcf_ok = len(rows) > 0 and not bad_res and not bad_clk
    tcs.append(
        {
            "id": "TC-F",
            "name": "Route sạch, 0 DSP, clock contract",
            "pass": tcf_ok,
            "detail": (
                f"Tất cả {len(rows)} lượt đạt DSP=0, BRAM=0, 0 net chưa route, 0 lỗi DRC và đúng clock/IO contract"
                if tcf_ok
                else f"Vi phạm res={bad_res[:3]}, clk={bad_clk[:3]}"
            ),
        }
    )

    # TC-G: Hold timing >= 0 across all runs
    bad_hold = [r["run_id"] for r in rows if r["whs_r2r"] < 0.0 or r["whs_all"] < 0.0]
    min_whs = min((r["whs_r2r"] for r in rows), default=0.0)
    min_whs_all = min((r["whs_all"] for r in rows), default=0.0)
    tcg_ok = len(rows) > 0 and not bad_hold
    tcs.append(
        {
            "id": "TC-G",
            "name": "Hold",
            "pass": tcg_ok,
            "detail": (
                f"Mọi {len(rows)} lượt có WHS R2R ≥ 0 (min {min_whs:+.3f} ns) và WHS toàn TK ≥ 0 (min {min_whs_all:+.3f} ns)"
                if tcg_ok
                else f"Âm hold ở: {bad_hold}"
            ),
        }
    )

    # TC-H: Hierarchical mul_iter_core_mo instances 1 / 2 / 4 in F5
    tch_parts: list[str] = []
    tch_ok = True
    for v, exp_lanes in EXPECTED_LANES.items():
        cnt = m0_hier[v]["mul_core_count"]
        if cnt != exp_lanes:
            tch_ok = False
        tch_parts.append(f"{v}={cnt}/{exp_lanes}")
    tcs.append(
        {
            "id": "TC-H",
            "name": "Ánh xạ LANES",
            "pass": tch_ok,
            "detail": f"Đếm instance mul_iter_core* trong F5: {', '.join(tch_parts)}",
        }
    )

    # TC-I: F1 critical paths recorded and pairs occurring >= 2 times identified
    missing_cp = [
        r["run_id"]
        for r in f1_rows
        if not r["r2r_start"] or not r["r2r_end"] or int(r["r2r_levels"]) < 0
    ]
    pair_counts = Counter((r["r2r_start"], r["r2r_end"]) for r in f1_rows)
    repeated_pairs = [(s, e, cnt) for (s, e), cnt in pair_counts.most_common() if cnt >= 2]
    rep_str = (
        "; ".join(f"{cnt}× ({s} → {e})" for s, e, cnt in repeated_pairs)
        if repeated_pairs
        else "không có cặp nào lặp ≥ 2 lần (8 đường găng phân tán)"
    )
    tci_ok = len(f1_rows) == 8 and not missing_cp
    tcs.append(
        {
            "id": "TC-I",
            "name": "Đường găng F1",
            "pass": tci_ok,
            "detail": f"Đủ {len(f1_rows)}/8 lượt F1; cặp xuất hiện ≥ 2 lần: {rep_str}",
        }
    )

    # TC-J: Publication summary completeness (k1/k2/k3, PPA+FP32 note, mo4 hier, Plan 3 delta)
    has_fp32_note = any(c["label"].startswith("Xilinx FP32") and "ước lượng từ WNS@10 ns" in c["fmax_note"] for c in comp_rows)
    has_mo4_hier = len(m0_hier.get("mo4", {}).get("submodules", [])) > 0
    has_p3_delta = len(plan3_deltas) == 3
    tcj_ok = bool(publish_rule.get("statement")) and has_fp32_note and has_mo4_hier and has_p3_delta
    tcs.append(
        {
            "id": "TC-J",
            "name": "Bảng công bố",
            "pass": tcj_ok,
            "detail": (
                f"k1={publish_rule['k1']}/{publish_rule['n1']}, k2={publish_rule['k2']}/{publish_rule['n2']}, "
                f"k3={publish_rule['k3']}/{publish_rule['n3']}; FP32 ghi chú WNS@10ns={has_fp32_note}; "
                f"phân cấp mo4={has_mo4_hier}; delta Plan 3={len(plan3_deltas)}/3 variant"
            ),
        }
    )

    # TC-K: Evidence integrity
    src_ok, src_errs = verify_source_freeze(src_record)
    pwr_ok = all(
        (out_root / f"{v}_10p000_A_Default_Default_po0" / f).is_file()
        for v in ("mo1", "mo2", "mo4")
        for f in ("power_100mhz.rpt", "util_hier.rpt")
    )
    req_top = [
        (out_root / f).is_file()
        for f in ("source_sha256.json", "manifest.json", "summary.csv", "comparison.csv")
    ]
    manifest = json.loads((out_root / "manifest.json").read_text(encoding="utf-8"))
    man_ok, man_errs = verify_manifest(out_root, manifest)
    tck_ok = src_ok and pwr_ok and all(req_top) and man_ok
    tcs.append(
        {
            "id": "TC-K",
            "name": "Bằng chứng",
            "pass": tck_ok,
            "detail": (
                f"source_sha256 khớp ({len(src_record['sha256'])} file), "
                f"manifest khớp 100% ({len(manifest['evidence_sha256'])} file), đủ 3 power/util_hier report"
                if tck_ok
                else f"src_ok={src_ok} ({src_errs[:2]}), pwr_ok={pwr_ok}, req_top={req_top}, man_ok={man_ok} ({man_errs[:2]})"
            ),
        }
    )

    return tcs, {"repeated_pairs": repeated_pairs, "pair_counts": pair_counts}


def _fmt_submod_summary(hier_rows: list[dict]) -> list[tuple[str, str, int, int]]:
    """Extract level-2 submodules inside u_dut/u_wrapper for breakdown table."""
    items: list[tuple[str, str, int, int]] = []
    wrap_row = next((r for r in hier_rows if r["instance"] == "u_wrapper"), None)
    if wrap_row is None:
        return items
    target_indent = wrap_row["indent"] + 2
    seen_wrapper = False
    for r in hier_rows:
        if r["instance"] == "u_wrapper":
            seen_wrapper = True
            items.append(("u_wrapper (tổng)", r["module"], r["total_luts"], r["ffs"]))
            continue
        if not seen_wrapper:
            continue
        if r["indent"] < wrap_row["indent"]:
            break
        if r["indent"] == wrap_row["indent"] and r["instance"] != "u_wrapper":
            break
        if r["indent"] == target_indent:
            items.append((r["instance"], r["module"], r["total_luts"], r["ffs"]))
    return items


def write_comparison_csv(path: Path, comp_rows: list[dict]) -> None:
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=COMPARISON_CSV_FIELDS)
        writer.writeheader()
        for r in comp_rows:
            writer.writerow(
                {
                    "label": r["label"],
                    "lut": r["lut"],
                    "ff": r["ff"],
                    "dsp": r["dsp"],
                    "bram": r["bram"],
                    "fmax_r2r_mhz": f"{r['fmax_r2r_mhz']:.2f}",
                    "fmax_note": r["fmax_note"],
                    "tx_per_cyc_n12": f"{r['tx_per_cyc_n12']:.6f}",
                    "tx_per_cyc_rnd": f"{r['tx_per_cyc_rnd']:.6f}",
                    "throughput_n12_mmac_s": f"{r['throughput_n12_mmac_s']:.2f}",
                    "throughput_rnd_mmac_s": f"{r['throughput_rnd_mmac_s']:.2f}",
                    "p_dyn_100mhz_mw": f"{r['p_dyn_100mhz_mw']:.3f}",
                    "nj_per_mac_n12": f"{r['nj_per_mac_n12']:.4f}",
                    "nj_per_mac_rnd": f"{r['nj_per_mac_rnd']:.4f}",
                    "lut_ns_per_mac_n12": f"{r['lut_ns_per_mac_n12']:.1f}",
                    "lut_ns_per_mac_rnd": f"{r['lut_ns_per_mac_rnd']:.1f}",
                    "source_note": r["source_note"],
                }
            )


def write_summary_md(
    *,
    path: Path,
    out_root: Path,
    rows: list[dict],
    comp_rows: list[dict],
    m0_power: dict[str, dict],
    m0_hier: dict[str, dict],
    tcs: list[dict],
    extra: dict,
    t9_path: Path,
    fp32_dir: Path,
) -> None:
    vivado_ver = next((r["vivado_version"] for r in rows if r.get("vivado_version")), "Vivado v2026.1")
    by_label = {c["label"]: c for c in comp_rows}
    macf_6p5 = by_label["MAC-F gốc (mốc 6,5 ns)"]
    macf_5p8 = by_label["MAC-F gốc (S4 5,8 ns)"]
    mo4_c = by_label["`mo4` (LANES=4)"]

    lines = [
        "# Tổng hợp Plan 3: PPA, Fmax R2R, Công suất & Thông lượng `posit_mac_f_mo` (Mốc 2, `LANES = 1/2/4`)",
        "",
        f"- Ngày tạo: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"- Công cụ & hợp đồng: `{vivado_ver}`, part `xc7a35tcpg236-1`, OOC, `-max_dsp 0 -max_bram 0`, `general.maxThreads 4`, `io_mode A`",
        "- Tiêu chí timing & công suất: **R2R** (`REG2REG_CLK_SETUP` / `REG2REG_CLK_HOLD`), công suất vectorless mặc định ở **100 MHz** trên checkpoint `10,000 ns` sau route",
        f"- Nguồn T9 (giao dịch/chu kỳ): `{t9_path.relative_to(REPO_ROOT).as_posix()}`",
        f"- Nguồn tham chiếu MAC-F & Xilinx FP32: `{fp32_dir.relative_to(REPO_ROOT).as_posix()}`",
        "",
        "## 1. Bảng so sánh tổng hợp (Mục tiêu Plan 3 §5 bước 5)",
        "",
        "> Công thức: `Thông lượng = f × GD/chu kỳ`; `nJ/MAC = P_dyn / (100 MHz × GD/chu kỳ)`; `LUT×ns/MAC = LUT × (1000 / f) / GD/chu kỳ`.",
        "",
        "| Lõi | LUT | FF | DSP | Fmax R2R đã kiểm chứng | GD/chu kỳ (`n=12` / `n rnd`) | Thông lượng luồng độc lập (`M MAC/s`, `n=12` / `rnd`) | `P_dyn` @100 MHz (mW) | `nJ/MAC` (`n=12` / `rnd`) | `LUT×ns/MAC` (`n=12` / `rnd`) |",
        "|---|---:|---:|---:|---|---|---|---|---|---|",
    ]

    for c in comp_rows:
        is_fp32 = c["label"].startswith("Xilinx FP32")
        gd_str = "1,0000 (II=1)" if is_fp32 else f"{c['tx_per_cyc_n12']:.4f} / {c['tx_per_cyc_rnd']:.4f}"
        tp_str = (
            f"**{c['throughput_n12_mmac_s']:.2f}**"
            if is_fp32
            else f"**{c['throughput_n12_mmac_s']:.2f}** / {c['throughput_rnd_mmac_s']:.2f}"
        )
        nj_str = (
            f"{c['nj_per_mac_n12']:.3f}"
            if is_fp32
            else f"{c['nj_per_mac_n12']:.3f} / {c['nj_per_mac_rnd']:.3f}"
        )
        lns_str = (
            f"{c['lut_ns_per_mac_n12']:,.0f}"
            if is_fp32
            else f"{c['lut_ns_per_mac_n12']:,.0f} / {c['lut_ns_per_mac_rnd']:,.0f}"
        )
        fmax_str = f"{c['fmax_r2r_mhz']:.2f} MHz ({c['fmax_note']})"
        lines.append(
            f"| {c['label']} | {c['lut']:,} | {c['ff']:,} | {c['dsp']} | {fmax_str} | "
            f"{gd_str} | {tp_str} | {c['p_dyn_100mhz_mw']:.1f} | {nj_str} | {lns_str} |"
        )

    lines.extend(["", "### Nguồn từng ô trong bảng so sánh", ""])
    for c in comp_rows:
        lines.append(f"- **{c['label']}:** {c['source_note']}.")

    lines.extend(
        [
            "",
            "## 2. Tài nguyên M0 (`10,000 ns`), Công suất 100 MHz & Phân cấp `mul_iter_core_mo` (TC-02, TC-05)",
            "",
            "| Variant | LUT (10 ns) | FF (10 ns) | ΔLUT vs MAC-F | ΔFF vs MAC-F | DSP | BRAM | `mul_iter_core` | `P_dyn` @100 MHz (W) | Static (W) | Confidence |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|:---:|",
        ]
    )
    m0_rows = [r for r in rows if r["group"] == "M0"]
    for r in m0_rows:
        v = r["variant"]
        pw = m0_power[v]
        hr = m0_hier[v]
        dlut = (r["lut"] - MAC_F_10NS_REFS["lut"]) / MAC_F_10NS_REFS["lut"] * 100.0
        dff = (r["ff"] - MAC_F_10NS_REFS["ff"]) / MAC_F_10NS_REFS["ff"] * 100.0
        lines.append(
            f"| `{v}` | {r['lut']} | {r['ff']} | {dlut:+.2f}% | {dff:+.2f}% | "
            f"{r['dsp']} | {r['bram']} | {hr['mul_core_count']} | {pw['dynamic_w']:.3f} ({pw['p_dyn_mw']:.1f} mW) | "
            f"{pw['static_w']:.3f} | {pw['confidence']} |"
        )

    lines.extend(["", "### Chi tiết phân cấp submodule (`u_wrapper`) ở M0 (`10,000 ns`)", ""])
    for v in ("mo1", "mo2", "mo4"):
        sub_items = m0_hier[v]["submodules"]
        lines.append(f"#### `{v}` (`mul_iter_core_mo` instances = {m0_hier[v]['mul_core_count']})")
        lines.append("")
        lines.append("| Instance | Module | Total LUTs | FFs |")
        lines.append("|---|---|---:|---:|")
        for inst_name, mod_name, luts, ffs in sub_items:
            lines.append(f"| `{inst_name}` | `{mod_name}` | {luts} | {ffs} |")
        lines.append("")

    m12_rows = [r for r in rows if r["group"] in ("M1", "M2")]
    lines.extend(
        [
            "## 3. Quét Fmax R2R (`M1 @ 6,500 ns` & `M2` dò biên trên `Default/Default po0`)",
            "",
            "| Nhóm | Variant | Chu kỳ (ns) | Fmax (MHz) | LUT | FF | WNS toàn TK | WNS R2R | WHS R2R | Levels | Datapath (ns) | Pass R2R | Đường găng (`start -> end`) |",
            "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|:---:|---|",
        ]
    )
    for r in m12_rows:
        p = float(r["period_ns"])
        lines.append(
            f"| {r['group']} | `{r['variant']}` | {r['period_ns']} | {1000.0 / p:.2f} | {r['lut']} | {r['ff']} | "
            f"{r['wns_all']:+.3f} | {r['wns_r2r']:+.3f} | {r['whs_r2r']:+.3f} | {r['r2r_levels']} | "
            f"{r['r2r_datapath_ns']:.3f} | {'PASS' if r['pass_r2r'] else 'FAIL'} | "
            f"`{r['r2r_start']}` → `{r['r2r_end']}` |"
        )

    m3_rows = [r for r in rows if r["group"] == "M3"]
    if m3_rows:
        p_m3 = m3_rows[0]["period_ns"]
        f_m3 = 1000.0 / float(p_m3)
        st_po0 = compute_wns_stats([r for r in m3_rows if int(r["physopt"]) == 0])
        st_po1 = compute_wns_stats([r for r in m3_rows if int(r["physopt"]) == 1])
        st_all = compute_wns_stats(m3_rows)
        by_po0 = {(r["place_dir"], r["route_dir"]): r for r in m3_rows if int(r["physopt"]) == 0}
        dluts = [
            r["lut"] - by_po0[(r["place_dir"], r["route_dir"])]["lut"]
            for r in m3_rows
            if int(r["physopt"]) == 1 and (r["place_dir"], r["route_dir"]) in by_po0
        ]
        dffs = [
            r["ff"] - by_po0[(r["place_dir"], r["route_dir"])]["ff"]
            for r in m3_rows
            if int(r["physopt"]) == 1 and (r["place_dir"], r["route_dir"]) in by_po0
        ]
        dlut_s = f"{statistics.mean(dluts):+.1f}" if dluts else "—"
        dff_s = f"{statistics.mean(dffs):+.1f}" if dffs else "—"

        lines.extend(
            [
                "",
                f"## 4. Độ ổn định đa chiến lược M3 của `mo4` tại `{p_m3} ns` (`{f_m3:.2f} MHz`)",
                "",
                "| `physopt` | Đạt / Tổng | Tỉ lệ đạt | WNS R2R Min (ns) | Median (ns) | Max (ns) | Std mẫu (ns) | ΔLUT TB vs po0 | ΔFF TB vs po0 |",
                "|:---:|---:|---:|---:|---:|---:|---:|---:|---:|",
            ]
        )
        for lbl, st, dl, df in (
            ("0", st_po0, "—", "—"),
            ("1", st_po1, dlut_s, dff_s),
            ("Tổng (0+1)", st_all, "—", "—"),
        ):
            rate = f"{100.0 * st['pass_rate']:.1f}%" if st["total"] else "—"
            std_s = f"{st['std']:.3f}" if st["std"] is not None else "—"
            lines.append(
                f"| {lbl} | {st['passed']}/{st['total']} | {rate} | "
                f"{st['min']:+.3f} | {st['median']:+.3f} | {st['max']:+.3f} | {std_s} | {dl} | {df} |"
            )

        lines.extend(
            [
                "",
                "| Place | Route | `po` | LUT | FF | WNS R2R | WHS R2R | Levels | Datapath (ns) | Pass R2R | Đường găng (`start -> end`) |",
                "|---|---|---:|---:|---:|---:|---:|---:|---:|:---:|---|",
            ]
        )
        for r in m3_rows:
            lines.append(
                f"| {r['place_dir']} | {r['route_dir']} | {r['physopt']} | {r['lut']} | {r['ff']} | "
                f"{r['wns_r2r']:+.3f} | {r['whs_r2r']:+.3f} | {r['r2r_levels']} | {r['r2r_datapath_ns']:.3f} | "
                f"{'PASS' if r['pass_r2r'] else 'FAIL'} | `{r['r2r_start']}` → `{r['r2r_end']}` |"
            )

    lines.extend(
        [
            "",
            "## 5. Kết quả kiểm tra Test Cases (`TC-01`..`TC-07`)",
            "",
            "| ID | Kiểm tra | Trạng thái | Chi tiết |",
            "|---|---|:---:|---|",
        ]
    )
    for tc in tcs:
        lines.append(f"| {tc['id']} | {tc['name']} | **{'PASS' if tc['pass'] else 'FAIL'}** | {tc['detail']} |")

    e_sav = (mo4_c["nj_per_mac_n12"] - macf_6p5["nj_per_mac_n12"]) / macf_6p5["nj_per_mac_n12"] * 100.0
    lines.extend(
        [
            "",
            "## 6. Phân tích động (TC-05 & TC-06)",
            "",
            f"- **TC-05 (`mo1` vs MAC-F 10 ns):** `mo1` đạt `{m0_by_v_lut(rows)} LUT` (`{extra['lut_delta_pct']:+.2f}%` vs 1.221), `{m0_by_v_ff(rows)} FF` (`{extra['ff_delta_pct']:+.2f}%` vs 781).",
            f"- **TC-06 (`mo4` vs MAC-F):** Thông lượng `mo4` tại `{mo4_c['fmax_r2r_mhz']:.2f} MHz` (`n=12`) đạt `{mo4_c['throughput_n12_mmac_s']:.2f} M MAC/s` "
            f"(**{extra['ratio_vs_6p5']:.2f}×** vs 6,5 ns; **{extra['ratio_vs_5p8']:.2f}×** vs S4 5,8 ns), năng lượng `{mo4_c['nj_per_mac_n12']:.3f} nJ/MAC` (`{e_sav:+.1f}%` vs MAC-F).",
            "",
        ]
    )
    path.write_text("\n".join(lines), encoding="utf-8")


def m0_by_v_lut(rows: list[dict]) -> int:
    r = next((x for x in rows if x["group"] in ("F5", "M0") and x["variant"] == "mo1"), None)
    return int(r["lut"]) if r else 0


def m0_by_v_ff(rows: list[dict]) -> int:
    r = next((x for x in rows if x["group"] in ("F5", "M0") and x["variant"] == "mo1"), None)
    return int(r["ff"]) if r else 0


def write_summary_md_plan6(
    *,
    path: Path,
    out_root: Path,
    rows: list[dict],
    comp_rows: list[dict],
    m0_power: dict[str, dict],
    m0_hier: dict[str, dict],
    tcs: list[dict],
    publish_rule: dict,
    plan3_deltas: list[dict],
    f1_extra: dict,
    sweep_meta: dict,
    t9_path: Path,
    fp32_dir: Path,
    plan3_csv: Path,
) -> None:
    vivado_ver = next((r["vivado_version"] for r in rows if r.get("vivado_version")), "Vivado v2026.1")
    f1_st = publish_rule["f1_stats"]
    f2_st = publish_rule["f2_stats"]
    f3_st = publish_rule["f3_stats"]
    by_label = {c["label"]: c for c in comp_rows}
    macf_6p5 = by_label["MAC-F gốc (mốc 6,5 ns)"]
    macf_5p8 = by_label["MAC-F gốc (S4 5,8 ns)"]
    mo4_c = by_label["`mo4` (LANES=4)"]

    lines = [
        "# Tổng hợp Plan 6 (Signoff `1b4`): PPA, Fmax R2R, Công suất & Thông lượng `posit_mac_f_mo` (`LANES = 1/2/4`)",
        "",
        f"- Ngày tạo: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"- Thư mục bằng chứng: `{out_root.relative_to(REPO_ROOT).as_posix()}`",
        f"- Công cụ & hợp đồng: `{vivado_ver}`, part `xc7a35tcpg236-1`, OOC, `-max_dsp 0 -max_bram 0`, `general.maxThreads 4`, `io_mode A`",
        "- Tiêu chí timing & công suất: **R2R** (`REG2REG_CLK_SETUP` / `REG2REG_CLK_HOLD`), công suất vectorless mặc định ở **100 MHz** trên checkpoint `10,000 ns` (`F5`) sau route",
        f"- Nguồn T9 (giao dịch/chu kỳ): `{t9_path.relative_to(REPO_ROOT).as_posix()}`",
        f"- Nguồn tham chiếu MAC-F & Xilinx FP32: `{fp32_dir.relative_to(REPO_ROOT).as_posix()}`",
        f"- Nguồn đối chiếu Plan 3 (Mốc 2): `{plan3_csv.relative_to(REPO_ROOT).as_posix()}`",
        "",
        "## 1. Kết luận §3.4 cho `mo4` (do script tính tự động)",
        "",
        f"- **Kết luận công bố:** {publish_rule['statement']}",
        f"- **Tỉ lệ đạt theo mức:** `k1` (`F1 @ 5,000 ns`) = **{publish_rule['k1']}/{publish_rule['n1']}**; "
        f"`k2` (`F2 @ 5,200 ns`) = **{publish_rule['k2']}/{publish_rule['n2']}**; "
        f"`k3` (`F3 @ 5,400 ns`) = **{publish_rule['k3']}/{publish_rule['n3']}** "
        f"(trạng thái F3: `{sweep_meta.get('f3_reason', 'N/A')}`).",
        f"- **Thống kê `WNS R2R` của `F1` (`5,000 ns`, `po0`):** min = `{f1_st['min']:+.3f} ns`, "
        f"trung vị = `{f1_st['median']:+.4f} ns`, max = `{f1_st['max']:+.3f} ns`, "
        f"độ lệch chuẩn mẫu = `{f1_st['std']:.4f} ns`.",
        f"- **Mức đảm bảo mọi chiến lược:** `{publish_rule['guaranteed_label']}`.",
        "",
        "## 2. Bảng so sánh PPA tổng hợp (Mốc 1b4 signoff vs MAC-F & Xilinx FP32)",
        "",
        "> Công thức: `Thông lượng = f × GD/chu kỳ`; `nJ/MAC = P_dyn / (100 MHz × GD/chu kỳ)`; `LUT×ns/MAC = LUT × (1000 / f) / GD/chu kỳ`.",
        "",
        "| Lõi | LUT | FF | DSP | Fmax R2R đã kiểm chứng | GD/chu kỳ (`n=12` / `n rnd`) | Thông lượng luồng độc lập (`M MAC/s`, `n=12` / `rnd`) | `P_dyn` @100 MHz (mW) | `nJ/MAC` (`n=12` / `rnd`) | `LUT×ns/MAC` (`n=12` / `rnd`) |",
        "|---|---:|---:|---:|---|---|---|---|---|---|",
    ]

    for c in comp_rows:
        is_fp32 = c["label"].startswith("Xilinx FP32")
        gd_str = "1,0000 (II=1)" if is_fp32 else f"{c['tx_per_cyc_n12']:.4f} / {c['tx_per_cyc_rnd']:.4f}"
        tp_str = (
            f"**{c['throughput_n12_mmac_s']:.2f}**"
            if is_fp32
            else f"**{c['throughput_n12_mmac_s']:.2f}** / {c['throughput_rnd_mmac_s']:.2f}"
        )
        nj_str = (
            f"{c['nj_per_mac_n12']:.3f}"
            if is_fp32
            else f"{c['nj_per_mac_n12']:.3f} / {c['nj_per_mac_rnd']:.3f}"
        )
        lns_str = (
            f"{c['lut_ns_per_mac_n12']:,.0f}"
            if is_fp32
            else f"{c['lut_ns_per_mac_n12']:,.0f} / {c['lut_ns_per_mac_rnd']:,.0f}"
        )
        fmax_str = f"{c['fmax_r2r_mhz']:.2f} MHz ({c['fmax_note']})"
        lines.append(
            f"| {c['label']} | {c['lut']:,} | {c['ff']:,} | {c['dsp']} | {fmax_str} | "
            f"{gd_str} | {tp_str} | {c['p_dyn_100mhz_mw']:.1f} | {nj_str} | {lns_str} |"
        )

    lines.extend(["", "### Nguồn từng ô trong bảng so sánh", ""])
    for c in comp_rows:
        lines.append(f"- **{c['label']}:** {c['source_note']}.")

    if plan3_deltas:
        lines.extend(
            [
                "",
                "### So sánh với Plan 3 (Mốc 2, trước tối ưu 200 MHz)",
                "",
                "| Variant | LUT (P3 → P6) | ΔLUT | FF (P3 → P6) | ΔFF | Fmax R2R (MHz) | Thông lượng `n=12` (`M MAC/s`) | ΔThông lượng | `P_dyn` (mW) | `nJ/MAC` `n=12` | Δ`nJ/MAC` |",
                "|---|---|---|---|---|---|---|---:|---:|---:|---:|",
            ]
        )
        for d in plan3_deltas:
            lines.append(
                f"| `{d['variant']}` | {d['p3_lut']:,} → {d['cur_lut']:,} | {d['d_lut']:+d} ({d['d_lut_pct']:+.2f}%) | "
                f"{d['p3_ff']:,} → {d['cur_ff']:,} | {d['d_ff']:+d} ({d['d_ff_pct']:+.2f}%) | "
                f"{d['p3_fmax']:.2f} → {d['cur_fmax']:.2f} ({d['d_fmax']:+.2f}) | "
                f"{d['p3_tp_n12']:.2f} → {d['cur_tp_n12']:.2f} | {d['d_tp_n12']:+.2f} ({d['d_tp_n12_pct']:+.2f}%) | "
                f"{d['p3_pdyn']:.1f} → {d['cur_pdyn']:.1f} | {d['p3_nj_n12']:.4f} → {d['cur_nj_n12']:.4f} | "
                f"{d['d_nj_n12']:+.4f} ({d['d_nj_n12_pct']:+.2f}%) |"
            )

    ratio_6p5 = mo4_c["throughput_n12_mmac_s"] / macf_6p5["throughput_n12_mmac_s"]
    ratio_5p8 = mo4_c["throughput_n12_mmac_s"] / macf_5p8["throughput_n12_mmac_s"]
    ratio_rnd_5p8 = mo4_c["throughput_rnd_mmac_s"] / macf_5p8["throughput_rnd_mmac_s"]
    e_vs_macf = (mo4_c["nj_per_mac_n12"] - macf_6p5["nj_per_mac_n12"]) / macf_6p5["nj_per_mac_n12"] * 100.0
    lines.extend(
        [
            "",
            f"- **Tóm tắt so với MAC-F gốc:** `mo4` tại `{mo4_c['fmax_r2r_mhz']:.2f} MHz` đạt "
            f"`{mo4_c['throughput_n12_mmac_s']:.2f} M MAC/s` (`n=12`, **{ratio_6p5:.2f}×** vs mốc 6,5 ns, "
            f"**{ratio_5p8:.2f}×** vs S4 5,8 ns) và `{mo4_c['throughput_rnd_mmac_s']:.2f} M MAC/s` (`rnd`, **{ratio_rnd_5p8:.2f}×** vs S4 5,8 ns); "
            f"năng lượng `n=12` = `{mo4_c['nj_per_mac_n12']:.4f} nJ/MAC` (`{e_vs_macf:+.2f}%` vs MAC-F `{macf_6p5['nj_per_mac_n12']:.4f} nJ/MAC`).",
            "",
            "## 3. Tài nguyên F5 (`10,000 ns`), Công suất 100 MHz & Bảng LUT/FF theo cấp",
            "",
            "| Variant | LUT (10 ns) | FF (10 ns) | ΔLUT vs MAC-F | ΔFF vs MAC-F | DSP | BRAM | `mul_iter_core` | `P_dyn` @100 MHz (W) | Static (W) | Confidence |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|:---:|",
        ]
    )
    f5_rows = [r for r in rows if r["group"] in ("F5", "M0")]
    for r in f5_rows:
        v = r["variant"]
        pw = m0_power[v]
        hr = m0_hier[v]
        dlut = (r["lut"] - MAC_F_10NS_REFS["lut"]) / MAC_F_10NS_REFS["lut"] * 100.0
        dff = (r["ff"] - MAC_F_10NS_REFS["ff"]) / MAC_F_10NS_REFS["ff"] * 100.0
        lines.append(
            f"| `{v}` | {r['lut']} | {r['ff']} | {dlut:+.2f}% | {dff:+.2f}% | "
            f"{r['dsp']} | {r['bram']} | {hr['mul_core_count']} | {pw['dynamic_w']:.3f} ({pw['p_dyn_mw']:.1f} mW) | "
            f"{pw['static_w']:.3f} | {pw['confidence']} |"
        )

    lines.extend(["", "### Chi tiết phân cấp submodule (`u_wrapper`) ở F5 (`10,000 ns`)", ""])
    for v in ("mo4", "mo1", "mo2"):
        sub_items = m0_hier[v]["submodules"]
        lines.append(f"#### `{v}` (`mul_iter_core_mo` instances = {m0_hier[v]['mul_core_count']})")
        lines.append("")
        lines.append("| Instance | Module | Total LUTs | FFs |")
        lines.append("|---|---|---:|---:|")
        for inst_name, mod_name, luts, ffs in sub_items:
            lines.append(f"| `{inst_name}` | `{mod_name}` | {luts} | {ffs} |")
        lines.append("")

    # Section 4: F1 / F2 / F3 multi-strategy
    lines.extend(["## 4. Kết quả đa chiến lược `F1` (`5,000 ns`), `F2` (`5,200 ns`)" + (" & `F3` (`5,400 ns`)" if f3_st["total"] else ""), ""])
    lines.extend(
        [
            "| Nhóm | Chu kỳ (ns) | Đạt / Tổng | Tỉ lệ đạt | WNS R2R Min (ns) | Median (ns) | Max (ns) | Std mẫu (ns) |",
            "|---|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for grp_lbl, p_lbl, st in (("F1", "5.000", f1_st), ("F2", "5.200", f2_st), ("F3", "5.400", f3_st)):
        if st["total"] == 0:
            continue
        lines.append(
            f"| {grp_lbl} | {p_lbl} | {st['passed']}/{st['total']} | {100.0 * st['pass_rate']:.1f}% | "
            f"{st['min']:+.3f} | {st['median']:+.4f} | {st['max']:+.3f} | {st['std']:.4f} |"
        )

    f123_rows = [r for r in rows if r["group"] in ("F1", "F2", "F3")]
    lines.extend(
        [
            "",
            "| Nhóm | Chu kỳ | Place | Route | LUT | FF | WNS toàn TK | WNS R2R | WHS R2R | Levels | Datapath (ns) | Pass R2R | Đường găng (`start -> end`) |",
            "|---|---:|---|---|---:|---:|---:|---:|---:|---:|---:|:---:|---|",
        ]
    )
    for r in f123_rows:
        lines.append(
            f"| {r['group']} | {r['period_ns']} | {r['place_dir']} | {r['route_dir']} | {r['lut']} | {r['ff']} | "
            f"{r['wns_all']:+.3f} | {r['wns_r2r']:+.3f} | {r['whs_r2r']:+.3f} | {r['r2r_levels']} | "
            f"{r['r2r_datapath_ns']:.3f} | {'PASS' if r['pass_r2r'] else 'FAIL'} | "
            f"`{r['r2r_start']}` → `{r['r2r_end']}` |"
        )

    lines.extend(["", "### Thống kê đường găng F1 (`TC-I`)", ""])
    rep_pairs = f1_extra.get("repeated_pairs", [])
    if rep_pairs:
        for s, e, cnt in rep_pairs:
            lines.append(f"- Lặp **{cnt}/8** lần: `{s}` → `{e}`")
    else:
        lines.append("- Không có cặp `start → end` nào xuất hiện ≥ 2 lần trong F1 (8/8 đường găng phân tán ở 2–5 mức logic).")

    # Section 5: F4 & F0
    f04_rows = [r for r in rows if r["group"] in ("F0", "F4")]
    lines.extend(
        [
            "",
            "## 5. Kết quả `F0` (kiểm runner) & `F4` (Fmax đơn điệu `mo1`, `mo2` trên `Default/Default po0`)",
            "",
            "| Nhóm | Variant | Chu kỳ (ns) | Fmax (MHz) | LUT | FF | WNS toàn TK | WNS R2R | WHS R2R | Levels | Datapath (ns) | Pass R2R | Đường găng (`start -> end`) |",
            "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|:---:|---|",
        ]
    )
    for r in f04_rows:
        p = float(r["period_ns"])
        lines.append(
            f"| {r['group']} | `{r['variant']}` | {r['period_ns']} | {1000.0 / p:.2f} | {r['lut']} | {r['ff']} | "
            f"{r['wns_all']:+.3f} | {r['wns_r2r']:+.3f} | {r['whs_r2r']:+.3f} | {r['r2r_levels']} | "
            f"{r['r2r_datapath_ns']:.3f} | {'PASS' if r['pass_r2r'] else 'FAIL'} | "
            f"`{r['r2r_start']}` → `{r['r2r_end']}` |"
        )

    for v in ("mo1", "mo2"):
        finfo = select_monotonic_fmax(v, rows)
        lines.append(f"- **Fmax đã kiểm chứng `{v}`:** `{finfo['fmax_mhz']:.2f} MHz` (`{finfo['note']}`, `non_monotonic={finfo['non_monotonic']}`).")

    lines.extend(
        [
            "",
            "## 6. Kết quả kiểm tra Plan 6 Test Cases (`TC-D`..`TC-K`)",
            "",
            "| ID | Kiểm tra | Trạng thái | Chi tiết |",
            "|---|---|:---:|---|",
        ]
    )
    for tc in tcs:
        lines.append(f"| {tc['id']} | {tc['name']} | **{'PASS' if tc['pass'] else 'FAIL'}** | {tc['detail']} |")
    lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def summarize_directory(
    *,
    out_root: Path,
    t9_summary: Path = DEFAULT_T9_SUMMARY,
    fp32_dir: Path = DEFAULT_FP32_DIR,
    plan3_csv: Path = DEFAULT_PLAN3_CSV,
    repro_csv: Path = DEFAULT_REPRO_CSV,
) -> tuple[list[dict], list[dict]]:
    rows = _collect_all_rows_with_group(out_root)
    src_record = json.loads((out_root / "source_sha256.json").read_text(encoding="utf-8"))
    meta_path = out_root / "sweep_meta.json"
    sweep_meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.is_file() else {}

    m0_power: dict[str, dict] = {}
    m0_hier: dict[str, dict] = {}
    for v in ("mo1", "mo2", "mo4"):
        run_dir = out_root / f"{v}_10p000_A_Default_Default_po0"
        m0_power[v] = parse_power_report(run_dir / "power_100mhz.rpt")
        hier_path = run_dir / "util_hier.rpt"
        inst_path = run_dir / "mul_core_instances.txt"
        hier_rows = parse_hier_utilization(hier_path)
        cnt, matched = count_mul_core_instances(hier_path, inst_path)
        m0_hier[v] = {
            "mul_core_count": cnt,
            "mul_core_rows": matched,
            "submodules": _fmt_submod_summary(hier_rows),
        }

    t9_data = parse_t9_summary(t9_summary)
    baselines = parse_fp32_baselines(fp32_dir)
    comp_rows = build_comparison_rows(rows=rows, m0_power=m0_power, t9_data=t9_data, baselines=baselines)

    write_comparison_csv(out_root / "comparison.csv", comp_rows)
    build_manifest(out_root, sha256_file(out_root / "source_sha256.json"))

    if _is_plan6_rows(rows):
        publish_rule = apply_publish_rule(rows)
        plan3_deltas = _compute_plan3_deltas(comp_rows, plan3_csv)
        tcs, f1_extra = evaluate_plan6_test_cases(
            rows=rows,
            out_root=out_root,
            src_record=src_record,
            m0_hier=m0_hier,
            comp_rows=comp_rows,
            publish_rule=publish_rule,
            plan3_deltas=plan3_deltas,
            repro_csv=repro_csv,
        )
        write_summary_md_plan6(
            path=out_root / "summary.md",
            out_root=out_root,
            rows=rows,
            comp_rows=comp_rows,
            m0_power=m0_power,
            m0_hier=m0_hier,
            tcs=tcs,
            publish_rule=publish_rule,
            plan3_deltas=plan3_deltas,
            f1_extra=f1_extra,
            sweep_meta=sweep_meta,
            t9_path=t9_summary,
            fp32_dir=fp32_dir,
            plan3_csv=plan3_csv,
        )
    else:
        tcs, extra = evaluate_plan3_test_cases(
            rows=rows,
            out_root=out_root,
            src_record=src_record,
            m0_power=m0_power,
            m0_hier=m0_hier,
            comp_rows=comp_rows,
        )
        write_summary_md(
            path=out_root / "summary.md",
            out_root=out_root,
            rows=rows,
            comp_rows=comp_rows,
            m0_power=m0_power,
            m0_hier=m0_hier,
            tcs=tcs,
            extra=extra,
            t9_path=t9_summary,
            fp32_dir=fp32_dir,
        )
    return comp_rows, tcs


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--t9-summary", type=Path, default=DEFAULT_T9_SUMMARY)
    parser.add_argument("--fp32-dir", type=Path, default=DEFAULT_FP32_DIR)
    parser.add_argument("--plan3-csv", type=Path, default=DEFAULT_PLAN3_CSV)
    parser.add_argument("--repro-csv", type=Path, default=DEFAULT_REPRO_CSV)
    args = parser.parse_args()

    out_root = args.out_dir.resolve()
    comp_rows, tcs = summarize_directory(
        out_root=out_root,
        t9_summary=args.t9_summary.resolve(),
        fp32_dir=args.fp32_dir.resolve(),
        plan3_csv=args.plan3_csv.resolve(),
        repro_csv=args.repro_csv.resolve(),
    )

    print("=== COMPARISON SUMMARY ===")
    for c in comp_rows:
        print(
            f"{c['label']}: LUT={c['lut']} FF={c['ff']} DSP={c['dsp']} "
            f"Fmax={c['fmax_r2r_mhz']:.2f}MHz TP_n12={c['throughput_n12_mmac_s']:.2f}M/s "
            f"Pdyn={c['p_dyn_100mhz_mw']:.1f}mW E_n12={c['nj_per_mac_n12']:.3f}nJ/MAC "
            f"AT_n12={c['lut_ns_per_mac_n12']:.1f}"
        )

    is_plan6 = any(tc["id"].startswith("TC-D") or tc["id"].startswith("TC-E") for tc in tcs)
    print(f"\n=== {'PLAN 6' if is_plan6 else 'PLAN 3'} TEST CASES ===")
    must_pass = (
        {"TC-D", "TC-E", "TC-F", "TC-G", "TC-H", "TC-I", "TC-J", "TC-K"}
        if is_plan6
        else {"TC-01", "TC-02", "TC-03", "TC-04", "TC-07"}
    )
    hard_fail = False
    for tc in tcs:
        st = "PASS" if tc["pass"] else "FAIL"
        print(f"{tc['id']} [{st}] {tc['name']}: {tc['detail']}")
        if tc["id"] in must_pass and not tc["pass"]:
            hard_fail = True

    return 1 if hard_fail else 0


if __name__ == "__main__":
    raise SystemExit(main())
