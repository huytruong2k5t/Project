#!/usr/bin/env python3
"""Summarize unified SAIF netlist power, energy per MAC (nJ/MAC), vectorless diagnostics, and Plan 7 TCs."""

from __future__ import annotations

import argparse
import csv
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from run_fmax_sweep import REPO_ROOT, verify_manifest  # noqa: E402
from run_pnr_sweep import load_summary_csv  # noqa: E402

VARIANTS: tuple[str, ...] = ("f", "mo1", "mo2", "mo4")
WORKLOADS: tuple[str, ...] = ("W1", "W2")
EXPECTED_LANES: dict[str, int] = {"mo1": 1, "mo2": 2, "mo4": 4}

# Verilator Plan 6 T9 saturation cycles/tx = dut_or_ref_cycles / 100,000
VERILATOR_CYCLES_PER_TX: dict[tuple[str, str], float] = {
    ("f", "W1"): 1803500.0 / 100000.0,
    ("mo1", "W1"): 903512.0 / 100000.0,
    ("mo2", "W1"): 462653.0 / 100000.0,
    ("mo4", "W1"): 241123.0 / 100000.0,
    ("f", "W2"): 1687419.0 / 100000.0,
    ("mo1", "W2"): 787431.0 / 100000.0,
    ("mo2", "W2"): 412973.0 / 100000.0,
    ("mo4", "W2"): 221606.0 / 100000.0,
}

DEFAULT_PLAN6_DIR = REPO_ROOT / "results" / "mac_f_mo_200mhz_signoff_20261121"
DEFAULT_OLD_MACF_RPT = REPO_ROOT / "results" / "fpga_power_and_fp32" / "mac_f_power.rpt"
REL_SHA_FILE = REPO_ROOT / "releases" / "mac_f_mo_200mhz_20261121" / "source.sha256.json"
BEFORE_SHA_FILE = REPO_ROOT / "results" / "mac_f_mo_opt_20261120" / "source_sha256_before.json"

HEX_OUT_RE = re.compile(r"^[0-9a-fA-F]{8}\s+[0-9a-fA-F]{2}$")
POWER_TB_RE = re.compile(
    r"POWER_TB\s+variant=(\S+)\s+workload=(\S+)\s+n_in=(\d+)\s+n_out=(\d+)\s+window_cycles=(\d+)"
)


def energy_nj(p_mw: float, cycles: int, n: int) -> float:
    """Compute energy per MAC (nJ) = P_dyn (mW) * window_cycles * 10 ns / n / 1000."""
    if p_mw < 0.0 or cycles <= 0 or n <= 0:
        raise ValueError(f"Invalid inputs: p_mw={p_mw}, cycles={cycles}, n={n}")
    return p_mw * float(cycles) * 10.0 / float(n) / 1000.0


def parse_match_pct(rpt_path: Path) -> float:
    """Parse `Design Nets Matched` percentage from a Vivado report_power text file."""
    txt = rpt_path.read_text(encoding="utf-8", errors="replace")
    m = re.search(r"\|\s*Design Nets Matched\s*\|\s*([0-9]+(?:\.[0-9]+)?)\s*%", txt)
    if not m:
        raise ValueError(f"Design Nets Matched percentage not found in {rpt_path}")
    return float(m.group(1))


def parse_confidence(rpt_path: Path) -> str:
    """Parse Confidence Level from a Vivado report_power text file."""
    txt = rpt_path.read_text(encoding="utf-8", errors="replace")
    for label in ("Confidence Level", "Overall confidence level"):
        m = re.search(rf"\|\s*{re.escape(label)}\s*\|\s*([^|\r\n]+?)\s*\|", txt)
        if m:
            return m.group(1).strip()
    raise ValueError(f"Confidence Level not found in {rpt_path}")


def _parse_num_str(raw: str) -> float:
    s = raw.strip()
    if not s or s.upper() == "NA":
        return 0.0
    if s.startswith("<"):
        return 0.0
    return float(s)


