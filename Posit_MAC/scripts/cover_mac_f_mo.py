#!/usr/bin/env python3
"""Structural (line/branch/toggle on rtl/mac_f_mo/*.sv only) and functional (M2-F) coverage for posit_mac_f_mo."""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from verify_mac_f_mo import DEFAULT_COUNTS, EXPECTED_ACCEPTED, EXPECTED_LANES, ROOT, TEST_ORDER  # noqa: E402

MO_RTL_DIR = ROOT / "rtl" / "mac_f_mo"
def _is_mo_own(name: str) -> bool:
    """mo4-specific RTL; shared submodule copies in rtl/mac_f_mo/ stay outside the coverage scope."""
    return name.endswith("_mo.sv") or name == "mac_f_mo_wrapper.sv"


MO_RTL_FILES: tuple[str, ...] = tuple(sorted(p.relative_to(ROOT).as_posix() for p in MO_RTL_DIR.glob("*.sv") if _is_mo_own(p.name)))
DEFAULT_WAIVER_DOC = ROOT / "docs" / "waivers_mac_f_mo_coverage.md"
COV_TESTS = ("T4", "T5", "T6", "T7", "T10", "T9", "T8", "T3", "T2", "T_COV_EXT")
STRUCTURAL_THRESHOLDS = {"v_line": 95.0, "v_branch": 90.0, "v_toggle": 85.0}

COV_EXT_RST_K_TRIALS = 30
COV_EXT_RST_POST_TX = 40
COV_EXT_DEEP_RST_TRIALS = 35
COV_EXT_DEEP_RST_POST_TX = 40
COV_EXT_BP_TX = 15_000


def expected_cov_ext_accepted(lanes: int) -> int:
    """Exact T_COV_EXT accepted/completed transaction count for a given LANES."""
    return (
        COV_EXT_RST_K_TRIALS * lanes * COV_EXT_RST_POST_TX
        + COV_EXT_DEEP_RST_TRIALS * COV_EXT_DEEP_RST_POST_TX
        + COV_EXT_BP_TX
    )


