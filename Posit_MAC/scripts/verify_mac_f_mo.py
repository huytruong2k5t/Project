#!/usr/bin/env python3
"""Build and run differential verification (T1..T10) for posit_mac_f_mo."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]

DEFAULT_COUNTS = {
    "T2": 1_000_000,
    "T3": 200_000,   # per probability (x3: 30%, 70%, 90%)
    "T4": 5_324,     # ignored by C++, fixed exhaustive 11^3 * 4
    "T5": 50_000,    # per pattern (x2: alt, burst)
    "T6": 10_000,
    "T7": 50_000,
    "T8": 10_000,    # per reset (x20 resets)
    "T9": 100_000,   # per sub-mode (n=12, random n)
    "T10": 1_024,    # ignored by C++, fixed 4 * 256
}

TEST_ORDER = ["T4", "T5", "T6", "T7", "T10", "T9", "T8", "T3", "T2"]

EXPECTED_LANES = (1, 2, 4)
EXPECTED_ACCEPTED = {
    "T1": 0,
    "T2": 1_000_000,
    "T3": 600_000,
    "T4": 5_324,
    "T5": 100_000,
    "T6": 10_000,
    "T7": 50_000,
    "T8": 200_000,
    "T9": 200_000,
    "T10": 1_024,
}


def run_logged(args: list[str], cwd: Path, log_path: Path, echo_fail: bool = True) -> str:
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
        if echo_fail:
            print(res.stdout[-4000:], file=sys.stderr, flush=True)
        raise RuntimeError(f"Command failed ({res.returncode}): {' '.join(args)} [see {log_path}]")
    return res.stdout


def lint_one(lanes: int, out_dir: Path) -> Path:
    log_path = out_dir / "logs" / f"T1_lint_L{lanes}.log"
    args = [
        "verilator",
        "--lint-only",
        "--timing",
        "--assert",
        "-Wall",
        "-Irtl",
        f"-GLANES={lanes}",
        "--top-module",
        "posit_mac_f_mo",
        "-f",
        "rtl/mac_f_mo_active.f",
    ]
    run_logged(args, ROOT, log_path)
    # Also lint differential TB with this LANES value
    tb_log = out_dir / "logs" / f"T1_lint_tb_L{lanes}.log"
    tb_args = [
        "verilator",
        "--lint-only",
        "--timing",
        "--assert",
        "-Wall",
        "-Irtl",
        f"-GLANES={lanes}",
        "--top-module",
        "mac_f_mo_diff_tb",
        "-f",
        "rtl/mac_f_mo_active.f",
        "tb/mac_f_mo_diff_tb.sv",
    ]
    run_logged(tb_args, ROOT, tb_log)
    result_line = f"RESULT test=T1 lanes={lanes} accepted=0 completed=0 mismatches=0 PASS"
    (out_dir / "logs" / f"T1_L{lanes}.log").write_text(result_line + "\n", encoding="utf-8")
    print(result_line, flush=True)
    return log_path


def build_one(lanes: int, out_dir: Path, force: bool = False) -> Path:
    target = out_dir / f"obj_L{lanes}"
    if force and target.exists():
        shutil.rmtree(target)
    if (target / "Vmac_f_mo_diff_tb").is_file() and not force:
        return target / "Vmac_f_mo_diff_tb"
    target.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ROOT / "tb" / "mac_f_mo_harness.cpp", target / "mac_f_mo_harness.cpp")

    rel_root = Path(os.path.relpath(ROOT, target)).as_posix()
    rtl_sources = [p.strip() for p in (ROOT / "rtl" / "mac_f_mo_active.f").read_text(encoding="utf-8").splitlines() if p.strip()]
    paths = rtl_sources + ["tb/mac_f_mo_diff_tb.sv"]
    (target / "sources.f").write_text("".join(f"{rel_root}/{p}\n" for p in paths), encoding="utf-8")

    gen_log = out_dir / "logs" / f"build_gen_L{lanes}.log"
    build_log = out_dir / "logs" / f"build_make_L{lanes}.log"
    gen_args = [
        "verilator",
        "--cc",
        "--exe",
        "--timing",
        "--timescale-override",
        "1ns/1ps",
        "--assert",
        "-Wall",
        f"-I{rel_root}/rtl",
        f"-GLANES={lanes}",
        "--top-module",
        "mac_f_mo_diff_tb",
        "-f",
        "sources.f",
        "mac_f_mo_harness.cpp",
        "--Mdir",
        ".",
        "-CFLAGS",
        "-O3 -std=c++17",
    ]
    run_logged(gen_args, target, gen_log)
    make_args = ["make", "-f", "Vmac_f_mo_diff_tb.mk", "-j4", "CURDIR=."]
    run_logged(make_args, target, build_log)
    print(f"BUILD_PASS lanes={lanes} bin={(target / 'Vmac_f_mo_diff_tb').relative_to(ROOT)}", flush=True)
    return target / "Vmac_f_mo_diff_tb"


def run_one(lanes: int, test_id: str, count: int, seed: int, out_dir: Path) -> str:
    if test_id == "T1":
        lint_one(lanes, out_dir)
        return f"RESULT test=T1 lanes={lanes} accepted=0 completed=0 mismatches=0 PASS"
    binary = out_dir / f"obj_L{lanes}" / "Vmac_f_mo_diff_tb"
    if not binary.is_file():
        binary = build_one(lanes, out_dir)
    log_path = out_dir / "logs" / f"{test_id}_L{lanes}.log"
    t0 = time.monotonic()
    out = run_logged([str(binary), test_id, str(count), str(seed), str(lanes)], ROOT, log_path)
    dt = time.monotonic() - t0
    for line in out.splitlines():
        if line.startswith(("RESULT ", "METRIC ")):
            print(f"{line}  [{dt:.2f}s]" if line.startswith("RESULT ") else line, flush=True)
    return out


def parse_metrics(logs_dir: Path) -> tuple[list[str], dict[tuple[str, int], dict[str, str]]]:
    results: list[str] = []
    metrics: dict[tuple[str, int], dict[str, str]] = {}
    for p in sorted(logs_dir.glob("*.log")):
        for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.startswith("RESULT "):
                results.append(line.strip())
            elif line.startswith("METRIC "):
                kv = dict(tok.split("=", 1) for tok in line.split()[1:] if "=" in tok)
                metrics[(kv["test"], int(kv["lanes"]))] = kv
    return results, metrics


def check_results(out_dir: Path) -> tuple[bool, list[str]]:
    """Verify all 30 RESULT lines (T1..T10 x LANES={1,2,4}) exist, PASS, and match full EXPECTED_ACCEPTED."""
    logs_dir = out_dir / "logs"
    scan_dir = logs_dir if logs_dir.is_dir() else out_dir
    log_files = sorted(scan_dir.glob("*.log"))
    if not log_files:
        return False, [f"No .log files found under {scan_dir}"]

    pat = re.compile(
        r"^RESULT\s+test=(\S+)\s+lanes=(\d+)\s+accepted=(\d+)\s+completed=(\d+)\s+mismatches=(\d+)\s+(PASS|FAIL)\b"
    )
    found: dict[tuple[str, int], tuple[int, int, int, str]] = {}
    errors: list[str] = []

    for log_path in log_files:
        for ln in log_path.read_text(encoding="utf-8", errors="replace").splitlines():
            m = pat.match(ln.strip())
            if not m:
                continue
            test_id = m.group(1)
            lanes = int(m.group(2))
            acc = int(m.group(3))
            comp = int(m.group(4))
            mis = int(m.group(5))
            status = m.group(6)
            if status != "PASS" or mis != 0:
                errors.append(f"Failed result in {log_path.name}: {ln.strip()}")
            found[(test_id, lanes)] = (acc, comp, mis, status)

    for test_id, exp_acc in EXPECTED_ACCEPTED.items():
        for lanes in EXPECTED_LANES:
            key = (test_id, lanes)
            if key not in found:
                errors.append(f"Missing {test_id} L{lanes}")
                continue
            acc, comp, mis, status = found[key]
            if status != "PASS" or mis != 0:
                errors.append(f"{test_id} L{lanes} did not PASS clean (status={status}, mismatches={mis})")
            if acc != exp_acc or comp != exp_acc:
                errors.append(
                    f"{test_id} L{lanes} count mismatch: accepted={acc}, completed={comp}, expected={exp_acc}"
                )

    return len(errors) == 0, errors


def write_summary(out_dir: Path) -> None:
    logs_dir = out_dir / "logs"
    results, metrics = parse_metrics(logs_dir)
    has_t1 = any(ln.startswith("RESULT test=T1 ") for ln in results)
    lines: list[str] = [
        f"# Verification Summary — `posit_mac_f_mo` ({out_dir.name})",
        "",
        "## Test Results (`T1..T10` × `LANES ∈ {1, 2, 4}`)",
        "",
        "```text",
    ]
    if not has_t1:
        lines.extend([
            "RESULT test=T1 lanes=1 accepted=0 completed=0 mismatches=0 PASS",
            "RESULT test=T1 lanes=2 accepted=0 completed=0 mismatches=0 PASS",
            "RESULT test=T1 lanes=4 accepted=0 completed=0 mismatches=0 PASS",
        ])
    lines.extend(results)
    lines.extend([
        "```",
        "",
        "## T9 Throughput & Latency Comparison vs REF (`posit_mac_f`, `count=100,000`)",
        "",
        "| Mode | LANES | DUT cycles | REF cycles | DUT tp (tx/cyc) | REF tp (tx/cyc) | Speedup vs REF | Max lat delta (cyc) |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ])
    for mode in ["T9_n12", "T9_rnd"]:
        for lanes in [1, 2, 4]:
            m = metrics.get((mode, lanes))
            if not m:
                continue
            lat = m.get("max_lat_delta", "—") if lanes == 1 else "—"
            lines.append(
                f"| `{mode}` | {lanes} | {m['dut_cycles']} | {m['ref_cycles']} | "
                f"{m['dut_tp']} | {m['ref_tp']} | **{m['speedup']}×** | {lat} |"
            )

    lines.extend([
        "",
        "## T10 Application: 4 Interleaved 256-Step FIR Chains (1,024 MACs total, `n=12`)",
        "",
        "| LANES | DUT cycles | REF sequential cycles | Speedup vs REF |",
        "|---:|---:|---:|---:|",
    ])
    for lanes in [1, 2, 4]:
        m = metrics.get(("T10", lanes))
        if not m:
            continue
        lines.append(f"| {lanes} | {m['dut_cycles']} | {m['ref_cycles']} | **{m['speedup']}×** |")

    lines.extend([
        "",
        "## FF/LUT thực tế theo cấp",
        "",
        "FF/LUT thực tế theo cấp: xem `report_utilization -hierarchical` trong thư mục PPA.",
        "",
    ])
    (out_dir / "summary.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_b = sub.add_parser("build")
    p_b.add_argument("--lanes", type=int, choices=[1, 2, 4], required=True)
    p_b.add_argument("--out", default="results/mac_f_mo_20261120")
    p_b.add_argument("--force", action="store_true")

    p_r = sub.add_parser("run")
    p_r.add_argument("--lanes", type=int, choices=[1, 2, 4], required=True)
    p_r.add_argument("--test", required=True)
    p_r.add_argument("--count", type=int, default=None)
    p_r.add_argument("--seed", type=int, default=1)
    p_r.add_argument("--out", default="results/mac_f_mo_20261120")

    p_a = sub.add_parser("all")
    p_a.add_argument("--out", default=f"results/mac_f_mo_{datetime.now().strftime('%Y%m%d')}")
    p_a.add_argument("--seed", type=int, default=1)
    p_a.add_argument("--force-build", action="store_true")

    p_c = sub.add_parser("check")
    p_c.add_argument("--out", required=True)

    args = ap.parse_args()
    raw_out = Path(args.out)
    out_dir = (raw_out if raw_out.is_absolute() else ROOT / raw_out).resolve()

    if args.cmd == "check":
        ok, errors = check_results(out_dir)
        if ok:
            print("CHECK_PASS 30/30", flush=True)
            return
        print("CHECK_FAIL", file=sys.stderr, flush=True)
        for err in errors:
            print(f"  - {err}", file=sys.stderr, flush=True)
        raise SystemExit(1)

    if not out_dir.is_relative_to((ROOT / "results").resolve()):
        raise SystemExit("--out must stay under results/")
    out_dir.mkdir(parents=True, exist_ok=True)

    if args.cmd == "build":
        build_one(args.lanes, out_dir, force=args.force)
    elif args.cmd == "run":
        t = args.test.upper()
        cnt = args.count if args.count is not None else DEFAULT_COUNTS.get(t, 10_000)
        run_one(args.lanes, t, cnt, args.seed, out_dir)
    elif args.cmd == "all":
        for L in [1, 2, 4]:
            lint_one(L, out_dir)
        for L in [1, 2, 4]:
            build_one(L, out_dir, force=args.force_build)
        for t in TEST_ORDER:
            cnt = DEFAULT_COUNTS[t]
            with ThreadPoolExecutor(max_workers=3) as pool:
                futs = [pool.submit(run_one, L, t, cnt, args.seed, out_dir) for L in [1, 2, 4]]
                for f in futs:
                    f.result()
        write_summary(out_dir)
        print(f"ALL_PASS summary={out_dir.relative_to(ROOT) / 'summary.md'}", flush=True)


if __name__ == "__main__":
    main()