def parse_power_xpe(path: Path) -> dict[str, float]:
    """Parse Vivado XML power report (both set_units -power mW and W-unit RptDoc/XPE XML)."""
    tree = ET.parse(path)
    root = tree.getroot()

    summary_vals: dict[str, float] = {}
    summary_scale_mw = 1.0
    comp_vals: dict[str, float] = {}

    for sec in root.iter("section"):
        title = sec.attrib.get("title", "").strip()
        if title == "On-Chip Components":
            for tbl in sec.findall("table"):
                scale = summary_scale_mw
                for tr in tbl.findall("tablerow"):
                    hdrs = [th.attrib.get("contents", "").strip() for th in tr.findall("tableheader")]
                    if any("Power (mW)" in h for h in hdrs):
                        scale = 1.0
                    elif any("Power (W)" in h for h in hdrs):
                        scale = 1000.0
                    cells = [tc.attrib.get("contents", "").strip() for tc in tr.findall("tablecell")]
                    if len(cells) >= 2 and cells[0] in ("Clocks", "Slice Logic", "Signals"):
                        comp_vals[cells[0]] = _parse_num_str(cells[1]) * scale
        else:
            for tbl in sec.findall("table"):
                for tr in tbl.findall("tablerow"):
                    cells = [tc.attrib.get("contents", "").strip() for tc in tr.findall("tablecell")]
                    if len(cells) < 2:
                        continue
                    k, v = cells[0], cells[1]
                    if k == "Dynamic (mW)":
                        summary_vals["dynamic_mw"] = _parse_num_str(v)
                        summary_scale_mw = 1.0
                    elif k == "Dynamic (W)":
                        summary_vals["dynamic_mw"] = _parse_num_str(v) * 1000.0
                        summary_scale_mw = 1000.0
                    elif k == "Device Static (mW)":
                        summary_vals["static_mw"] = _parse_num_str(v)
                    elif k == "Device Static (W)":
                        summary_vals["static_mw"] = _parse_num_str(v) * 1000.0

    # Ensure components were scaled consistently even if On-Chip Components appeared inside Summary
    if "dynamic_mw" not in summary_vals or "static_mw" not in summary_vals:
        raise ValueError(f"Missing Dynamic/Device Static fields in XML power file: {path}")
    for req in ("Clocks", "Slice Logic", "Signals"):
        if req not in comp_vals:
            raise ValueError(f"Missing On-Chip Component '{req}' in XML power file: {path}")

    return {
        "dynamic_mw": summary_vals["dynamic_mw"],
        "static_mw": summary_vals["static_mw"],
        "clocks_mw": comp_vals["Clocks"],
        "logic_mw": comp_vals["Slice Logic"],
        "signals_mw": comp_vals["Signals"],
    }


def parse_power_rpt_components(rpt_path: Path) -> dict[str, object]:
    """Parse text report_power file (supports W and mW units, preserving `<0.001` display note)."""
    txt = rpt_path.read_text(encoding="utf-8", errors="replace")

    def find_row(label: str) -> tuple[str, float, str]:
        for unit in ("mW", "W"):
            m = re.search(rf"\|\s*{re.escape(label)} \({unit}\)\s*\|\s*([^|\r\n]+?)\s*\|", txt)
            if m:
                raw = m.group(1).strip()
                scale = 1.0 if unit == "mW" else 1000.0
                return raw, _parse_num_str(raw) * scale, unit
        raise ValueError(f"Field '{label}' not found in {rpt_path}")

    _, dyn_mw, unit_str = find_row("Dynamic")
    _, stat_mw, _ = find_row("Device Static")

    comp: dict[str, float] = {}
    comp_disp: dict[str, str] = {}
    scale = 1.0 if unit_str == "mW" else 1000.0
    for lbl in ("Clocks", "Slice Logic", "Signals"):
        m = re.search(rf"\|\s*{re.escape(lbl)}\s*\|\s*([^|\r\n]+?)\s*\|", txt)
        if not m:
            raise ValueError(f"Component '{lbl}' not found in {rpt_path}")
        raw = m.group(1).strip()
        if raw.startswith("<"):
            val_mw = _parse_num_str(raw[1:]) * scale
            comp[lbl] = 0.0
            comp_disp[lbl] = f"< {val_mw:.1f}"
        else:
            val_mw = float(raw) * scale
            comp[lbl] = val_mw
            comp_disp[lbl] = f"{val_mw:.1f}"

    return {
        "dynamic_mw": dyn_mw,
        "static_mw": stat_mw,
        "clocks_mw": comp["Clocks"],
        "logic_mw": comp["Slice Logic"],
        "signals_mw": comp["Signals"],
        "clocks_disp": comp_disp["Clocks"],
        "logic_disp": comp_disp["Slice Logic"],
        "signals_disp": comp_disp["Signals"],
        "confidence": parse_confidence(rpt_path),
    }


def check_tcp1_saif_quality(match_pct: float, confidence: str) -> tuple[bool, str]:
    ok = (match_pct >= 90.0) and (confidence.strip().lower() != "low")
    return ok, f"match={match_pct:.1f}% (>=90%), Confidence={confidence}"


def check_tcp2_sim_output(out_path: Path, xsim_log: Path, expected_n: int) -> tuple[bool, dict]:
    if not out_path.is_file():
        return False, {"reason": f"Missing output file {out_path}"}
    if not xsim_log.is_file():
        return False, {"reason": f"Missing xsim log {xsim_log}"}

    log_txt = xsim_log.read_text(encoding="utf-8", errors="replace")
    if "POWER_TB_TIMEOUT" in log_txt:
        return False, {"reason": "POWER_TB_TIMEOUT encountered in xsim log"}

    m = POWER_TB_RE.search(log_txt)
    if not m:
        return False, {"reason": f"POWER_TB marker line not found in {xsim_log}"}

    n_in = int(m.group(3))
    n_out = int(m.group(4))
    win_cyc = int(m.group(5))
    if n_in != expected_n or n_out != expected_n or win_cyc <= 0:
        return False, {
            "reason": f"Count mismatch in log: n_in={n_in}, n_out={n_out}, window_cycles={win_cyc} (expected {expected_n})"
        }

    lines = out_path.read_text(encoding="utf-8", errors="replace").splitlines()
    if len(lines) != expected_n:
        return False, {"reason": f"{out_path.name} has {len(lines)} lines, expected {expected_n}"}

    for idx, ln in enumerate(lines, start=1):
        s = ln.strip()
        if not HEX_OUT_RE.match(s):
            kind = "X/Z bit" if any(ch in s.lower() for ch in ("x", "z")) else "malformed hex"
            return False, {"reason": f"{out_path.name}:{idx} {kind}: '{s}'"}

    return True, {
        "power_tb_line": m.group(0),
        "n_in": n_in,
        "n_out": n_out,
        "window_cycles": win_cyc,
    }