COV_MAIN_CPP_TEMPLATE = r'''#include "verilated.h"
#include "verilated_cov.h"

extern "C" void cov_dump_dat(const char* path) {
    if (Verilated::threadContextp() && Verilated::threadContextp()->coveragep() && path && path[0]) {
        Verilated::threadContextp()->coveragep()->write(path);
    }
}

#define main harness_main
#include "__HARNESS_REL__"
#undef main

namespace cov_ext {

void run_cov_ext(Sim& sim, uint64_t seed, int lanes) {
    uint64_t rng = seed ^ 0xC07E5701ULL;
    uint64_t total_acc = 0;
    uint64_t total_comp = 0;
    uint64_t total_ref_comp = 0;
    uint64_t total_mis = 0;

    // 1. Exact k = 1..LANES in-flight reset coverage (__RST_K_TRIALS__ trials each)
    for (int k = 1; k <= lanes; ++k) {
        for (int trial = 0; trial < __RST_K_TRIALS__; ++trial) {
            sim.reset_both();
            // Send exact k transactions of cfg_n=12 while out_ready=0
            int sent = 0;
            sim.tb.dut_out_ready = 0;
            sim.tb.ref_in_valid = 0;
            sim.tb.ref_out_ready = 1;
            for (int guard = 0; guard < 120 && sent < k; ++guard) {
                sim.tb.dut_in_valid = 1;
                sim.tb.dut_a = 0x40000000U ^ rng32(rng);
                sim.tb.dut_b = 0x40000000U ^ rng32(rng);
                sim.tb.dut_c = rng32(rng);
                sim.tb.dut_cfg_n = 12;
                sim.tb.eval();
                if (sim.tb.dut_in_valid && sim.tb.dut_in_ready) {
                    ++sent;
                }
                sim.tick();
            }
            if (sent != k) {
                ++total_mis;
            }
            // R5: Wait 3 + (trial % 6) cycles with out_ready=0 so k transactions advance into multiplier cores
            sim.tb.dut_in_valid = 0;
            const int settle_cyc = 3 + (trial % 6);
            for (int s = 0; s < settle_cyc; ++s) {
                sim.tb.eval();
                sim.tick();
            }

            const int rst_len = 1 + (trial % 4);
            sim.reset_both(rst_len);

            // Check zero stale outputs for 35 cycles
            sim.tb.dut_in_valid = 0;
            sim.tb.dut_out_ready = 1;
            for (int p = 0; p < 35; ++p) {
                sim.tb.eval();
                if (sim.tb.dut_out_valid || sim.tb.ref_out_valid) {
                    ++total_mis;
                }
                sim.tick();
            }

            // Follow with __RST_POST_TX__ differential transactions
            auto st = run_diff_stream(
                sim,
                __RST_POST_TX__,
                [&](uint64_t) {
                    return Tx{rng32(rng), rng32(rng), rng32(rng), static_cast<uint8_t>(rng32(rng) % 13U)};
                },
                [](uint64_t& r) { return (rng32(r) % 10U) < 8U; },
                seed ^ (0xC100ULL + uint64_t(k * 100 + trial)),
                false,
                false
            );
            total_acc += st.accepted;
            total_comp += st.completed;
            total_ref_comp += st.ref_completed;
            total_mis += st.mismatches;
        }
    }

    // 2. Deep in-flight reset: fill >= LANES + 2 (with tokens in u_add/u_pack), __DEEP_RST_TRIALS__ trials
    for (int trial = 0; trial < __DEEP_RST_TRIALS__; ++trial) {
        sim.reset_both();
        uint64_t sent = 0;
        sim.tb.dut_out_ready = 0;
        sim.tb.ref_in_valid = 0;
        sim.tb.ref_out_ready = 1;
        const uint64_t target_flight = static_cast<uint64_t>(lanes) + 6ULL;
        for (int guard = 0; guard < 350 && sent < target_flight; ++guard) {
            sim.tb.dut_in_valid = 1;
            sim.tb.dut_a = rng32(rng);
            sim.tb.dut_b = rng32(rng);
            sim.tb.dut_c = rng32(rng);
            sim.tb.dut_cfg_n = (guard % 3 == 0) ? 0 : 12;
            sim.tb.eval();
            if (sim.tb.dut_in_valid && sim.tb.dut_in_ready) {
                ++sent;
            }
            sim.tick();
        }
        // Tick a few cycles under stall so pipeline reaches pack_skid + add
        sim.tb.dut_in_valid = 0;
        for (int w = 0; w < 24; ++w) {
            sim.tb.eval();
            if (sim.tb.dut_out_valid) break;
            sim.tick();
        }
        sim.tick();
        if (sent < static_cast<uint64_t>(lanes + 2)) {
            ++total_mis;
        }
        sim.reset_both(2 + (trial % 3));
        auto st = run_diff_stream(
            sim,
            __DEEP_RST_POST_TX__,
            [&](uint64_t) {
                return Tx{rng32(rng), rng32(rng), rng32(rng), static_cast<uint8_t>(rng32(rng) % 13U)};
            },
            [](uint64_t&) { return true; },
            seed ^ (0xC200ULL + uint64_t(trial)),
            false,
            false
        );
        total_acc += st.accepted;
        total_comp += st.completed;
        total_ref_comp += st.ref_completed;
        total_mis += st.mismatches;
    }

    // 3. Long backpressure bursts (90-cycle period: hold out_ready=0 for 55 cycles, out_ready=1 for 35 cycles) + mixed zero/NaR & cfg_n 0..12
    sim.reset_both();
    uint64_t bp_phase = 0;
    auto st_bp = run_diff_stream(
        sim,
        __BP_TX__,
        [&](uint64_t idx) {
            Tx t;
            t.n = static_cast<uint8_t>(idx % 13ULL);
            const uint64_t kind = (idx / 13ULL) % 16ULL;
            t.a = (kind == 0) ? 0x00000000U : ((kind == 1) ? 0x80000000U : rng32(rng));
            t.b = (kind == 2) ? 0x00000000U : ((kind == 3) ? 0x80000000U : rng32(rng));
            t.c = (kind == 4) ? 0x80000000U : rng32(rng);
            return t;
        },
        [&](uint64_t&) {
            const uint64_t ph = (bp_phase++) % 90ULL;
            return ph >= 55ULL;
        },
        seed ^ 0xC300ULL,
        false,
        true
    );
    total_acc += st_bp.accepted;
    total_comp += st_bp.completed;
    total_ref_comp += st_bp.ref_completed;
    total_mis += st_bp.mismatches;

    DiffStats agg{total_acc, total_comp, total_ref_comp, total_mis, 1, 0};
    print_result("T_COV_EXT", lanes, agg);
}

} // namespace cov_ext

int main(int argc, char** argv) {
    if (argc >= 5 && std::string(argv[1]) == "T_COV_EXT") {
        try {
            const uint64_t seed = std::stoull(argv[3]);
            const int lanes = std::stoi(argv[4]);
            Sim sim(argc, argv);
            cov_ext::run_cov_ext(sim, seed, lanes);
            return 0;
        } catch (const std::exception& e) {
            std::cerr << "ERROR: " << e.what() << '\n';
            return 1;
        }
    }
    return harness_main(argc, argv);
}
'''


def _run_logged(args: list[str], cwd: Path, log_path: Path) -> str:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    res = subprocess.run(
        args,
        cwd=cwd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        errors="replace",
    )
    log_path.write_text(res.stdout, encoding="utf-8")
    if res.returncode != 0:
        print(res.stdout[-4000:], file=sys.stderr, flush=True)
        raise RuntimeError(f"Command failed ({res.returncode}): {' '.join(args)} [see {log_path}]")
    return res.stdout


