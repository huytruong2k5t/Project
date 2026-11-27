#!/usr/bin/env python3
"""Summarize Plan 10 M1 whole-design Fmax sweep (G0, G1, G2, G3) for posit_mac_f_mo."""

from __future__ import annotations

import argparse
from collections import Counter
import csv
from datetime import datetime
import json
from pathlib import Path
import sys

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from run_fmax_sweep import (  # noqa: E402
    REPO_ROOT,
    build_manifest,
    parse_drc_errors,
    parse_metrics_file,
    parse_route_status,
    parse_utilization,
    sha256_file,
    write_json,
)
from run_pnr_sweep import (  # noqa: E402
    G0_REF,
    compute_wns_stats,
    load_summary_csv,
    parse_clock_and_io_contract,
    verify_plan10_g0_row,
    verify_source_freeze,
)

MAC_F_WHOLE_DESIGN_REF = {
    "label": "MAC-F (`posit_mac_f`)",
    "period_ns": 7.000,
    "fmax_mhz": 142.857,  # 1000 / 7.0 -> 142.9 MHz in Plan 10 report
    "wns_all": 0.045,
    "config": "Default/Default, io_mode=A",
}

PATH_TYPES = ("in→out", "in→reg", "reg→out", "reg→reg")


def is_pass_whole_design(row: dict) -> bool:
    """Whole-design closure requires ALL_SETUP >= 0, REG2REG_CLK_SETUP >= 0, Hold >= 0, clean route/DRC/DSP/BRAM."""
    wns_all = float(row["wns_all"])
    wns_r2r = float(row["wns_r2r"])
    whs_all = float(row.get("whs_all", row.get("whs", 0.0)))
    whs_r2r = float(row.get("whs_r2r", whs_all))
    unrouted = int(row.get("unrouted_nets", 0))
    drc = int(row.get("drc_errors", 0))
    dsp = int(row.get("dsp", 0))
    bram = int(row.get("bram", 0))
    return (
        (wns_all >= 0.0)
        and (wns_r2r >= 0.0)
        and (whs_all >= 0.0)
        and (whs_r2r >= 0.0)
        and (unrouted == 0)
        and (drc == 0)
        and (dsp == 0)
        and (bram == 0)
    )


def classify_path_type(start_pin: str, end_pin: str) -> str:
    """Classify a Vivado timing path as in->out, in->reg, reg->out, or reg->reg."""
    start_is_port = "/" not in start_pin.strip()
    end_is_port = "/" not in end_pin.strip()
    if start_is_port and end_is_port:
        return "in→out"
    if start_is_port:
        return "in→reg"
    if end_is_port:
        return "reg→out"
    return "reg→reg"


def _is_g1_or_g3_row(row: dict, variant: str) -> bool:
    if "variant" in row and row["variant"] != variant:
        return False
    if "io_mode" in row and row["io_mode"] != "A":
        return False
    if "place_dir" in row and row["place_dir"] != "Default":
        return False
    if "route_dir" in row and row["route_dir"] != "Default":
        return False
    if "physopt" in row and int(row["physopt"]) != 0:
        return False
    if variant == "mo4" and float(row["period_ns"]) < 6.0 - 1e-9:
        return False
    return True


def select_monotonic_p_star(rows: list[dict], variant: str = "mo4") -> dict:
    """Select smallest period P* where P* and all slower periods pass whole-design timing."""
    cands = [r for r in rows if _is_g1_or_g3_row(r, variant)]
    cands.sort(key=lambda r: float(r["period_ns"]))
    if not cands:
        return {
            "variant": variant,
            "p_star_ns": None,
            "fmax_mhz": None,
            "non_monotonic": False,
            "note": "không có dữ liệu",
            "passed_periods": [],
            "failed_periods": [],
        }

    passes = [is_pass_whole_design(r) for r in cands]
    non_monotonic = any(
        passes[j] and not passes[k]
        for j in range(len(cands))
        for k in range(j + 1, len(cands))
    )

    p_star_ns: float | None = None
    for i in range(len(cands)):
        if all(passes[i:]):
            p_star_ns = round(float(cands[i]["period_ns"]), 3)
            break

    passed_periods = [round(float(r["period_ns"]), 3) for r, ok in zip(cands, passes) if ok]
    failed_periods = [round(float(r["period_ns"]), 3) for r, ok in zip(cands, passes) if not ok]
    return {
        "variant": variant,
        "p_star_ns": p_star_ns,
        "fmax_mhz": (1000.0 / p_star_ns) if p_star_ns is not None else None,
        "non_monotonic": non_monotonic,
        "note": "không đơn điệu" if non_monotonic else "đơn điệu",
        "passed_periods": passed_periods,
        "failed_periods": failed_periods,
    }