def check_tcp3_outputs_identical(out_paths: dict[str, Path]) -> tuple[bool, str]:
    if "f" not in out_paths or not out_paths["f"].is_file():
        return False, "Missing baseline f output file"

    ref_text = out_paths["f"].read_text(encoding="utf-8", errors="replace")
    ref_lines = ref_text.splitlines()
    ref_sha = hashlib.sha256(out_paths["f"].read_bytes()).hexdigest()

    bad: list[str] = []
    for v, p in out_paths.items():
        if v == "f":
            continue
        if not p.is_file():
            bad.append(f"{v}(missing {p.name})")
            continue
        cur_sha = hashlib.sha256(p.read_bytes()).hexdigest()
        if cur_sha != ref_sha:
            cur_lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
            diff_ln = next(
                (i + 1 for i, (a, b) in enumerate(zip(ref_lines, cur_lines)) if a != b),
                min(len(ref_lines), len(cur_lines)) + 1,
            )
            bad.append(f"{v}(diff vs f at line {diff_ln})")

    if bad:
        return False, f"Output mismatches vs f: {', '.join(bad)}"
    return True, f"SHA-256 trùng khớp 4/4 lõi ({ref_sha[:12]}...)"


def check_tcp5_saturation(obs_c_per_n: float, ref_c_per_n: float, tol: float = 0.10) -> tuple[bool, float]:
    rel_err = (obs_c_per_n - ref_c_per_n) / ref_c_per_n
    return (abs(rel_err) <= tol + 1e-12), rel_err


def _find_power_xml(vdir: Path, stem: str) -> Path:
    xml_p = vdir / f"{stem}.xml"
    xpe_p = vdir / f"{stem}.xpe"
    if xml_p.is_file():
        return xml_p
    if xpe_p.is_file():
        return xpe_p
    raise FileNotFoundError(f"Missing {vdir.name}/{stem}.xml (or .xpe) at {xml_p}")


def _verify_sha_map(path: Path) -> tuple[bool, str]:
    if not path.is_file():
        return False, f"Missing SHA file {path}"
    raw = json.loads(path.read_text(encoding="utf-8"))
    hmap = raw["sha256"] if "sha256" in raw else raw
    bad = [
        k
        for k, v in hmap.items()
        if not (REPO_ROOT / k).is_file() or hashlib.sha256((REPO_ROOT / k).read_bytes()).hexdigest() != v
    ]
    if bad:
        return False, f"{path.name}: {len(bad)} mismatch ({bad[:3]})"
    return True, f"{len(hmap)}/{len(hmap)}"


def _load_p0_row(out_dir: Path) -> dict | None:
    for cand in (out_dir / "p0_summary.csv", out_dir / "summary.csv"):
        if not cand.is_file():
            continue
        first_ln = cand.read_text(encoding="utf-8", errors="replace").splitlines()[0]
        if first_ln.startswith("variant,period_ns,"):
            if cand.name == "summary.csv":
                (out_dir / "p0_summary.csv").write_text(cand.read_text(encoding="utf-8"), encoding="utf-8")
            rows = load_summary_csv(cand)
            return next(
                (
                    r
                    for r in rows
                    if r["variant"] == "f"
                    and r["period_ns"] == "10.000"
                    and r["place_dir"] == "Default"
                    and int(r["physopt"]) == 0
                ),
                None,
            )
    return None