def build_cov(lanes: int, out_dir: Path, force: bool = False) -> Path:
    target = out_dir / f"obj_cov_L{lanes}"
    binary = target / "Vmac_f_mo_diff_tb"
    if force and target.exists():
        shutil.rmtree(target)
    if binary.is_file() and not force:
        return binary

    target.mkdir(parents=True, exist_ok=True)
    rel_root = Path(os.path.relpath(ROOT, target)).as_posix()
    rtl_sources = [p.strip() for p in (ROOT / "rtl" / "mac_f_mo_active.f").read_text(encoding="utf-8").splitlines() if p.strip()]
    paths = rtl_sources + ["tb/mac_f_mo_diff_tb.sv", "tb/mac_f_mo_cov_bins.sv"]
    (target / "sources.f").write_text("".join(f"{rel_root}/{p}\n" for p in paths), encoding="utf-8")
    cpp_src = (
        COV_MAIN_CPP_TEMPLATE
        .replace("__HARNESS_REL__", f"{rel_root}/tb/mac_f_mo_harness.cpp")
        .replace("__RST_K_TRIALS__", str(COV_EXT_RST_K_TRIALS))
        .replace("__RST_POST_TX__", str(COV_EXT_RST_POST_TX))
        .replace("__DEEP_RST_TRIALS__", str(COV_EXT_DEEP_RST_TRIALS))
        .replace("__DEEP_RST_POST_TX__", str(COV_EXT_DEEP_RST_POST_TX))
        .replace("__BP_TX__", str(COV_EXT_BP_TX))
    )
    (target / "cov_main.cpp").write_text(cpp_src, encoding="utf-8")

    gen_log = out_dir / "logs" / f"build_cov_gen_L{lanes}.log"
    make_log = out_dir / "logs" / f"build_cov_make_L{lanes}.log"
    gen_args = [
        "verilator",
        "--cc",
        "--exe",
        "--timing",
        "--timescale-override",
        "1ns/1ps",
        "--assert",
        "-Wall",
        "--coverage-line",
        "--coverage-toggle",
        f"-I{rel_root}/rtl",
        f"-GLANES={lanes}",
        "--top-module",
        "mac_f_mo_diff_tb",
        "-f",
        "sources.f",
        "cov_main.cpp",
        "--Mdir",
        ".",
        "-CFLAGS",
        "-O3 -std=c++17",
    ]
    _run_logged(gen_args, target, gen_log)
    _run_logged(["make", "-f", "Vmac_f_mo_diff_tb.mk", "-j4", "CURDIR=."], target, make_log)
    print(f"BUILD_COV_PASS lanes={lanes} bin={binary.relative_to(ROOT)}", flush=True)
    return binary


def run_cov_one(lanes: int, test_id: str, count: int, seed: int, out_dir: Path) -> None:
    binary = out_dir / f"obj_cov_L{lanes}" / "Vmac_f_mo_diff_tb"
    if not binary.is_file():
        binary = build_cov(lanes, out_dir)
    dat_dir = out_dir / "dat"
    bins_dir = out_dir / "bins"
    dat_dir.mkdir(parents=True, exist_ok=True)
    bins_dir.mkdir(parents=True, exist_ok=True)

    dat_path = (dat_dir / f"{test_id}_L{lanes}.dat").relative_to(ROOT).as_posix()
    bins_path = (bins_dir / f"{test_id}_L{lanes}.json").relative_to(ROOT).as_posix()
    log_path = out_dir / "logs" / f"{test_id}_L{lanes}.log"
    args = [
        str(binary),
        test_id,
        str(count),
        str(seed),
        str(lanes),
        f"+COV_DAT={dat_path}",
        f"+COV_BINS_OUT={bins_path}",
    ]
    out = _run_logged(args, ROOT, log_path)
    for ln in out.splitlines():
        if ln.startswith(("RESULT ", "METRIC ")):
            print(ln, flush=True)


def read_mo_coverage_dat(dat_path: Path) -> dict[tuple[str, int, str, str], tuple[dict, int]]:
    """Parse Verilator coverage .dat strictly keeping ONLY rtl/mac_f_mo/*.sv counters (T-C1)."""
    counters: dict[tuple[str, int, str, str], tuple[dict, int]] = {}
    for line in dat_path.read_text(encoding="utf-8", errors="replace").splitlines():
        if not line.startswith("C "):
            continue
        try:
            key_str = line.split("'", 2)[1]
            hit_cnt = int(line.rsplit(" ", 1)[1])
        except (IndexError, ValueError):
            continue
        fields = dict(tok.split("\x02", 1) for tok in key_str.split("\x01") if "\x02" in tok)
        f_raw = fields.get("f", "").replace("\\", "/")
        # Strictly require rtl/mac_f_mo/ and reject everything else (e.g., rtl/mac_f/, tb/, etc.)
        if "rtl/mac_f_mo/" not in f_raw:
            continue
        source = "rtl/mac_f_mo/" + f_raw.rsplit("rtl/mac_f_mo/", 1)[1]
        if not _is_mo_own(source.rsplit("/", 1)[1]):
            continue
        page = fields.get("page", "")
        cat = page.split("/")[0]
        if cat not in ("v_line", "v_branch", "v_toggle"):
            continue
        lineno = int(fields.get("l", "0") or "0")
        hier = fields.get("h", "")
        sig_or_col = fields.get("n", fields.get("c", fields.get("o", "")))
        # Aggregate per unique (source, lineno, cat, key_suffix) so merged LANES preserve exact point identity
        uid = (source, lineno, cat, key_str)
        fields_copy = {**fields, "source": source, "cat": cat, "lineno": lineno, "hier": hier, "detail": sig_or_col}
        if uid in counters:
            counters[uid] = (counters[uid][0], counters[uid][1] + hit_cnt)
        else:
            counters[uid] = (fields_copy, hit_cnt)
    return counters