def _match_g2_rows_for_period(g2_rows: list[dict], target_period: float) -> list[dict]:
    out = []
    for r in g2_rows:
        if r.get("variant", "mo4") != "mo4":
            continue
        if r.get("io_mode", "A") != "A":
            continue
        if int(r.get("physopt", 0)) != 0:
            continue
        # Exclude G1 Default/Default rows if combined list is passed
        if r.get("place_dir") == "Default" and r.get("route_dir") == "Default":
            continue
        if abs(float(r["period_ns"]) - target_period) < 1e-6:
            out.append(r)
    return out


def apply_whole_design_publish_rule(p_star: float | None, g2_rows: list[dict]) -> dict:
    """Apply Plan 10 §5 step 2 publication rules on G2 (P* and P*+0.2 ns), requiring exact 8+8 runs."""
    if p_star is None:
        return {
            "status": "UNDEFINED",
            "exit_code": 1,
            "p_star_ns": None,
            "p_next_ns": None,
            "k_p_star": 0,
            "n_p_star": 0,
            "k_p_next": 0,
            "n_p_next": 0,
            "published_period_ns": None,
            "published_fmax_mhz": None,
            "published_k": 0,
            "guaranteed_period_ns": None,
            "guaranteed_fmax_mhz": None,
            "guaranteed_label": "chưa xác định",
            "statement": "Fmax toàn TK của `mo4`: chưa xác định (không tìm thấy điểm đạt P*)",
        }

    p_star = round(float(p_star), 3)
    p_next = round(p_star + 0.2, 3)
    rows_p = _match_g2_rows_for_period(g2_rows, p_star)
    rows_next = _match_g2_rows_for_period(g2_rows, p_next)

    k_p = sum(1 for r in rows_p if is_pass_whole_design(r))
    k_next = sum(1 for r in rows_next if is_pass_whole_design(r))

    if len(rows_p) != 8 or len(rows_next) != 8:
        reason = (
            f"Số lượt G2 không hợp lệ (cần đúng 8 lượt io_mode=A, physopt=0 ở mỗi chu kỳ; "
            f"nhận được n({p_star:.3f})={len(rows_p)}/8, n({p_next:.3f})={len(rows_next)}/8)"
        )
        return {
            "status": "INVALID_COUNT",
            "exit_code": 1,
            "p_star_ns": p_star,
            "p_next_ns": p_next,
            "k_p_star": k_p,
            "n_p_star": len(rows_p),
            "k_p_next": k_next,
            "n_p_next": len(rows_next),
            "published_period_ns": None,
            "published_fmax_mhz": None,
            "published_k": 0,
            "guaranteed_period_ns": None,
            "guaranteed_fmax_mhz": None,
            "guaranteed_label": "chưa xác định",
            "statement": f"LỖI ĐỦ MẪU G2: {reason}",
        }

    f_p = 1000.0 / p_star
    f_next = 1000.0 / p_next

    if k_p == 8:
        return {
            "status": "DEFINED",
            "exit_code": 0,
            "p_star_ns": p_star,
            "p_next_ns": p_next,
            "k_p_star": k_p,
            "n_p_star": len(rows_p),
            "k_p_next": k_next,
            "n_p_next": len(rows_next),
            "published_period_ns": p_star,
            "published_fmax_mhz": f_p,
            "published_k": k_p,
            "guaranteed_period_ns": p_star,
            "guaranteed_fmax_mhz": f_p,
            "guaranteed_label": f"{f_p:.1f} MHz ({p_star:.1f} ns, {k_p}/8)",
            "statement": f"Fmax toàn TK của `mo4` ≥ {f_p:.1f} MHz ({p_star:.1f} ns), đạt 8/8 chiến lược",
        }

    if k_p in (6, 7):
        guar_ok = (len(rows_next) == 8 and k_next == 8)
        guar_period = p_next if guar_ok else None
        guar_fmax = f_next if guar_ok else None
        guar_label = f"{f_next:.1f} MHz ({p_next:.1f} ns, 8/8)" if guar_ok else "chưa xác định"
        stmt = (
            f"Fmax toàn TK của `mo4` đạt {f_p:.1f} MHz ({p_star:.1f} ns) ở {k_p}/8 chiến lược; "
            f"mức đảm bảo 8/8 là {guar_label}"
        )
        return {
            "status": "DEFINED",
            "exit_code": 0,
            "p_star_ns": p_star,
            "p_next_ns": p_next,
            "k_p_star": k_p,
            "n_p_star": len(rows_p),
            "k_p_next": k_next,
            "n_p_next": len(rows_next),
            "published_period_ns": p_star,
            "published_fmax_mhz": f_p,
            "published_k": k_p,
            "guaranteed_period_ns": guar_period,
            "guaranteed_fmax_mhz": guar_fmax,
            "guaranteed_label": guar_label,
            "statement": stmt,
        }

    if k_p <= 5 and k_next >= 6:
        guar_ok = (len(rows_next) == 8 and k_next == 8)
        guar_period = p_next if guar_ok else None
        guar_fmax = f_next if guar_ok else None
        guar_label = f"{f_next:.1f} MHz ({p_next:.1f} ns, 8/8)" if guar_ok else "chưa xác định"
        stmt = (
            f"Fmax toàn TK của `mo4` hạ về {f_next:.1f} MHz ({p_next:.1f} ns), đạt {k_next}/8 chiến lược "
            f"(ở {p_star:.1f} ns chỉ đạt {k_p}/8)"
        )
        return {
            "status": "DEFINED",
            "exit_code": 0,
            "p_star_ns": p_star,
            "p_next_ns": p_next,
            "k_p_star": k_p,
            "n_p_star": len(rows_p),
            "k_p_next": k_next,
            "n_p_next": len(rows_next),
            "published_period_ns": p_next,
            "published_fmax_mhz": f_next,
            "published_k": k_next,
            "guaranteed_period_ns": guar_period,
            "guaranteed_fmax_mhz": guar_fmax,
            "guaranteed_label": guar_label,
            "statement": stmt,
        }

    return {
        "status": "UNDEFINED",
        "exit_code": 1,
        "p_star_ns": p_star,
        "p_next_ns": p_next,
        "k_p_star": k_p,
        "n_p_star": len(rows_p),
        "k_p_next": k_next,
        "n_p_next": len(rows_next),
        "published_period_ns": None,
        "published_fmax_mhz": None,
        "published_k": 0,
        "guaranteed_period_ns": None,
        "guaranteed_fmax_mhz": None,
        "guaranteed_label": "chưa xác định",
        "statement": (
            f"Fmax toàn TK của `mo4`: chưa xác định (G2 đạt {k_p}/8 @ {p_star:.1f} ns "
            f"và {k_next}/8 @ {p_next:.1f} ns, đều <= 5/8)"
        ),
    }


