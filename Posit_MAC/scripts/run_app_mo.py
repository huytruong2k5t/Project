#!/usr/bin/env python3
"""Plan 10 M4: Cycle-accurate Verilator application benchmarks (FIR 32-tap, NN 128-dim) on mo4 (LANES=4)."""

from __future__ import annotations

import argparse
from datetime import datetime
from decimal import Decimal
import json
import math
import os
from pathlib import Path
import random
import re
import shutil
import subprocess
import sys

SCRIPTS_DIR = Path(__file__).resolve().parent
ROOT = SCRIPTS_DIR.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from run_app_benchmarks import posit_to_decimal, real_to_posit32  # noqa: E402

MAC_F_FIR_US_PER_SAMPLE = 3.35  # Baseline @ 172.41 MHz (5.8 ns) per Plan 10 §6.2 M4-A
MAC_F_FMAX_MHZ = 172.41
MO4_PERIOD_NS = 5.0
FIR_SNR_REF_DB = 72.5
NN_P95_REF = 5.66e-4

APP_RESULT_RE = re.compile(
    r"APP_RESULT\s+mode=(\S+)\s+lanes=(\d+)\s+k=(\d+)\s+chains=(\d+)\s+chain_len=(\d+)\s+"
    r"total_macs=(\d+)\s+dut_cycles=(\d+)\s+ref_cycles=(\d+)\s+mismatches=(\d+)\s+(PASS|FAIL)"
)


def calc_us_per_output(total_cycles: int, total_outputs: int, period_ns: float = MO4_PERIOD_NS) -> float:
    """Compute microseconds per output sample/dot = total_cycles * period_ns / 1000.0 / total_outputs."""
    if total_cycles <= 0 or total_outputs <= 0 or period_ns <= 0.0:
        raise ValueError(f"Positive inputs required: cycles={total_cycles}, outputs={total_outputs}, period={period_ns}")
    return (float(total_cycles) * float(period_ns) / 1000.0) / float(total_outputs)


def calc_us_per_sample_interleaved(
    total_cycles: int,
    k: int,
    n_samples: int,
    period_ns: float = MO4_PERIOD_NS,
) -> float:
    """Compute us/sample = total_cycles * period_ns / (1000.0 * k * n_samples) (T-A1 convention)."""
    return calc_us_per_output(total_cycles, k * n_samples, period_ns)


def generate_fir_dataset(n_outputs: int = 1024) -> tuple[list[tuple[list[int], list[int]]], list[Decimal]]:
    """Generate 32-tap FIR coefficients and signal identical to run_app_benchmarks.py with >= n_outputs."""
    M = 32
    fc = 0.2
    coeffs: list[float] = []
    for k in range(M):
        n_idx = k - (M - 1) / 2.0
        sinc = 2.0 * fc if n_idx == 0 else math.sin(2.0 * math.pi * fc * n_idx) / (math.pi * n_idx)
        win = 0.54 - 0.46 * math.cos(2.0 * math.pi * k / (M - 1))
        coeffs.append(sinc * win)
    csum = sum(coeffs)
    coeffs = [c / csum for c in coeffs]

    n_sig = (M - 1) + n_outputs
    x = [
        0.75 * math.sin(2.0 * math.pi * 0.05 * i) + 0.35 * math.cos(2.0 * math.pi * 0.38 * i + 0.4)
        for i in range(n_sig)
    ]

    x_p = [real_to_posit32(v) for v in x]
    h_p = [real_to_posit32(v) for v in coeffs]
    x_dec = [Decimal.from_float(v) for v in x]
    h_dec = [Decimal.from_float(v) for v in coeffs]

    chains: list[tuple[list[int], list[int]]] = []
    ref_y: list[Decimal] = []
    for idx in range(M - 1, n_sig):
        exact = sum(h_dec[k] * x_dec[idx - k] for k in range(M))
        ref_y.append(exact)
        a_chain = [h_p[k] for k in range(M)]
        b_chain = [x_p[idx - k] for k in range(M)]
        chains.append((a_chain, b_chain))
    return chains, ref_y