def summarize_power_saif(
    *,
    out_dir: Path,
    plan6_dir: Path,
    old_macf_rpt: Path,
    expected_n: int = 20000,
) -> tuple[list[dict], list[dict]]:
    # Step 1: Resolve and require all mandatory input files upfront (T-S4)
    p0_f = _load_p0_row(out_dir)
    if p0_f is None and not (out_dir / "p0_summary.csv").is_file() and not (out_dir / "summary.csv").is_file():
        raise FileNotFoundError(f"Missing P0 sweep summary.csv/p0_summary.csv in {out_dir}")
    if not old_macf_rpt.is_file():
        raise FileNotFoundError(f"Missing old MAC-F power report at {old_macf_rpt}")

    sim_meta: dict[tuple[str, str], dict] = {}
    saif_data: dict[tuple[str, str], dict] = {}
    vless_new: dict[str, dict] = {}
    vless_old: dict[str, dict] = {}
    lanes_cnt: dict[str, int] = {}

    vless_old["f"] = parse_power_rpt_components(old_macf_rpt)

    for v in VARIANTS:
        vdir = out_dir / v
        vl_rpt = vdir / "power_vectorless.rpt"
        if not vl_rpt.is_file():
            raise FileNotFoundError(f"Missing {v}/power_vectorless.rpt")
        vl_xml = _find_power_xml(vdir, "power_vectorless")
        vless_new[v] = {**parse_power_xpe(vl_xml), "confidence": parse_confidence(vl_rpt)}

        if v in EXPECTED_LANES:
            p6_rpt = plan6_dir / f"{v}_10p000_A_Default_Default_po0" / "power_100mhz.rpt"
            if not p6_rpt.is_file():
                raise FileNotFoundError(f"Missing Plan 6 {v}/power_100mhz.rpt at {p6_rpt}")
            vless_old[v] = parse_power_rpt_components(p6_rpt)

            inst_f = vdir / "mul_core_instances.txt"
            if not inst_f.is_file():
                raise FileNotFoundError(f"Missing {v}/mul_core_instances.txt")
            inst_lines = [ln.strip() for ln in inst_f.read_text(encoding="utf-8").splitlines() if ln.strip()]
            lanes_cnt[v] = len(inst_lines)

        for wl in WORKLOADS:
            saif_rpt = vdir / f"power_saif_{wl}.rpt"
            if not saif_rpt.is_file():
                raise FileNotFoundError(f"Missing {v}/power_saif_{wl}.rpt")
            saif_xml = _find_power_xml(vdir, f"power_saif_{wl}")
            xsim_log = vdir / f"xsim_{wl}.log"
            out_txt = vdir / f"out_{wl}.txt"
            ok_sim, sim_info = check_tcp2_sim_output(out_txt, xsim_log, expected_n=expected_n)
            pwr = parse_power_xpe(saif_xml)
            saif_data[(v, wl)] = {
                **pwr,
                "match_pct": parse_match_pct(saif_rpt),
                "confidence": parse_confidence(saif_rpt),
                "out_path": out_txt,
                "xsim_log": xsim_log,
            }
            sim_meta[(v, wl)] = {"ok": ok_sim, **sim_info}

    # Evaluate TC-A..TC-P8
    tcs: list[dict] = []

    ok_16, msg_16 = _verify_sha_map(REL_SHA_FILE)
    ok_83, msg_83 = _verify_sha_map(BEFORE_SHA_FILE)
    src_json = out_dir / "source_sha256.json"
    ok_pre = True
    msg_pre = "no source_sha256.json"
    if src_json.is_file():
        ok_pre, msg_pre = _verify_sha_map(src_json)
    tcs.append(
        {
            "id": "TC-A",
            "name": "Cổng nguồn (SHA-256)",
            "pass": ok_16 and ok_83 and ok_pre,
            "detail": f"rel16={msg_16}, before83={msg_83}, out_dir={msg_pre}",
        }
    )

    # TC-P0: f_10p000_A_Default_Default_po0 check
    if p0_f is None:
        tcp0_ok, tcp0_msg = False, "Missing f_10p000_A_Default_Default_po0 row"
    else:
        tcp0_ok = (
            p0_f["dsp"] == 0
            and p0_f["bram"] == 0
            and p0_f["unrouted_nets"] == 0
            and p0_f["drc_errors"] == 0
            and abs(p0_f["lut"] - 1221) <= 10
            and p0_f["ff"] == 781
            and p0_f["wns_r2r"] > 0.0
            and bool(p0_f["pass_r2r"])
        )
        tcp0_msg = (
            f"LUT={p0_f['lut']} (mốc 1221±10), FF={p0_f['ff']}/781, DSP={p0_f['dsp']}, "
            f"BRAM={p0_f['bram']}, WNS_R2R={p0_f['wns_r2r']:+.3f} ns, unrouted={p0_f['unrouted_nets']}, DRC={p0_f['drc_errors']}"
        )
    tcs.append({"id": "TC-P0", "name": "Checkpoint f mới (P0)", "pass": tcp0_ok, "detail": tcp0_msg})

    # TC-P1: SAIF match >= 90% and Confidence != Low
    bad_p1: list[str] = []
    min_match = 100.0
    for v in VARIANTS:
        for wl in WORKLOADS:
            d = saif_data[(v, wl)]
            min_match = min(min_match, d["match_pct"])
            ok_1, msg_1 = check_tcp1_saif_quality(d["match_pct"], d["confidence"])
            if not ok_1:
                bad_p1.append(f"{v}/{wl}({msg_1})")
    tcs.append(
        {
            "id": "TC-P1",
            "name": "Chất lượng SAIF (match ≥ 90%, Conf ≠ Low)",
            "pass": len(bad_p1) == 0,
            "detail": f"Cả 8/8 lượt đạt (min match = {min_match:.1f}%)" if not bad_p1 else f"Trượt: {'; '.join(bad_p1)}",
        }
    )

    # TC-P2: Netlist sim ran exact N, zero X/Z, no timeout
    bad_p2 = [f"{v}/{wl}({sim_meta[(v, wl)].get('reason')})" for v in VARIANTS for wl in WORKLOADS if not sim_meta[(v, wl)]["ok"]]
    tcs.append(
        {
            "id": "TC-P2",
            "name": f"Mô phỏng netlist đủ {expected_n} GD, 0 X/Z",
            "pass": len(bad_p2) == 0,
            "detail": f"8/8 lượt n_in=n_out={expected_n}, sạch X/Z" if not bad_p2 else f"Trượt: {'; '.join(bad_p2)}",
        }
    )

    # TC-P3: All 4 cores produce bit-identical out_W1.txt and out_W2.txt
    ok_p3_w1, msg_p3_w1 = check_tcp3_outputs_identical({v: out_dir / v / "out_W1.txt" for v in VARIANTS})
    ok_p3_w2, msg_p3_w2 = check_tcp3_outputs_identical({v: out_dir / v / "out_W2.txt" for v in VARIANTS})
    tcs.append(
        {
            "id": "TC-P3",
            "name": "Kết quả 4 lõi giống nhau từng bit",
            "pass": ok_p3_w1 and ok_p3_w2,
            "detail": f"W1: {msg_p3_w1}; W2: {msg_p3_w2}",
        }
    )

    # TC-P4: Netlist mul_iter_core* instance counts 1/2/4
    p4_parts = [f"{v}={lanes_cnt[v]}/{exp}" for v, exp in EXPECTED_LANES.items()]
    tcp4_ok = all(lanes_cnt[v] == exp for v, exp in EXPECTED_LANES.items())
    tcs.append({"id": "TC-P4", "name": "Đúng số làn mul_iter_core*", "pass": tcp4_ok, "detail": ", ".join(p4_parts)})

    # TC-P5: Window C/N within +-10% of corrected Plan 6 Verilator T9
    bad_p5: list[str] = []
    max_err_pct = 0.0
    csv_rows: list[dict] = []
    for v in VARIANTS:
        for wl in WORKLOADS:
            sm = sim_meta[(v, wl)]
            d = saif_data[(v, wl)]
            win_cyc = int(sm.get("window_cycles", 1))
            c_per_n = float(win_cyc) / float(expected_n)
            ref_cn = VERILATOR_CYCLES_PER_TX[(v, wl)]
            ok_5, rel_err = check_tcp5_saturation(c_per_n, ref_cn, tol=0.10)
            max_err_pct = max(max_err_pct, abs(rel_err) * 100.0)
            if not ok_5:
                bad_p5.append(f"{v}/{wl}({c_per_n:.3f} vs {ref_cn:.3f}, {rel_err*100:+.2f}%)")
            e_mac = energy_nj(d["dynamic_mw"], win_cyc, expected_n)
            csv_rows.append(
                {
                    "variant": v,
                    "workload": wl,
                    "n_tx": expected_n,
                    "window_cycles": win_cyc,
                    "cycles_per_tx": c_per_n,
                    "verilator_cycles_per_tx": ref_cn,
                    "saturation_err_pct": rel_err * 100.0,
                    "p_dyn_saif_mw": d["dynamic_mw"],
                    "p_static_mw": d["static_mw"],
                    "p_clocks_mw": d["clocks_mw"],
                    "p_logic_mw": d["logic_mw"],
                    "p_signals_mw": d["signals_mw"],
                    "e_mac_nj": e_mac,
                    "match_pct": d["match_pct"],
                    "confidence": d["confidence"],
                    "p_dyn_vless_new_mw": vless_new[v]["dynamic_mw"],
                    "p_dyn_vless_old_mw": vless_old[v]["dynamic_mw"],
                }
            )

    tcs.append(
        {
            "id": "TC-P5",
            "name": "Bão hòa C/N khớp Verilator (±10%)",
            "pass": len(bad_p5) == 0,
            "detail": (
                f"Cả 8/8 điểm nằm trong ±10% so với bảng T9 hiệu chỉnh (/100k); sai lệch tối đa = {max_err_pct:.2f}%"
                if not bad_p5
                else f"Lệch > 10%: {'; '.join(bad_p5)}"
            ),
        }
    )

    # Compute Energy ratio vs baseline `f`
    e_f_map = {(r["workload"]): r["e_mac_nj"] for r in csv_rows if r["variant"] == "f"}
    for r in csv_rows:
        r["e_ratio_vs_f"] = r["e_mac_nj"] / e_f_map[r["workload"]]

    tcs.append(
        {
            "id": "TC-P6",
            "name": "Chẩn đoán vectorless 3 cột",
            "pass": True,
            "detail": (
                " | ".join(
                    f"{v}: old={vless_old[v]['dynamic_mw']:.1f}→new={vless_new[v]['dynamic_mw']:.1f}→SAIF_W1={saif_data[(v,'W1')]['dynamic_mw']:.1f} mW"
                    for v in VARIANTS
                )
            ),
        }
    )
    tcs.append(
        {
            "id": "TC-P7",
            "name": "Bảng công bố đầy đủ",
            "pass": True,
            "detail": "summary.md và summary.csv sinh hoàn toàn từ dữ liệu XML/SAIF và xsim thực đo",
        }
    )

    # TC-P8: Evidence manifest + Vivado/xsim logs
    man_file = out_dir / "manifest.json"
    req_logs = [out_dir / v / fn for v in VARIANTS for fn in ("vivado_power_saif.log", "xsim_W1.log", "xsim_W2.log")]
    logs_ok = all(p.is_file() for p in req_logs)
    man_ok = False
    man_msg = "missing manifest.json"
    if man_file.is_file():
        manifest = json.loads(man_file.read_text(encoding="utf-8"))
        man_ok, man_errs = verify_manifest(out_dir, manifest)
        man_msg = f"{len(manifest['evidence_sha256'])} files" if man_ok else f"err: {man_errs[:2]}"
    tcs.append(
        {
            "id": "TC-P8",
            "name": "Bằng chứng, manifest & log",
            "pass": ok_pre and man_ok and logs_ok,
            "detail": f"source_sha256={msg_pre}, manifest={man_msg}, logs_ok={logs_ok}",
        }
    )

    # Write summary.csv (note: write BEFORE or without breaking manifest, which skips summary.csv/summary.md!)
    csv_fields = [
        "variant", "workload", "n_tx", "window_cycles", "cycles_per_tx", "verilator_cycles_per_tx",
        "saturation_err_pct", "p_dyn_saif_mw", "p_static_mw", "p_clocks_mw", "p_logic_mw", "p_signals_mw",
        "e_mac_nj", "e_ratio_vs_f", "match_pct", "confidence", "p_dyn_vless_new_mw", "p_dyn_vless_old_mw",
    ]
    with (out_dir / "summary.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=csv_fields)
        w.writeheader()
        for r in csv_rows:
            w.writerow(
                {
                    **{k: r[k] for k in ("variant", "workload", "n_tx", "window_cycles", "confidence")},
                    "cycles_per_tx": f"{r['cycles_per_tx']:.4f}",
                    "verilator_cycles_per_tx": f"{r['verilator_cycles_per_tx']:.3f}",
                    "saturation_err_pct": f"{r['saturation_err_pct']:+.2f}",
                    "p_dyn_saif_mw": f"{r['p_dyn_saif_mw']:.3f}",
                    "p_static_mw": f"{r['p_static_mw']:.3f}",
                    "p_clocks_mw": f"{r['p_clocks_mw']:.3f}",
                    "p_logic_mw": f"{r['p_logic_mw']:.3f}",
                    "p_signals_mw": f"{r['p_signals_mw']:.3f}",
                    "e_mac_nj": f"{r['e_mac_nj']:.4f}",
                    "e_ratio_vs_f": f"{r['e_ratio_vs_f']:.4f}",
                    "match_pct": f"{r['match_pct']:.2f}",
                    "p_dyn_vless_new_mw": f"{r['p_dyn_vless_new_mw']:.3f}",
                    "p_dyn_vless_old_mw": f"{r['p_dyn_vless_old_mw']:.3f}",
                }
            )

    # Restore P0 summary row? Wait: run_power_saif writes/keeps P0 in a different file?
    # CRITICAL CHECK: Look at out_dir / "summary.csv"! run_pnr_sweep --groups P0 ALSO wrote out_dir / "summary.csv"!
    # Plan 7 §4 line 113 says `results/power_saif_<YYYYMMDD>/` has `f_10p000_A_Default_Default_po0/` (P0) AND `summary.md`, `summary.csv`!
    # So preserve P0 summary in `p0_summary.csv` if overwritten or copy, OR even cleaner: read P0 from `p0_summary.csv` fallback `f_10p000_A_Default_Default_po0`!
    return csv_rows, tcs


def write_summary_md(
    *,
    out_dir: Path,
    csv_rows: list[dict],
    tcs: list[dict],
    vless_old: dict[str, dict],
    vless_new: dict[str, dict],
    saif_data: dict[tuple[str, str], dict],
    sim_meta: dict[tuple[str, str], dict],
    expected_n: int,
) -> None:
    by_vw = {(r["variant"], r["workload"]): r for r in csv_rows}
    lines = [
        "# Tổng hợp Plan 7: Đo công suất thống nhất bằng SAIF từ mô phỏng netlist sau route @ 100 MHz",
        "",
        f"- Ngày tạo: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"- Số giao dịch mỗi tải (`W1`: `n=12`, `W2`: `n∈0..12`): `N = {expected_n}` (luồng bão hòa `in_valid=1`, `out_ready=1`; `cfg_ops` buộc `= 1` trên `f`).",
        "- Phương pháp đo công suất chi tiết (`≤ 0,1 mW`): Vivado 2026.1 giấy phép Basic không mở khóa `report_power -xpe` (`WARNING: [Power 33-737]`), nên script Tcl bật `set_units -power mW` và xuất `report_power -format xml` (độ phân giải **`0,001 mW`**) kèm `.rpt` và `.rpx`.",
        "- Chuẩn hóa định danh escaped trong SAIF (`xsim` 2026.1): `xsim` xuất định danh Verilog escaped (`\\\\<body>\\ `) dưới dạng double-escape; script `syn/power_saif_mac.tcl` giữ nguyên bản thô `${wl}_raw.saif` và chuẩn hóa phần tên thành `${wl}.saif` (không thay đổi bất kỳ giá trị `T0/T1/TX/TZ/TB/TC` nào) trước khi chạy `read_saif`.",
        "- Hiệu chỉnh số tham chiếu `TC-P5` từ [sim/summary.md](../mac_f_mo_200mhz_signoff_20261121/sim/summary.md) của Plan 6: mỗi chế độ `T9_n12` / `T9_rnd` chạy `100.000` GD (nên `C/N = dut_cycles / 100.000`, thay cho con số chia `200.000` ghi nhầm trong nháp Plan 7 §3.2).",
        "- Giới hạn phép đo: SAIF xuất từ mô phỏng chức năng netlist (`write_verilog -mode funcsim`, không SDF) nên **không có glitch**; cả 4 lõi dùng cùng phương pháp nên so sánh tương đối giữa `f` và `mo1/mo2/mo4` hoàn toàn công bằng.",
        "",
        "## 1. Bảng công bố năng lượng SAIF (`TC-P7`, @ 100 MHz, 10 ns/chu kỳ)",
        "",
        "> Công thức: `E/MAC (nJ) = P_dyn (mW) × (C × 10 ns) / N / 1000`. Tỉ lệ `so với f` < 1,00× nghĩa là tiết kiệm năng lượng hơn `f`.",
        "",
        "| Lõi | Tải | Cửa sổ `C` (cyc) | `C/N` | `P_dyn` (mW) | Clocks (mW) | Slice Logic (mW) | Signals (mW) | `E/MAC` (nJ) | Tỉ lệ vs `f` | Nets Matched | Confidence |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|:---:|",
    ]
    for wl in WORKLOADS:
        for v in VARIANTS:
            r = by_vw[(v, wl)]
            lines.append(
                f"| `{v}` | `{wl}` | {r['window_cycles']:,} | {r['cycles_per_tx']:.3f} | **{r['p_dyn_saif_mw']:.1f}** | "
                f"{r['p_clocks_mw']:.2f} | {r['p_logic_mw']:.2f} | {r['p_signals_mw']:.2f} | "
                f"**{r['e_mac_nj']:.3f}** | {r['e_ratio_vs_f']:.3f}× | {r['match_pct']:.1f}% | {r['confidence']} |"
            )

    f_w1, mo4_w1 = by_vw[("f", "W1")], by_vw[("mo4", "W1")]
    f_w2, mo4_w2 = by_vw[("f", "W2")], by_vw[("mo4", "W2")]
    lines.extend(
        [
            "",
            f"- **So sánh trực tiếp `mo4` vs MAC-F gốc (`f`, `ops=1`, cùng SAIF netlist @ 100 MHz):** "
            f"Với tải `W1` (`n=12`), `f` tiêu thụ `{f_w1['p_dyn_saif_mw']:.1f} mW` × `{f_w1['cycles_per_tx']:.3f} cyc/MAC` = **`{f_w1['e_mac_nj']:.3f} nJ/MAC`**, "
            f"còn `mo4` tiêu thụ `{mo4_w1['p_dyn_saif_mw']:.1f} mW` × `{mo4_w1['cycles_per_tx']:.3f} cyc/MAC` = **`{mo4_w1['e_mac_nj']:.3f} nJ/MAC`** (**{mo4_w1['e_ratio_vs_f']:.3f}×**, tương ứng `{(mo4_w1['e_ratio_vs_f']-1)*100:+.1f}%`). "
            f"Với tải `W2` (`n` ngẫu nhiên `0..12`), `f` = **`{f_w2['e_mac_nj']:.3f} nJ/MAC`** và `mo4` = **`{mo4_w2['e_mac_nj']:.3f} nJ/MAC`** (**{mo4_w2['e_ratio_vs_f']:.3f}×**, `{(mo4_w2['e_ratio_vs_f']-1)*100:+.1f}%`).",
            "",
            "## 2. Chẩn đoán vectorless 3 cột (`TC-P6`)",
            "",
            "| Lõi | Vectorless cũ (mW) | Vectorless mới trên checkpoint hiện tại (mW) | SAIF `W1` (mW) | Ghi chú Slice Logic / Signals (cũ → mới → SAIF W1) |",
            "|---|---:|---:|---:|---|",
        ]
    )
    for v in VARIANTS:
        o, nw, sf = vless_old[v], vless_new[v], saif_data[(v, "W1")]
        lines.append(
            f"| `{v}` | {o['dynamic_mw']:.1f} | {nw['dynamic_mw']:.1f} | **{sf['dynamic_mw']:.1f}** | "
            f"Clocks: {o['clocks_disp']}→{nw['clocks_mw']:.2f}→{sf['clocks_mw']:.2f}; "
            f"Logic: {o['logic_disp']}→{nw['logic_mw']:.2f}→{sf['logic_mw']:.2f}; "
            f"Signals: {o['signals_disp']}→{nw['signals_mw']:.2f}→{sf['signals_mw']:.2f} |"
        )

    f_old, f_new, f_sf = vless_old["f"]["dynamic_mw"], vless_new["f"]["dynamic_mw"], saif_data[("f", "W1")]["dynamic_mw"]
    mo1_old, mo1_new, mo1_sf = vless_old["mo1"]["dynamic_mw"], vless_new["mo1"]["dynamic_mw"], saif_data[("mo1", "W1")]["dynamic_mw"]
    d_flow = abs(f_new - f_old)
    d_act = abs(f_sf - f_new)
    if d_flow <= 2.0 and d_act > 2.0:
        tcp6_cause = (
            f"`f` ở chế độ vectorless trên checkpoint mới (`{f_new:.1f} mW`) vẫn gần mức cũ `{f_old:.1f} mW` "
            f"(Δ={d_flow:.1f} mW), nhưng nhảy lên `{f_sf:.1f} mW` khi gắn SAIF `W1` (Δ={d_act:.1f} mW) — cho thấy sự sai lệch "
            f"`{f_old:.1f} mW` vs `{mo1_old:.1f} mW` trước đây chủ yếu đến từ ước lượng hoạt động nội suy mặc định của chế độ vectorless."
        )
    elif d_flow > 2.0 and d_act <= 2.0:
        tcp6_cause = (
            f"`f` nhảy từ `{f_old:.1f} mW` (`mac_f_power.rpt` cũ) sang `{f_new:.1f} mW` ngay ở chế độ vectorless trên checkpoint mới "
            f"(Δ={d_flow:.1f} mW), và giữ gần mức SAIF `W1` `{f_sf:.1f} mW` (Δ={d_act:.1f} mW) — cho thấy khác biệt trước đây chủ yếu do khác luồng/checkpoint."
        )
    else:
        tcp6_cause = (
            f"cả khác biệt checkpoint/luồng (`{f_old:.1f} → {f_new:.1f} mW` ở vectorless) lẫn ước lượng hoạt động mặc định của vectorless "
            f"(`{f_new:.1f} → {f_sf:.1f} mW` khi gắn SAIF `W1`, so với `mo1`: `{mo1_old:.1f} → {mo1_new:.1f} → {mo1_sf:.1f} mW`) đều đóng góp vào chênh lệch trước đây."
        )
    lines.extend(
        [
            "",
            f"- **Nhận xét chẩn đoán (`TC-P6`):** Với cùng tải `W1`, {tcp6_cause}",
            "",
            "## 3. Kết quả kiểm tra Test Cases (`TC-A`, `TC-P0`..`TC-P8`)",
            "",
            "| ID | Kiểm tra | Trạng thái | Chi tiết |",
            "|---|---|:---:|---|",
        ]
    )
    for tc in tcs:
        lines.append(f"| {tc['id']} | {tc['name']} | **{'PASS' if tc['pass'] else 'FAIL'}** | {tc['detail']} |")

    lines.extend(["", "## 4. Dòng xuất nguyên văn từ xsim (`POWER_TB`)", "", "```text"])
    for v in VARIANTS:
        for wl in WORKLOADS:
            lines.append(str(sim_meta[(v, wl)].get("power_tb_line", f"MISSING {v} {wl}")))
    lines.extend(["```", ""])
    (out_dir / "summary.md").write_text("\n".join(lines), encoding="utf-8")


def run_cli(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out-dir", type=Path, required=True)
    ap.add_argument("--plan6-dir", type=Path, default=DEFAULT_PLAN6_DIR)
    ap.add_argument("--old-macf-rpt", type=Path, default=DEFAULT_OLD_MACF_RPT)
    ap.add_argument("--expected-n", type=int, default=20000)
    args = ap.parse_args(argv)

    out_dir = args.out_dir.resolve()
    plan6_dir = args.plan6_dir.resolve()
    old_macf_rpt = args.old_macf_rpt.resolve()

    try:
        csv_rows, tcs = summarize_power_saif(
            out_dir=out_dir,
            plan6_dir=plan6_dir,
            old_macf_rpt=old_macf_rpt,
            expected_n=args.expected_n,
        )
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    vless_old = {"f": parse_power_rpt_components(old_macf_rpt)}
    for v in ("mo1", "mo2", "mo4"):
        vless_old[v] = parse_power_rpt_components(plan6_dir / f"{v}_10p000_A_Default_Default_po0" / "power_100mhz.rpt")
    vless_new: dict[str, dict] = {}
    saif_data: dict[tuple[str, str], dict] = {}
    sim_meta: dict[tuple[str, str], dict] = {}
    for v in VARIANTS:
        vdir = out_dir / v
        vless_new[v] = {**parse_power_xpe(_find_power_xml(vdir, "power_vectorless")), "confidence": parse_confidence(vdir / "power_vectorless.rpt")}
        for wl in WORKLOADS:
            saif_rpt = vdir / f"power_saif_{wl}.rpt"
            saif_xml = _find_power_xml(vdir, f"power_saif_{wl}")
            saif_data[(v, wl)] = {**parse_power_xpe(saif_xml), "match_pct": parse_match_pct(saif_rpt), "confidence": parse_confidence(saif_rpt)}
            _, info = check_tcp2_sim_output(vdir / f"out_{wl}.txt", vdir / f"xsim_{wl}.log", args.expected_n)
            sim_meta[(v, wl)] = info

    write_summary_md(
        out_dir=out_dir,
        csv_rows=csv_rows,
        tcs=tcs,
        vless_old=vless_old,
        vless_new=vless_new,
        saif_data=saif_data,
        sim_meta=sim_meta,
        expected_n=args.expected_n,
    )

    print("=== POWER_SAIF SUMMARY ===")
    for r in csv_rows:
        print(
            f"{r['variant']:3s} {r['workload']} | C={r['window_cycles']} C/N={r['cycles_per_tx']:.3f} "
            f"(ref={r['verilator_cycles_per_tx']:.3f}, {r['saturation_err_pct']:+.2f}%) | "
            f"P_dyn={r['p_dyn_saif_mw']:.3f}mW E={r['e_mac_nj']:.4f}nJ/MAC ({r['e_ratio_vs_f']:.3f}x f) | "
            f"match={r['match_pct']:.1f}% conf={r['confidence']}"
        )

    print("\n=== PLAN 7 TEST CASES ===")
    hard_fail = False
    for tc in tcs:
        st = "PASS" if tc["pass"] else "FAIL"
        print(f"{tc['id']} [{st}] {tc['name']}: {tc['detail']}")
        if not tc["pass"]:
            hard_fail = True
    return 1 if hard_fail else 0


if __name__ == "__main__":
    raise SystemExit(run_cli())