_FILE_LINE_RE = re.compile(r"^(rtl/mac_f_mo/[A-Za-z0-9_]+\.sv):(\d+)(?:-(\d+))?$")
_PLACEHOLDER_STRS = {"", "-", "--", "tbd", "n/a", "na", "none", "todo", "..."}


def parse_and_validate_waivers(waiver_path: Path, repo_root: Path = ROOT) -> list[dict]:
    """Parse docs/waivers_mac_f_mo_coverage.md and validate every field against disk sources (T-C2)."""
    if not waiver_path.is_file():
        raise FileNotFoundError(f"Missing waiver document: {waiver_path}")
    waivers: list[dict] = []
    line_cache: dict[str, list[str]] = {}
    for raw_no, raw_ln in enumerate(waiver_path.read_text(encoding="utf-8").splitlines(), start=1):
        s = raw_ln.strip()
        if not s.startswith("|"):
            continue
        cols = [c.strip() for c in s.strip("|").split("|")]
        if len(cols) < 5:
            raise ValueError(f"{waiver_path.name}:{raw_no}: Waiver row must have 5 columns (got {len(cols)})")
        if cols[0] in ("File:Dòng", "File:Line") or all(set(c) <= {"-", ":"} for c in cols if c):
            continue
        file_loc, cov_type, lanes_str, reason, proof = [c.strip("` ") for c in cols[:5]]
        m = _FILE_LINE_RE.match(file_loc)
        if not m:
            raise ValueError(f"{waiver_path.name}:{raw_no}: Invalid File:Dòng '{file_loc}' (must be rtl/mac_f_mo/<file>.sv:<line>)")
        rel_file = m.group(1)
        start_ln = int(m.group(2))
        end_ln = int(m.group(3)) if m.group(3) else start_ln
        src_path = repo_root / rel_file
        if not src_path.is_file():
            raise ValueError(f"{waiver_path.name}:{raw_no}: Source file does not exist: {rel_file}")
        if rel_file not in line_cache:
            line_cache[rel_file] = src_path.read_text(encoding="utf-8", errors="replace").splitlines()
        max_ln = len(line_cache[rel_file])
        if start_ln < 1 or end_ln < start_ln or end_ln > max_ln:
            raise ValueError(
                f"{waiver_path.name}:{raw_no}: Line range {start_ln}..{end_ln} out of bounds for {rel_file} (1..{max_ln})"
            )
        if cov_type not in ("v_line", "v_branch", "v_toggle", "all"):
            raise ValueError(f"{waiver_path.name}:{raw_no}: Invalid waiver category '{cov_type}'")
        if not lanes_str or lanes_str.lower() in _PLACEHOLDER_STRS:
            raise ValueError(f"{waiver_path.name}:{raw_no}: Missing LANES specification")
        if reason.lower() in _PLACEHOLDER_STRS or len(reason) < 8:
            raise ValueError(f"{waiver_path.name}:{raw_no}: Missing or empty Lý do không đạt được")
        if proof.lower() in _PLACEHOLDER_STRS or len(proof) < 8:
            raise ValueError(f"{waiver_path.name}:{raw_no}: Missing or empty Bằng chứng")

        waivers.append(
            {
                "source": rel_file,
                "start_line": start_ln,
                "end_line": end_ln,
                "type": cov_type,
                "lanes": lanes_str,
                "reason": reason,
                "proof": proof,
            }
        )
    return waivers