def _enrich_rows_from_run_dirs(out_dir: Path, rows: list[dict]) -> list[dict]:
    enriched: list[dict] = []
    for r in rows:
        run_id = f"{r['variant']}_{r['period_ns'].replace('.', 'p')}_{r['io_mode']}_{r['place_dir']}_{r['route_dir']}_po{r['physopt']}"
        rdir = out_dir / run_id
        exec_json = rdir / "execution.json"
        metrics_txt = rdir / "route_metrics.txt"
        group = r.get("group", "")
        if not group and exec_json.is_file():
            group = json.loads(exec_json.read_text(encoding="utf-8")).get("group", "")
        if not group:
            if r["variant"] in ("mo1", "mo2"):
                group = "G3"
            elif r["period_ns"] == "5.000" and r["place_dir"] == "Default" and r["route_dir"] == "Explore":
                group = "G0"
            elif r["place_dir"] == "Default" and r["route_dir"] == "Default":
                group = "G1"
            else:
                group = "G2"

        all_start = r.get("all_start", "")
        all_end = r.get("all_end", "")
        all_levels = r.get("all_levels")
        all_datapath = r.get("all_datapath_ns")
        if metrics_txt.is_file():
            m = parse_metrics_file(metrics_txt)
            all_sec = m.get("ALL_SETUP", {})
            if "EMPTY" not in all_sec:
                all_start = all_sec.get("start", "")
                all_end = all_sec.get("end", "")
                all_levels = int(all_sec["levels"]) if "levels" in all_sec else None
                all_datapath = float(all_sec["datapath"]) if "datapath" in all_sec else None
        clk_ok, clk_msg = parse_clock_and_io_contract(rdir, r["period_ns"], r["io_mode"]) if rdir.is_dir() else (False, "missing dir")
        path_type = classify_path_type(all_start, all_end) if (all_start or all_end) else "unknown"
        pass_wd = is_pass_whole_design(r)
        enriched.append(
            {
                **r,
                "run_id": run_id,
                "group": group,
                "all_start": all_start,
                "all_end": all_end,
                "all_levels": all_levels,
                "all_datapath_ns": all_datapath,
                "all_path_type": path_type,
                "clk_ok": clk_ok,
                "clk_msg": clk_msg,
                "pass_wd": pass_wd,
            }
        )
    return enriched