def generate_nn_dataset(n_vecs: int = 200, dim: int = 128, seed: int = 20261113) -> tuple[list[tuple[list[int], list[int]]], list[Decimal]]:
    """Generate 128-dim NN normalized dot-product vectors identical to run_app_benchmarks.py."""
    rng = random.Random(seed)
    chains: list[tuple[list[int], list[int]]] = []
    exact_y: list[Decimal] = []
    for _ in range(n_vecs):
        a_vals = [rng.gauss(0.0, 1.0 / math.sqrt(dim)) for _ in range(dim)]
        b_vals = [rng.gauss(0.0, 1.0) for _ in range(dim)]
        exact = sum(Decimal(str(x)) * Decimal(str(y)) for x, y in zip(a_vals, b_vals))
        exact_y.append(exact)
        chains.append(([real_to_posit32(x) for x in a_vals], [real_to_posit32(y) for y in b_vals]))
    return chains, exact_y


def compute_fir_metrics(hw_posits: list[int], ref_y: list[Decimal]) -> dict[str, float]:
    vals = [posit_to_decimal(p) for p in hw_posits]
    n = len(ref_y)
    sig_pow = float(sum(v * v for v in ref_y)) / n
    errs = [float(abs(v - r)) for v, r in zip(vals, ref_y)]
    mse = sum(e * e for e in errs) / n
    rmse = math.sqrt(mse)
    max_e = max(errs)
    snr = 10.0 * math.log10(sig_pow / mse) if mse > 0.0 else float("inf")
    return {"samples": n, "snr_db": snr, "rmse": rmse, "max_abs_err": max_e}