def check_coverage_logs(logs_dir: Path) -> tuple[bool, list[str]]:
    """Verify full Plan 6 counts (T2..T10) AND mandatory T_COV_EXT across LANES={1,2,4} (T-C3, R4)."""
    if not logs_dir.is_dir():
        return False, [f"Missing logs directory: {logs_dir}"]
    pat = re.compile(
        r"^RESULT\s+test=(\S+)\s+lanes=(\d+)\s+accepted=(\d+)\s+completed=(\d+)\s+mismatches=(\d+)\s+(PASS|FAIL)\b"
    )
    found: dict[tuple[str, int], tuple[int, int, int, str]] = {}
    errors: list[str] = []

    for log_path in sorted(logs_dir.glob("*.log")):
        for ln in log_path.read_text(encoding="utf-8", errors="replace").splitlines():
            m = pat.match(ln.strip())
            if not m:
                continue
            tid, lanes, acc, comp, mis, status = (
                m.group(1), int(m.group(2)), int(m.group(3)), int(m.group(4)), int(m.group(5)), m.group(6)
            )
            if status != "PASS" or mis != 0:
                errors.append(f"Failed result in {log_path.name}: {ln.strip()}")
            found[(tid, lanes)] = (acc, comp, mis, status)

    req_tests = {k: v for k, v in EXPECTED_ACCEPTED.items() if k != "T1"}
    for lanes in EXPECTED_LANES:
        for tid, exp_acc in req_tests.items():
            key = (tid, lanes)
            if key not in found:
                errors.append(f"Missing {tid} L{lanes}")
                continue
            acc, comp, mis, status = found[key]
            if status != "PASS" or mis != 0:
                errors.append(f"{tid} L{lanes} did not PASS clean (status={status}, mismatches={mis})")
            if acc != exp_acc or comp != exp_acc:
                errors.append(f"{tid} L{lanes} count mismatch: accepted={acc}, completed={comp}, expected={exp_acc}")

        ext_key = ("T_COV_EXT", lanes)
        exp_ext = expected_cov_ext_accepted(lanes)
        if ext_key not in found:
            errors.append(f"Missing T_COV_EXT L{lanes}")
            continue
        acc, comp, mis, status = found[ext_key]
        if status != "PASS" or mis != 0:
            errors.append(f"T_COV_EXT L{lanes} did not PASS clean (status={status}, mismatches={mis})")
        if acc != exp_ext or comp != exp_ext:
            errors.append(f"T_COV_EXT L{lanes} count mismatch: accepted={acc}, completed={comp}, expected={exp_ext}")

    return len(errors) == 0, errors


def _canonical_point_key(fields: dict) -> tuple[str, int, str, str]:
    """Cross-LANES structural point key normalized by relative source, line, category, and signal/column."""
    return (
        fields["source"],
        int(fields["lineno"]),
        fields["cat"],
        f"{fields.get('o', '')}|{fields.get('c', '')}|{fields.get('page', '')}",
    )


def _waiver_matches(waiver: dict, source: str, lineno: int, cat: str, lanes_tag: str) -> bool:
    if waiver["source"] != source:
        return False
    if not (waiver["start_line"] <= lineno <= waiver["end_line"]):
        return False
    if waiver["type"] not in ("all", cat):
        return False
    if lanes_tag != "merged":
        w_lanes = [tok.strip() for tok in re.split(r"[,/ ]+", waiver["lanes"]) if tok.strip()]
        if "all" not in [t.lower() for t in w_lanes] and lanes_tag.lstrip("L") not in w_lanes and lanes_tag not in w_lanes:
            return False
    return True


def _metrics_from_counts(counts: dict[str, list[int]]) -> dict[str, dict]:
    """Compute hit/total/percent matching report_nf_f_coverage.py (line = v_line + v_branch)."""
    c = {k: list(counts.get(k, [0, 0])) for k in ("v_line", "v_branch", "v_toggle")}
    c["v_line"] = [c["v_line"][0] + c["v_branch"][0], c["v_line"][1] + c["v_branch"][1]]
    out = {}
    for k in ("v_line", "v_branch", "v_toggle"):
        hit, tot = c[k]
        pct = (100.0 * hit / tot) if tot > 0 else 100.0
        out[k] = {
            "hit": hit,
            "total": tot,
            "percent": pct,
            "threshold_percent": STRUCTURAL_THRESHOLDS[k],
            "met": (pct >= STRUCTURAL_THRESHOLDS[k]) if tot > 0 else False,
        }
    return out


def compute_structural_report(
    dat_files_by_lanes: dict[int, list[Path]],
    waivers: list[dict],
    out_dir: Path | None = None,
    repo_root: Path = ROOT,
) -> dict:
    """Compute raw and after-waiver structural coverage per file & total for LANES={1,2,4} and merged."""
    per_lanes: dict[str, dict] = {}
    merged_raw_pts: dict[tuple[str, int, str, str], dict] = {}
    merged_hits: dict[tuple[str, int, str, str], int] = defaultdict(int)

    for lanes, dat_list in sorted(dat_files_by_lanes.items()):
        combined_uid: dict[tuple[str, int, str, str], tuple[dict, int]] = {}
        for dp in dat_list:
            data = read_mo_coverage_dat(dp)
            for uid, (fields, cnt) in data.items():
                if uid not in combined_uid:
                    combined_uid[uid] = (fields, cnt)
                else:
                    combined_uid[uid] = (combined_uid[uid][0], combined_uid[uid][1] + cnt)
                ck = _canonical_point_key(fields)
                merged_raw_pts.setdefault(ck, fields)
                merged_hits[ck] += cnt

        per_lanes[f"L{lanes}"] = _summarize_point_map(
            combined_uid.values(), waivers=waivers, lanes_tag=f"L{lanes}", out_dir=out_dir, repo_root=repo_root
        )

    merged_items = [(fields, merged_hits[ck]) for ck, fields in merged_raw_pts.items()]
    per_lanes["merged"] = _summarize_point_map(
        merged_items, waivers=waivers, lanes_tag="merged", out_dir=out_dir, repo_root=repo_root
    )
    return per_lanes


