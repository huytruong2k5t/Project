#!/usr/bin/env python3
"""Orchestrate Plan 7 unified SAIF post-route power measurement across f, mo1, mo2, mo4."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from gen_power_vectors import DEFAULT_SEEDS, gen, write_vectors_hex  # noqa: E402
from run_fmax_sweep import DEFAULT_VIVADO, REPO_ROOT, build_manifest, sha256_file, write_json  # noqa: E402
from run_pnr_sweep import compute_source_hashes, verify_source_freeze  # noqa: E402

VARIANTS: tuple[str, ...] = ("f", "mo1", "mo2", "mo4")
DEFAULT_PLAN6_DIR = REPO_ROOT / "results" / "mac_f_mo_200mhz_signoff_20261121"
REL_SHA_FILE = REPO_ROOT / "releases" / "mac_f_mo_200mhz_20261121" / "source.sha256.json"
BEFORE_SHA_FILE = REPO_ROOT / "results" / "mac_f_mo_opt_20261120" / "source_sha256_before.json"
TCL_SCRIPT = REPO_ROOT / "syn" / "power_saif_mac.tcl"


def _verify_static_sha_gates() -> None:
    for path in (REL_SHA_FILE, BEFORE_SHA_FILE):
        if not path.is_file():
            raise RuntimeError(f"Missing frozen SHA reference: {path}")
        raw = json.loads(path.read_text(encoding="utf-8"))
        hmap = raw["sha256"] if "sha256" in raw else raw
        bad = [
            k
            for k, v in hmap.items()
            if not (REPO_ROOT / k).is_file() or hashlib.sha256((REPO_ROOT / k).read_bytes()).hexdigest() != v
        ]
        if bad:
            raise RuntimeError(f"TC-A SHA mismatch against {path.name}: {bad[:5]}")


def _run_one_variant(
    *,
    variant: str,
    dcp: Path,
    vec_w1: Path,
    vec_w2: Path,
    out_dir: Path,
    n_tx: int,
    vivado_bin: Path,
) -> dict:
    vdir = out_dir / variant
    vdir.mkdir(parents=True, exist_ok=True)
    log_path = vdir / "vivado_power_saif.log"

    cmd = [
        str(vivado_bin),
        "-mode",
        "batch",
        "-nojournal",
        "-notrace",
        "-log",
        str(log_path),
        "-source",
        str(TCL_SCRIPT),
        "-tclargs",
        str(out_dir),
        variant,
        str(dcp),
        str(vec_w1),
        str(vec_w2),
        str(n_tx),
    ]

    print(f"[POWER SAIF START] variant={variant} N={n_tx} dcp={dcp.relative_to(REPO_ROOT).as_posix()}", flush=True)
    t0 = time.perf_counter()
    with tempfile.TemporaryDirectory(prefix=f"pwr_saif_{variant}_") as tmp_root_str:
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
            cwd=str(vdir),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
    dt = time.perf_counter() - t0
    (vdir / "console.log").write_text(proc.stdout, encoding="utf-8", errors="replace")
    marker = f"POWER_SAIF_DONE variant={variant}"
    ok = (proc.returncode == 0) and (marker in proc.stdout)
    print(f"[POWER SAIF DONE]  variant={variant} ok={ok} rc={proc.returncode} in {dt:.1f}s", flush=True)
    if not ok:
        raise RuntimeError(f"Vivado SAIF failed for {variant} (rc={proc.returncode}); see {vdir / 'console.log'}")
    return {"variant": variant, "elapsed_s": round(dt, 2), "dcp": str(dcp)}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out-dir", type=Path, default=REPO_ROOT / "results" / f"power_saif_{datetime.now().strftime('%Y%m%d')}")
    ap.add_argument("--plan6-dir", type=Path, default=DEFAULT_PLAN6_DIR)
    ap.add_argument("--n", type=int, default=20000)
    ap.add_argument("--jobs", type=int, default=2)
    ap.add_argument("--variants", nargs="+", default=list(VARIANTS), choices=list(VARIANTS))
    ap.add_argument("--f-dcp", type=Path, default=None, help="Override f routed.dcp path (e.g. for debug smoke runs)")
    ap.add_argument("--vivado", type=Path, default=DEFAULT_VIVADO)
    args = ap.parse_args()

    out_dir = args.out_dir.resolve()
    plan6_dir = args.plan6_dir.resolve()
    vivado_bin = args.vivado.resolve(strict=True)
    out_dir.mkdir(parents=True, exist_ok=True)

    # Preserve P0 PnR sweep summary.csv into p0_summary.csv before manifest/summary generation
    orig_csv = out_dir / "summary.csv"
    p0_csv = out_dir / "p0_summary.csv"
    if orig_csv.is_file() and not p0_csv.is_file():
        hdr = orig_csv.read_text(encoding="utf-8", errors="replace").splitlines()[0]
        if hdr.startswith("variant,period_ns,"):
            p0_csv.write_text(orig_csv.read_text(encoding="utf-8"), encoding="utf-8")

    _verify_static_sha_gates()
    src_sha_file = out_dir / "source_sha256.json"
    if src_sha_file.is_file():
        src_record = json.loads(src_sha_file.read_text(encoding="utf-8"))
        ok_pre, errs_pre = verify_source_freeze(src_record)
        if not ok_pre:
            raise RuntimeError(f"Pre-run source_sha256.json mismatch: {errs_pre}")
    else:
        src_record = compute_source_hashes(include_mo=True)
        write_json(src_sha_file, src_record)

    # Generate deterministic W1 & W2 hex vector files
    vec_dir = out_dir / "vectors"
    vec_w1 = vec_dir / "W1.hex"
    vec_w2 = vec_dir / "W2.hex"
    write_vectors_hex(gen("W1", args.n, DEFAULT_SEEDS["W1"]), vec_w1)
    write_vectors_hex(gen("W2", args.n, DEFAULT_SEEDS["W2"]), vec_w2)

    f_dcp = args.f_dcp.resolve() if args.f_dcp is not None else (out_dir / "f_10p000_A_Default_Default_po0" / "routed.dcp")
    dcp_map = {
        "f": f_dcp,
        "mo1": plan6_dir / "mo1_10p000_A_Default_Default_po0" / "routed.dcp",
        "mo2": plan6_dir / "mo2_10p000_A_Default_Default_po0" / "routed.dcp",
        "mo4": plan6_dir / "mo4_10p000_A_Default_Default_po0" / "routed.dcp",
    }
    for v in args.variants:
        if not dcp_map[v].is_file():
            raise RuntimeError(f"Missing routed checkpoint for {v}: {dcp_map[v]}")

    results: list[dict] = []
    if args.jobs <= 1:
        for v in args.variants:
            results.append(
                _run_one_variant(
                    variant=v,
                    dcp=dcp_map[v],
                    vec_w1=vec_w1,
                    vec_w2=vec_w2,
                    out_dir=out_dir,
                    n_tx=args.n,
                    vivado_bin=vivado_bin,
                )
            )
    else:
        with ThreadPoolExecutor(max_workers=args.jobs) as pool:
            futs = {
                pool.submit(
                    _run_one_variant,
                    variant=v,
                    dcp=dcp_map[v],
                    vec_w1=vec_w1,
                    vec_w2=vec_w2,
                    out_dir=out_dir,
                    n_tx=args.n,
                    vivado_bin=vivado_bin,
                ): v
                for v in args.variants
            }
            for fut in as_completed(futs):
                results.append(fut.result())

    _verify_static_sha_gates()
    ok_post, errs_post = verify_source_freeze(src_record)
    if not ok_post:
        raise RuntimeError(f"Post-run source_sha256.json mismatch: {errs_post}")

    manifest = build_manifest(out_dir, sha256_file(src_sha_file))
    print(
        f"RUN_POWER_SAIF_COMPLETE variants={args.variants} N={args.n} "
        f"manifest_files={len(manifest['evidence_sha256'])}",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