def compute_nn_rel_err_stats(hw_posits: list[int], exact_y: list[Decimal]) -> dict[str, float]:
    rels: list[float] = []
    for raw_p, ex in zip(hw_posits, exact_y):
        dv = posit_to_decimal(raw_p)
        rels.append(float(abs(dv - ex) / abs(ex)) if ex != 0 else 0.0)
    s = sorted(rels)
    return {
        "vectors": len(s),
        "p50_rel": s[len(s) // 2],
        "p95_rel": s[int(0.95 * len(s)) - 1],
        "max_rel": s[-1],
    }


def _write_chains_hex(path: Path, chains: list[tuple[list[int], list[int]]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        for a_vec, b_vec in chains:
            for a, b in zip(a_vec, b_vec):
                fh.write(f"{a:08x} {b:08x}\n")


def _read_out_posits(path: Path) -> list[int]:
    return [int(ln.strip().split()[0], 16) for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]


def build_app_binary(out_dir: Path, force: bool = False) -> Path:
    target = out_dir / "obj_app_L4"
    binary = target / "Vmac_f_mo_diff_tb"
    if force and target.exists():
        shutil.rmtree(target)
    if binary.is_file() and not force:
        return binary

    target.mkdir(parents=True, exist_ok=True)
    rel_root = Path(os.path.relpath(ROOT, target)).as_posix()
    shutil.copyfile(ROOT / "tb" / "mac_f_mo_harness.cpp", target / "mac_f_mo_harness.cpp")
    shutil.copyfile(ROOT / "tb" / "mac_f_mo_app_harness.cpp", target / "mac_f_mo_app_harness.cpp")
    rtl_sources = [p.strip() for p in (ROOT / "rtl" / "mac_f_mo_active.f").read_text(encoding="utf-8").splitlines() if p.strip()]
    paths = rtl_sources + ["tb/mac_f_mo_diff_tb.sv"]
    (target / "sources.f").write_text("".join(f"{rel_root}/{p}\n" for p in paths), encoding="utf-8")

    logs_dir = out_dir / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    gen_args = [
        "verilator", "--cc", "--exe", "--timing", "--timescale-override", "1ns/1ps", "--assert", "-Wall",
        f"-I{rel_root}/rtl", "-GLANES=4", "--top-module", "mac_f_mo_diff_tb",
        "-f", "sources.f", "mac_f_mo_app_harness.cpp", "--Mdir", ".", "-CFLAGS", "-O3 -std=c++17",
    ]
    r1 = subprocess.run(gen_args, cwd=str(target), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    (logs_dir / "build_gen.log").write_text(r1.stdout, encoding="utf-8")
    if r1.returncode != 0:
        raise RuntimeError(f"Verilator gen failed: {r1.stdout[-3000:]}")

    r2 = subprocess.run(["make", "-f", "Vmac_f_mo_diff_tb.mk", "-j4", "CURDIR=."], cwd=str(target), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    (logs_dir / "build_make.log").write_text(r2.stdout, encoding="utf-8")
    if r2.returncode != 0:
        raise RuntimeError(f"Make failed: {r2.stdout[-3000:]}")
    return binary


def run_one_app(binary: Path, mode: str, k: int, chain_len: int, in_hex: Path, out_hex: Path, log_path: Path) -> dict:
    in_rel = in_hex.relative_to(ROOT).as_posix()
    out_rel = out_hex.relative_to(ROOT).as_posix()
    res = subprocess.run(
        [str(binary), mode, str(k), str(chain_len), in_rel, out_rel],
        cwd=str(ROOT),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        errors="replace",
    )
    log_path.write_text(res.stdout, encoding="utf-8")
    if res.returncode != 0:
        raise RuntimeError(f"App run {mode} K={k} failed ({res.returncode}): {res.stdout[-2000:]}")
    m = APP_RESULT_RE.search(res.stdout)
    if not m:
        raise RuntimeError(f"Missing APP_RESULT line in {log_path}")
    return {
        "mode": m.group(1),
        "lanes": int(m.group(2)),
        "k": int(m.group(3)),
        "chains": int(m.group(4)),
        "chain_len": int(m.group(5)),
        "total_macs": int(m.group(6)),
        "dut_cycles": int(m.group(7)),
        "ref_cycles": int(m.group(8)),
        "mismatches": int(m.group(9)),
        "status": m.group(10),
    }


def _configure_utf8_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


def main(argv: list[str] | None = None) -> int:
    _configure_utf8_stdio()
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", required=True)
    ap.add_argument("--fir-samples", type=int, default=1024)
    ap.add_argument("--nn-vecs", type=int, default=200)
    ap.add_argument("--force-build", action="store_true")
    args = ap.parse_args(argv)

    raw_out = Path(args.out)
    out_dir = (raw_out if raw_out.is_absolute() else ROOT / raw_out).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    binary = build_app_binary(out_dir, force=args.force_build)

    # M4-A: FIR 32-tap, >= 1,024 samples, K in {1, 2, 4, 8}
    fir_chains, fir_ref_y = generate_fir_dataset(n_outputs=args.fir_samples)
    fir_in = out_dir / "data" / "fir_32tap_in.hex"
    _write_chains_hex(fir_in, fir_chains)

    fir_rows: list[dict] = []
    for k in (1, 2, 4, 8):
        out_hex = out_dir / "data" / f"fir_k{k}_out.hex"
        log_p = out_dir / "logs" / f"fir_k{k}.log"
        rec = run_one_app(binary, "FIR32", k, 32, fir_in, out_hex, log_p)
        hw_posits = _read_out_posits(out_hex)
        acc = compute_fir_metrics(hw_posits, fir_ref_y)
        us_per_sample = calc_us_per_output(rec["dut_cycles"], len(fir_chains), MO4_PERIOD_NS)
        ref_us = calc_us_per_output(rec["ref_cycles"], len(fir_chains), 1000.0 / MAC_F_FMAX_MHZ)
        ratio_vs_macf = MAC_F_FIR_US_PER_SAMPLE / us_per_sample
        fir_rows.append(
            {
                **rec,
                **acc,
                "us_per_sample_200mhz": us_per_sample,
                "ref_us_per_sample_172mhz": ref_us,
                "speedup_vs_macf_3p35us": ratio_vs_macf,
            }
        )
        print(
            f"[M4-A FIR32 K={k}] cyc={rec['dut_cycles']} us/sample={us_per_sample:.4f} "
            f"ratio_vs_MACF={ratio_vs_macf:.2f}x SNR={acc['snr_db']:.3f}dB mis={rec['mismatches']}",
            flush=True,
        )

    # M4-B: NN 128-dim dot products, 200 vectors, K in {1, 4, 8}
    nn_chains, nn_exact_y = generate_nn_dataset(n_vecs=args.nn_vecs, dim=128, seed=20261113)
    nn_in = out_dir / "data" / "nn_128d_in.hex"
    _write_chains_hex(nn_in, nn_chains)

    nn_rows: list[dict] = []
    for k in (1, 4, 8):
        out_hex = out_dir / "data" / f"nn_k{k}_out.hex"
        log_p = out_dir / "logs" / f"nn_k{k}.log"
        rec = run_one_app(binary, "NN128", k, 128, nn_in, out_hex, log_p)
        hw_posits = _read_out_posits(out_hex)
        acc = compute_nn_rel_err_stats(hw_posits, nn_exact_y)
        us_per_dot = calc_us_per_output(rec["dut_cycles"], len(nn_chains), MO4_PERIOD_NS)
        ref_us = calc_us_per_output(rec["ref_cycles"], len(nn_chains), 1000.0 / MAC_F_FMAX_MHZ)
        ratio_vs_macf = ref_us / us_per_dot
        nn_rows.append(
            {
                **rec,
                **acc,
                "us_per_dot_200mhz": us_per_dot,
                "ref_us_per_dot_172mhz": ref_us,
                "speedup_vs_macf_172mhz": ratio_vs_macf,
            }
        )
        print(
            f"[M4-B NN128 K={k}] cyc={rec['dut_cycles']} us/dot={us_per_dot:.4f} "
            f"speedup_vs_MACF={ratio_vs_macf:.2f}x P95={acc['p95_rel']:.4e} mis={rec['mismatches']}",
            flush=True,
        )

    # Validate M4-A and M4-B gates
    m4a_ok = all(r["mismatches"] == 0 and abs(r["snr_db"] - FIR_SNR_REF_DB) <= 0.05 and r["chains"] >= 1024 for r in fir_rows)
    m4b_ok = all(r["mismatches"] == 0 and abs(r["p95_rel"] - NN_P95_REF) <= 5e-6 for r in nn_rows)

    lines = [
        "# Tổng hợp Plan 10 M4 — Ứng dụng đo chính xác theo chu kỳ trên `mo4` (`LANES=4`, Verilator)",
        "",
        f"- Ngày tạo: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"- Cấu hình thời gian quy đổi: `mo4` @ **5,0 ns (`200 MHz`)**; REF `posit_mac_f` (`cfg_ops=1`) @ **`172,41 MHz` (`5,8 ns`)**.",
        "",
        "## 1. Lọc FIR 32 hệ số (`M4-A`, `1.024` mẫu đầu ra, xen kẽ K đầu ra)",
        "",
        "| `K` đầu ra xen kẽ | Chu kỳ `mo4` | Thời gian (µs/mẫu @ 5,0 ns) | Tỉ lệ tốc độ vs MAC-F (`3,35 µs/mẫu`) | SNR (dB) | Sai lệch vs REF |",
        "|---:|---:|---:|---:|---:|---:|",
    ]
    for r in fir_rows:
        lines.append(
            f"| {r['k']} | {r['dut_cycles']:,} | {r['us_per_sample_200mhz']:.4f} | "
            f"**{r['speedup_vs_macf_3p35us']:.2f}×** | {r['snr_db']:.2f} | {r['mismatches']} |"
        )

    lines.extend([
        "",
        "## 2. Tích vô hướng NN 128 chiều (`M4-B`, `200` vectơ, xen kẽ K tích vô hướng)",
        "",
        "| `K` tích vô hướng | Chu kỳ `mo4` | Thời gian (µs/tích @ 5,0 ns) | Tỉ lệ tốc độ vs MAC-F (`172,41 MHz`) | P50 rel | P95 rel | Sai lệch vs REF |",
        "|---:|---:|---:|---:|---:|---:|---:|",
    ])
    for r in nn_rows:
        lines.append(
            f"| {r['k']} | {r['dut_cycles']:,} | {r['us_per_dot_200mhz']:.4f} | "
            f"**{r['speedup_vs_macf_172mhz']:.2f}×** | {r['p50_rel']:.3e} | {r['p95_rel']:.2e} | {r['mismatches']} |"
        )

    lines.extend([
        "",
        "## 3. Kết quả Test Cases M4",
        "",
        "| ID | Kiểm tra | Trạng thái | Chi tiết |",
        "|---|---|:---:|---|",
        f"| M4-A | FIR 32 hệ số (>=1024 mẫu, SNR 72,5±0,05 dB, 0 sai lệch) | **{'PASS' if m4a_ok else 'FAIL'}** | K∈{{1,2,4,8}}, SNR={fir_rows[0]['snr_db']:.2f} dB |",
        f"| M4-B | NN 128 chiều (P95 5,66e-4, 0 sai lệch) | **{'PASS' if m4b_ok else 'FAIL'}** | K∈{{1,4,8}}, P95={nn_rows[0]['p95_rel']:.2e} |",
        "",
    ])
    (out_dir / "summary.md").write_text("\n".join(lines), encoding="utf-8")
    (out_dir / "app_summary.json").write_text(
        json.dumps({"m4a_ok": m4a_ok, "m4b_ok": m4b_ok, "fir": fir_rows, "nn": nn_rows}, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"APP_MO_DONE m4a={m4a_ok} m4b={m4b_ok}", flush=True)
    return 0 if (m4a_ok and m4b_ok) else 1


if __name__ == "__main__":
    raise SystemExit(main())