def summarize_whole_design(out_dir: Path) -> tuple[dict, int]:
    summary_csv = out_dir / "summary.csv"
    if not summary_csv.is_file():
        raise FileNotFoundError(f"Missing summary.csv in {out_dir}")

    meta_path = out_dir / "sweep_meta.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.is_file() else {}

    raw_rows = load_summary_csv(summary_csv)
    rows = _enrich_rows_from_run_dirs(out_dir, raw_rows)

    g0_rows = [r for r in rows if r["group"] == "G0"]
    g1_rows = [r for r in rows if r["group"] == "G1"]
    g2_rows = [r for r in rows if r["group"] == "G2"]
    g3_rows = [r for r in rows if r["group"] == "G3"]

    # M1-A: No 5.0 ns in G1 + G0 matches signoff
    g1_has_5ns = any(abs(float(r["period_ns"]) - 5.0) < 1e-6 for r in g1_rows)
    g0_row = g0_rows[0] if g0_rows else next((r for r in rows if r["run_id"] == "mo4_5p000_A_Default_Explore_po0"), None)
    g0_ok, g0_msg = verify_plan10_g0_row(g0_row)
    m1a_ok = (not g1_has_5ns) and g0_ok
    m1a_detail = f"G1 has 5.0ns={g1_has_5ns}; G0 signoff check: {g0_msg}"

    # M1-B: Clean route/DRC/DSP=0/BRAM=0/clock+IO contract across all runs
    bad_m1b = [
        r["run_id"]
        for r in rows
        if r["dsp"] != 0 or r["bram"] != 0 or r["unrouted_nets"] != 0 or r["drc_errors"] != 0 or not r["clk_ok"]
    ]
    m1b_ok = len(rows) > 0 and len(bad_m1b) == 0
    m1b_detail = (
        f"Tất cả {len(rows)}/{len(rows)} lượt đạt DSP=0, BRAM=0, unrouted=0, DRC=0, đúng clock/IO contract"
        if m1b_ok
        else f"Vi phạm M1-B ở {len(bad_m1b)} lượt: {bad_m1b[:5]}"
    )

    sel_mo4 = select_monotonic_p_star(g1_rows, variant="mo4")
    sel_mo1 = select_monotonic_p_star(g3_rows, variant="mo1")
    sel_mo2 = select_monotonic_p_star(g3_rows, variant="mo2")

    p_star = sel_mo4["p_star_ns"]
    publish = apply_whole_design_publish_rule(p_star, g2_rows)
    m1c_ok = (
        publish["status"] == "DEFINED"
        and publish["exit_code"] == 0
        and (sel_mo1["p_star_ns"] is not None or len(g3_rows) == 0)
    )

    # WNS_all stats across G2 periods
    g2_stats_by_period: dict[str, dict] = {}
    if p_star is not None:
        for p in (round(p_star, 3), round(p_star + 0.2, 3)):
            sub = _match_g2_rows_for_period(g2_rows, p)
            if sub:
                wns_vals = [float(r["wns_all"]) for r in sub]
                pass_cnt = sum(1 for r in sub if r["pass_wd"])
                g2_stats_by_period[f"{p:.3f}"] = {
                    "period_ns": p,
                    "fmax_mhz": 1000.0 / p,
                    "passed": pass_cnt,
                    "total": len(sub),
                    "wns_all_min": min(wns_vals),
                    "wns_all_median": sorted(wns_vals)[len(wns_vals) // 2] if len(wns_vals) % 2 == 1 else 0.5 * (sorted(wns_vals)[len(wns_vals) // 2 - 1] + sorted(wns_vals)[len(wns_vals) // 2]),
                    "wns_all_max": max(wns_vals),
                }

    # M1-D: Critical paths on G2 runs
    g2_type_counts = Counter(r["all_path_type"] for r in g2_rows)
    g2_pair_counts = Counter((r["all_path_type"], r["all_start"], r["all_end"]) for r in g2_rows)
    m1d_ok = len(g2_rows) >= 16 and all(bool(r["all_start"]) and bool(r["all_end"]) for r in g2_rows)

    # Check source freeze if present
    src_sha_file = out_dir / "source_sha256.json"
    if not src_sha_file.is_file() and (out_dir.parent / "source_sha256.json").is_file():
        src_sha_file = out_dir.parent / "source_sha256.json"
    freeze_ok, freeze_errs = (
        verify_source_freeze(json.loads(src_sha_file.read_text(encoding="utf-8")))
        if src_sha_file.is_file()
        else (True, [])
    )

    tcs = [
        {"id": "M1-A", "name": "Runner G0/G1 (không 5 ns trong G1, G0 khớp signoff)", "pass": m1a_ok, "detail": m1a_detail},
        {"id": "M1-B", "name": "Route sạch & đúng IO/clock contract", "pass": m1b_ok, "detail": m1b_detail},
        {"id": "M1-C", "name": "Quy tắc công bố M1 (P*, k/8, so sánh MAC-F)", "pass": m1c_ok, "detail": publish["statement"]},
        {
            "id": "M1-D",
            "name": "Đường găng toàn TK trên G2",
            "pass": m1d_ok,
            "detail": ", ".join(f"{t}={g2_type_counts.get(t, 0)}" for t in PATH_TYPES) + f" (total={len(g2_rows)})",
        },
        {
            "id": "TC-0",
            "name": "Cổng nguồn (SHA-256)",
            "pass": freeze_ok,
            "detail": "SHA khớp 100%" if freeze_ok else "; ".join(freeze_errs[:3]),
        },
    ]

    # Build summary.md
    lines: list[str] = [
        "# Tổng hợp Plan 10 M1 — Fmax toàn thiết kế (`io_mode=A`, ngân sách 2,5 / 0,5 ns)",
        "",
        f"- Ngày tạo: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"- Hợp đồng đo: Artix-7 `xc7a35tcpg236-1`, OOC, `-max_dsp 0 -max_bram 0`, `set_input_delay 2.500`, `set_output_delay 0.500/0.000`, `clock_uncertainty 0.100`, điều kiện đạt toàn TK = `WNS_all ≥ 0`, `WNS_R2R ≥ 0`, `WHS ≥ 0`.",
        f"- **Kết luận M1 (`mo4`):** **{publish['statement']}**.",
        "",
        "## 1. Bảng công bố Fmax toàn thiết kế (`M1-C`, đặt cạnh MAC-F gốc)",
        "",
        "| Thiết kế | Chu kỳ công bố (ns) | Fmax toàn TK (MHz) | Độ ổn định G2 / Cấu hình | WNS toàn TK (ns) [min / median / max] | Ghi chú đơn điệu |",
        "|---|---:|---:|---|---|---|",
        f"| {MAC_F_WHOLE_DESIGN_REF['label']} | {MAC_F_WHOLE_DESIGN_REF['period_ns']:.3f} | **{MAC_F_WHOLE_DESIGN_REF['fmax_mhz']:.1f}** | {MAC_F_WHOLE_DESIGN_REF['config']} | +{MAC_F_WHOLE_DESIGN_REF['wns_all']:.3f} | Mốc tham chiếu |",
    ]

    for label, sel in (("`mo1` (`LANES=1`, G3)", sel_mo1), ("`mo2` (`LANES=2`, G3)", sel_mo2)):
        p_s = sel["p_star_ns"]
        f_s = sel["fmax_mhz"]
        w_val = next((r["wns_all"] for r in g3_rows if r["variant"] == sel["variant"] and abs(float(r["period_ns"]) - (p_s or -1)) < 1e-6), None)
        w_str = f"{w_val:+.3f}" if w_val is not None else "—"
        lines.append(
            f"| {label} | {f'{p_s:.3f}' if p_s else '—'} | **{f'{f_s:.1f}' if f_s else '—'}** | "
            f"Default/Default (G3) | {w_str} | {sel['note']} |"
        )

    if publish["status"] == "DEFINED" and publish["published_period_ns"] is not None:
        p_pub = publish["published_period_ns"]
        st_pub = g2_stats_by_period.get(f"{p_pub:.3f}")
        w_rng = (
            f"{st_pub['wns_all_min']:+.3f} / {st_pub['wns_all_median']:+.3f} / {st_pub['wns_all_max']:+.3f}"
            if st_pub else "—"
        )
        lines.append(
            f"| `mo4` (`LANES=4`, G1+G2) | {p_pub:.3f} | **{publish['published_fmax_mhz']:.1f}** | "
            f"{publish['published_k']}/8 chiến lược `PLACE_SET` (đảm bảo: {publish['guaranteed_label']}) | "
            f"{w_rng} | G1 P*={sel_mo4['p_star_ns']:.3f} ns ({sel_mo4['note']}) |"
        )
    else:
        lines.append(
            f"| `mo4` (`LANES=4`, G1+G2) | — | **chưa xác định** | {publish['statement']} | — | {sel_mo4['note']} |"
        )

    lines.extend([
        "",
        "## 2. Thống kê G2 trên `mo4` (`PLACE_SET × route_for_place × po0`)",
        "",
        "| Chu kỳ (ns) | Fmax (MHz) | Đạt / Tổng | WNS toàn TK min (ns) | Median (ns) | Max (ns) |",
        "|---:|---:|---:|---:|---:|---:|",
    ])
    for p_str, st in sorted(g2_stats_by_period.items()):
        lines.append(
            f"| {p_str} | {st['fmax_mhz']:.2f} | {st['passed']}/{st['total']} | "
            f"{st['wns_all_min']:+.3f} | {st['wns_all_median']:+.3f} | {st['wns_all_max']:+.3f} |"
        )

    lines.extend([
        "",
        "## 3. Phân tích đường găng toàn thiết kế trên G2 (`M1-D`)",
        "",
        "| Loại đường găng | Số lượt G2 | Cặp `start -> end` tiêu biểu |",
        "|---|---:|---|",
    ])
    for ptype in PATH_TYPES:
        cnt = g2_type_counts.get(ptype, 0)
        ex = [f"`{sp}` → `{ep}` ({c}×)" for (pt, sp, ep), c in g2_pair_counts.most_common() if pt == ptype]
        lines.append(f"| `{ptype}` | {cnt} | {', '.join(ex[:4]) if ex else '—'} |")

    lines.extend([
        "",
        "## 4. Bảng chi tiết toàn bộ các lượt G0 / G1 / G2 / G3",
        "",
        "| Nhóm | Lõi | Chu kỳ (ns) | Place | Route | LUT | FF | WNS toàn TK | WNS R2R | WHS min | Pass toàn TK | Loại | Đường găng toàn TK (`start -> end`) |",
        "|---|---|---:|---|---|---:|---:|---:|---:|---:|:---:|:---:|---|",
    ])
    for r in rows:
        whs_min = min(float(r["whs_all"]), float(r["whs_r2r"]))
        lines.append(
            f"| {r['group']} | `{r['variant']}` | {r['period_ns']} | {r['place_dir']} | {r['route_dir']} | "
            f"{r['lut']} | {r['ff']} | {r['wns_all']:+.3f} | {r['wns_r2r']:+.3f} | {whs_min:+.3f} | "
            f"{'PASS' if r['pass_wd'] else 'FAIL'} | `{r['all_path_type']}` | `{r['all_start']}` → `{r['all_end']}` |"
        )

    lines.extend([
        "",
        "## 5. Kết quả Test Cases M1",
        "",
        "| ID | Kiểm tra | Trạng thái | Chi tiết |",
        "|---|---|:---:|---|",
    ])
    for tc in tcs:
        lines.append(f"| {tc['id']} | {tc['name']} | **{'PASS' if tc['pass'] else 'FAIL'}** | {tc['detail']} |")
    lines.append("")

    (out_dir / "summary.md").write_text("\n".join(lines), encoding="utf-8")

    payload = {
        "g0_ok": g0_ok,
        "g1_has_5ns": g1_has_5ns,
        "sel_mo4": sel_mo4,
        "sel_mo1": sel_mo1,
        "sel_mo2": sel_mo2,
        "publish": publish,
        "g2_stats_by_period": g2_stats_by_period,
        "g2_path_type_counts": dict(g2_type_counts),
        "test_cases": tcs,
    }
    write_json(out_dir / "whole_design_summary.json", payload)

    all_ok = m1a_ok and m1b_ok and m1d_ok and freeze_ok and (publish["exit_code"] == 0)
    return payload, (0 if all_ok else 1)


def _configure_utf8_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


def main(argv: list[str] | None = None) -> int:
    _configure_utf8_stdio()
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out-dir", type=Path, required=True)
    args = ap.parse_args(argv)
    out_dir = args.out_dir.resolve()
    payload, rc = summarize_whole_design(out_dir)
    for tc in payload["test_cases"]:
        print(f"{tc['id']} [{'PASS' if tc['pass'] else 'FAIL'}] {tc['name']}: {tc['detail']}", flush=True)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