def _summarize_point_map(
    items,
    *,
    waivers: list[dict],
    lanes_tag: str,
    out_dir: Path | None,
    repo_root: Path,
) -> dict:
    total_raw = defaultdict(lambda: [0, 0])
    total_adj = defaultdict(lambda: [0, 0])
    by_file_raw: dict[str, dict[str, list[int]]] = defaultdict(lambda: defaultdict(lambda: [0, 0]))
    by_file_adj: dict[str, dict[str, list[int]]] = defaultdict(lambda: defaultdict(lambda: [0, 0]))
    unhit: list[dict] = []
    waived_cnt = 0

    for fields, cnt in items:
        cat = fields["cat"]
        src = fields["source"]
        ln = int(fields["lineno"])
        total_raw[cat][0] += int(cnt > 0)
        total_raw[cat][1] += 1
        by_file_raw[src][cat][0] += int(cnt > 0)
        by_file_raw[src][cat][1] += 1

        is_waived = (cnt == 0) and any(_waiver_matches(w, src, ln, cat, lanes_tag) for w in waivers)
        if is_waived:
            waived_cnt += 1
            continue

        total_adj[cat][0] += int(cnt > 0)
        total_adj[cat][1] += 1
        by_file_adj[src][cat][0] += int(cnt > 0)
        by_file_adj[src][cat][1] += 1
        if cnt == 0:
            unhit.append({"source": src, "line": ln, "category": cat, "detail": fields.get("detail", ""), "hier": fields.get("hier", "")})

    if out_dir is not None:
        (out_dir / f"unhit_{lanes_tag}.json").write_text(json.dumps(unhit, indent=2) + "\n", encoding="utf-8")

    files_summary = {
        src: {"raw": _metrics_from_counts(by_file_raw[src]), "after_waiver": _metrics_from_counts(by_file_adj[src])}
        for src in sorted(by_file_raw)
    }
    raw_m = _metrics_from_counts(total_raw)
    adj_m = _metrics_from_counts(total_adj)
    return {
        "raw": raw_m,
        "after_waiver": adj_m,
        "all_thresholds_met": all(adj_m[k]["met"] for k in ("v_line", "v_branch", "v_toggle")),
        "waived_count": waived_cnt,
        "unhit_count": len(unhit),
        "by_file": files_summary,
    }


def expected_functional_bins(lanes: int) -> dict[str, int]:
    """Return all mandatory M2-F bin names and minimum required hit counts for a given LANES."""
    reqs: dict[str, int] = {}
    for k in range(lanes + 1):
        reqs[f"mul_occ/{k}"] = 100
    if lanes > 1:
        for l in range(lanes):
            reqs[f"ooo_hold_wait/lane_{l}"] = 100
        reqs["wr_ptr/wrap"] = 100
    for l in range(lanes):
        reqs[f"hold_dur/lane_{l}_ge1"] = 100
        reqs[f"hold_dur/lane_{l}_ge4"] = 100
        reqs[f"hold_dur/lane_{l}_ge12"] = 100
        reqs[f"wr_ptr/dispatch_lane_{l}"] = 100
        reqs[f"wr_ptr/ops_stall_lane_{l}"] = 100
        reqs[f"bypass_zero/lane_{l}"] = 100
        reqs[f"bypass_nar/lane_{l}"] = 100
        for n in range(13):
            reqs[f"cfg_n/lane_{l}_n_{n}"] = 100
    reqs["merge_stall/add_not_ready"] = 100
    reqs["pack_skid/both_full"] = 100
    for k in range(1, lanes + 1):
        reqs[f"reset_inflight/k_{k}"] = 20
    reqs["reset_inflight/ge_lanes_plus2_in_add_pack"] = 20
    for r in (13, 14, 15):
        reqs[f"cfg_n_reject/n_{r}"] = 100
    return reqs


def evaluate_functional_bins(bins_by_lanes: dict[int, Counter[str]]) -> dict:
    """Evaluate 100% functional bin thresholds across LANES={1, 2, 4}."""
    per_lanes: dict[str, dict] = {}
    all_ok = True
    for lanes, counts in sorted(bins_by_lanes.items()):
        reqs = expected_functional_bins(lanes)
        failed = [
            {"bin": b, "hits": int(counts.get(b, 0)), "required": min_hits}
            for b, min_hits in reqs.items()
            if int(counts.get(b, 0)) < min_hits
        ]
        if failed:
            all_ok = False
        per_lanes[f"L{lanes}"] = {
            "total_bins": len(reqs),
            "passed_bins": len(reqs) - len(failed),
            "failed_bins": failed,
            "counts": {b: int(counts.get(b, 0)) for b in reqs},
        }
    return {"all_passed": all_ok, "per_lanes": per_lanes}


def generate_report(out_dir: Path, waiver_path: Path = DEFAULT_WAIVER_DOC) -> tuple[dict, int]:
    waivers = parse_and_validate_waivers(waiver_path, repo_root=ROOT)
    logs_ok, log_errs = check_coverage_logs(out_dir / "logs")
    if not logs_ok:
        raise RuntimeError("Coverage log gate failed:\n" + "\n".join(log_errs))

    dat_by_lanes: dict[int, list[Path]] = {}
    bins_by_lanes: dict[int, Counter[str]] = {}
    for lanes in EXPECTED_LANES:
        dats = sorted((out_dir / "dat").glob(f"*_L{lanes}.dat"))
        if not dats:
            raise FileNotFoundError(f"Missing .dat files for LANES={lanes} in {out_dir / 'dat'}")
        dat_by_lanes[lanes] = dats

        agg_bins: Counter[str] = Counter()
        for bf in sorted((out_dir / "bins").glob(f"*_L{lanes}.json")):
            data = json.loads(bf.read_text(encoding="utf-8"))
            agg_bins.update(data.get("bins", {}))
        bins_by_lanes[lanes] = agg_bins

    structural = compute_structural_report(dat_by_lanes, waivers, out_dir=out_dir, repo_root=ROOT)
    functional = evaluate_functional_bins(bins_by_lanes)

    # SPEC §7 note: M2-S below threshold MUST still report real numbers & record FAIL without stopping report
    plan6_tx_total = sum(v for k, v in EXPECTED_ACCEPTED.items() if k != "T1")
    lines = [
        "# Tổng hợp Plan 10 M2 — Độ phủ cấu trúc & chức năng (`rtl/mac_f_mo/*.sv`)",
        "",
        f"- Ngày tạo: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "- Phạm vi cấu trúc: **chỉ** 11 file trong `rtl/mac_f_mo/*.sv` (đã loại bỏ hoàn toàn `rtl/mac_f/*`, module chung và testbench).",
        "- Cách tính theo `report_nf_f_coverage.py`: `line = v_line + v_branch`, `branch = v_branch`, `toggle = v_toggle`. Ngưỡng SPEC §7: line ≥ 95 %, branch ≥ 90 %, toggle ≥ 85 %.",
        f"- Số lượng waiver trong `{waiver_path.relative_to(ROOT).as_posix()}`: **{len(waivers)}**.",
        "",
        "## 0. Khối lượng giao dịch mô phỏng (Plan 6 chuẩn + bổ sung định hướng `T_COV_EXT`)",
        "",
        "| `LANES` | `T2..T10` chuẩn Plan 6 (GD) | Bổ sung `T_COV_EXT` (GD) | Mục đích thêm `T_COV_EXT` (`mismatches=0`) |",
        "|---:|---:|---:|---|",
        f"| 1 | {plan6_tx_total:,} | {expected_cov_ext_accepted(1):,} | Đóng bin reset đang bay (`k=1`, `k>=LANES+2`) và backpressure 55/90 chu kỳ (`hold_valid_q >= 12`, `pack_skid`) |",
        f"| 2 | {plan6_tx_total:,} | {expected_cov_ext_accepted(2):,} | Đóng bin reset đang bay (`k=1..2`, `k>=LANES+2`) và backpressure sâu 2 làn |",
        f"| 4 | {plan6_tx_total:,} | {expected_cov_ext_accepted(4):,} | Đóng bin reset đang bay (`k=1..4`, `k>=LANES+2`) và backpressure sâu 4 làn |",
        "",
        "## 1. Bảng độ phủ cấu trúc (`M2-S`)",
        "",
        "| Cấu hình | Line thô (%) | Branch thô (%) | Toggle thô (%) | Line sau waiver | Branch sau waiver | Toggle sau waiver | Trạng thái SPEC §7 |",
        "|---|---:|---:|---:|---:|---:|---:|:---:|",
    ]
    for tag in ("L1", "L2", "L4", "merged"):
        s = structural[tag]
        r, a = s["raw"], s["after_waiver"]
        lbl = "`LANES=1`" if tag == "L1" else ("`LANES=2`" if tag == "L2" else ("`LANES=4`" if tag == "L4" else "**Hợp nhất (1/2/4)**"))
        st = "PASS" if s["all_thresholds_met"] else "FAIL"
        lines.append(
            f"| {lbl} | {r['v_line']['percent']:.2f}% ({r['v_line']['hit']}/{r['v_line']['total']}) | "
            f"{r['v_branch']['percent']:.2f}% ({r['v_branch']['hit']}/{r['v_branch']['total']}) | "
            f"{r['v_toggle']['percent']:.2f}% ({r['v_toggle']['hit']}/{r['v_toggle']['total']}) | "
            f"{a['v_line']['percent']:.2f}% | {a['v_branch']['percent']:.2f}% | {a['v_toggle']['percent']:.2f}% | **{st}** |"
        )

    lines.extend([
        "",
        "### Chi tiết theo từng file `rtl/mac_f_mo/*.sv` (bản hợp nhất `L1+L2+L4`)",
        "",
        "| File | Line thô | Branch thô | Toggle thô | Line sau waiver | Branch sau waiver | Toggle sau waiver |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ])
    for src, fs in structural["merged"]["by_file"].items():
        r, a = fs["raw"], fs["after_waiver"]
        lines.append(
            f"| `{src}` | {r['v_line']['percent']:.2f}% | {r['v_branch']['percent']:.2f}% | {r['v_toggle']['percent']:.2f}% | "
            f"{a['v_line']['percent']:.2f}% | {a['v_branch']['percent']:.2f}% | {a['v_toggle']['percent']:.2f}% |"
        )

    lines.extend([
        "",
        "## 2. Độ phủ chức năng đa làn (`M2-F`)",
        "",
        "- **Định nghĩa bin đã duyệt (§7a):** (1) `mul_occ/k`: số làn có `core_ready = 0`, gồm cả làn đang tính và làn đang giữ `hold_valid_q`; (2) `ooo_hold_wait`: làn `l` hoàn tất khi làn tại `rd_ptr` chưa xong (`!lane_done_vld[rd_ptr]`); (7) `reset_inflight/k`: `in_flight_q == k` trên toàn pipeline (sau bước chờ đẩy giao dịch vào làn nhân).",
        "",
        "| `LANES` | Bin đạt / Tổng | Số bin trượt | Chi tiết bin trượt (nếu có) |",
        "|---:|---:|---:|---|",
    ])
    for lanes in EXPECTED_LANES:
        fl = functional["per_lanes"][f"L{lanes}"]
        fdesc = ", ".join(f"{x['bin']}={x['hits']}/{x['required']}" for x in fl["failed_bins"][:8]) if fl["failed_bins"] else "—"
        lines.append(f"| {lanes} | {fl['passed_bins']}/{fl['total_bins']} | {len(fl['failed_bins'])} | {fdesc} |")
    lines.append("")

    (out_dir / "summary.md").write_text("\n".join(lines), encoding="utf-8")
    payload = {
        "waivers": waivers,
        "structural": structural,
        "functional": functional,
        "m2_s_pass": structural["merged"]["all_thresholds_met"],
        "m2_f_pass": functional["all_passed"],
    }
    (out_dir / "coverage_summary.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # M2-S below threshold does NOT halt Plan 10, but M2-F failure MUST return non-zero
    return payload, (0 if functional["all_passed"] else 1)


def _configure_utf8_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


def main(argv: list[str] | None = None) -> int:
    _configure_utf8_stdio()
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    for name in ("build", "run", "report", "all"):
        p = sub.add_parser(name)
        p.add_argument("--out", required=True)
        p.add_argument("--waivers", default=str(DEFAULT_WAIVER_DOC))
        p.add_argument("--seed", type=int, default=1)
        p.add_argument("--force", action="store_true")
        if name in ("build", "run"):
            p.add_argument("--lanes", type=int, choices=[1, 2, 4], required=True)
        if name == "run":
            p.add_argument("--test", required=True)
            p.add_argument("--count", type=int, default=None)

    p_c = sub.add_parser("check")
    p_c.add_argument("--out", required=True)
    p_c.add_argument("--waivers", default=None)

    args = ap.parse_args(argv)
    raw_out = Path(args.out)
    out_dir = (raw_out if raw_out.is_absolute() else ROOT / raw_out).resolve()

    if args.cmd == "check":
        ok_logs, errs = check_coverage_logs(out_dir / "logs" if (out_dir / "logs").is_dir() else out_dir)
        if not ok_logs:
            print("COV_CHECK_FAIL", file=sys.stderr)
            for e in errs:
                print(f"  - {e}", file=sys.stderr)
            return 1
        if args.waivers:
            parse_and_validate_waivers(Path(args.waivers), repo_root=ROOT)
        print("COV_CHECK_PASS", flush=True)
        return 0

    if not out_dir.is_relative_to((ROOT / "results").resolve()):
        raise SystemExit("--out must stay under results/")
    out_dir.mkdir(parents=True, exist_ok=True)

    waiver_path = Path(args.waivers)
    if not waiver_path.is_absolute():
        waiver_path = ROOT / waiver_path

    if args.cmd == "build":
        build_cov(args.lanes, out_dir, force=args.force)
        return 0
    if args.cmd == "run":
        tid = args.test.upper()
        cnt = args.count if args.count is not None else DEFAULT_COUNTS.get(tid, 10_000)
        run_cov_one(args.lanes, tid, cnt, args.seed, out_dir)
        return 0
    if args.cmd == "report":
        payload, rc = generate_report(out_dir, waiver_path=waiver_path)
        print(
            f"M2-S_merged={payload['m2_s_pass']} M2-F={payload['m2_f_pass']}",
            flush=True,
        )
        return rc

    # cmd == "all"
    for lanes in EXPECTED_LANES:
        build_cov(lanes, out_dir, force=args.force)
    for tid in COV_TESTS:
        cnt = DEFAULT_COUNTS.get(tid, 15_000)
        for lanes in EXPECTED_LANES:
            run_cov_one(lanes, tid, cnt, args.seed, out_dir)
    payload, rc = generate_report(out_dir, waiver_path=waiver_path)
    print(f"COVERAGE_DONE m2_s={payload['m2_s_pass']} m2_f={payload['m2_f_pass']}", flush=True)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
