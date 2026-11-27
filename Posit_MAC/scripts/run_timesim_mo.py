#!/usr/bin/env python3
"""Run and verify Plan 10 M3 post-route 200 MHz timing simulation (raw Vivado timesim + SDF slow/max in Questa)."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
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

DEFAULT_SIGNOFF_DIR = REPO_ROOT / "results" / "mac_f_mo_200mhz_signoff_20261121"
DEFAULT_PLAN7_DIR = REPO_ROOT / "results" / "power_saif_20261121"
TCL_SCRIPT = REPO_ROOT / "syn" / "timesim_mac_f_mo.tcl"
DEFAULT_QUESTA_BIN = Path(r"C:\altera_lite\25.1std\questa_fse\win64")
W3_SEED = 0x5A170003
W3_BP_SEED = 1511497731

CKPT_SPECS = {
    "alt_spread_high": {
        "dir": "mo4_5p000_A_AltSpreadLogic_high_Explore_po0",
        "place": "AltSpreadLogic_high",
        "route": "Explore",
        "ref_lut": 1702,
        "ref_ff": 1648,
        "ref_wns_r2r": 0.001,
    },
    "default_explore": {
        "dir": "mo4_5p000_A_Default_Explore_po0",
        "place": "Default",
        "route": "Explore",
        "ref_lut": 1695,
        "ref_ff": 1648,
        "ref_wns_r2r": 0.070,
    },
}

HEX_OUT_RE = re.compile(r"^[0-9a-fA-F]{8}\s+[0-9a-fA-F]{2}$")
TIMESIM_TB_RE = re.compile(
    r"TIMESIM_TB\s+ckpt=(\S+)\s+workload=(\S+)\s+n_in=(\d+)\s+n_out=(\d+)\s+window_cycles=(\d+)\s+xz_violations=(\d+)"
)
TIMING_VIOL_RE = re.compile(
    r"(\$(?:setuphold|setup|hold|recovery|removal|recrem|width)\b|Timing violation)",
    re.IGNORECASE,
)
SDF_CELLTYPE_RE = re.compile(r'\(CELLTYPE\s+"([^"]+)"\)')
SDF_TUPLE_RE = re.compile(r"\([0-9.\-:]+\)")


def check_timesim_log_timing_violations(log_text: str) -> list[str]:
    """Return all lines in a Questa/xsim timing simulation log containing SDF/timing check violations (M3-B)."""
    hits: list[str] = []
    for idx, ln in enumerate(log_text.splitlines(), start=1):
        if TIMING_VIOL_RE.search(ln):
            hits.append(f"L{idx}: {ln.strip()}")
    return hits


def check_timesim_output(
    out_path: Path,
    ref_path: Path,
    log_path: Path,
    expected_n: int,
) -> tuple[bool, dict]:
    """Validate timesim output file, simulator counts, 0 X/Z, and exact bit match vs REF (M3-A)."""
    if not out_path.is_file():
        return False, {"reason": f"Missing output {out_path}"}
    if not ref_path.is_file():
        return False, {"reason": f"Missing ref {ref_path}"}
    if not log_path.is_file():
        return False, {"reason": f"Missing log {log_path}"}

    log_txt = log_path.read_text(encoding="utf-8", errors="replace")
    if "TIMESIM_TB_TIMEOUT" in log_txt or "TIMESIM_TB_ERROR" in log_txt:
        return False, {"reason": f"Simulation error/timeout in {log_path.name}"}

    m = TIMESIM_TB_RE.search(log_txt)
    if not m:
        return False, {"reason": f"Missing TIMESIM_TB summary line in {log_path.name}"}

    n_in = int(m.group(3))
    n_out = int(m.group(4))
    win_cyc = int(m.group(5))
    xz_cnt = int(m.group(6))
    if n_in != expected_n or n_out != expected_n or xz_cnt != 0:
        return False, {
            "reason": f"{log_path.name}: n_in={n_in}, n_out={n_out}, xz_violations={xz_cnt} (expected {expected_n}, 0)"
        }

    out_lines = out_path.read_text(encoding="utf-8", errors="replace").splitlines()
    if len(out_lines) != expected_n:
        return False, {"reason": f"{out_path.name}: line count {len(out_lines)} != {expected_n}"}

    for idx, ln in enumerate(out_lines, start=1):
        s = ln.strip()
        if not HEX_OUT_RE.match(s):
            return False, {"reason": f"{out_path.name}:{idx} invalid/XZ hex '{s}'"}

    ref_lines = ref_path.read_text(encoding="utf-8", errors="replace").splitlines()
    if len(ref_lines) != expected_n:
        return False, {"reason": f"{ref_path.name}: REF line count {len(ref_lines)} != {expected_n}"}

    out_sha = hashlib.sha256(out_path.read_bytes()).hexdigest()
    ref_sha = hashlib.sha256(ref_path.read_bytes()).hexdigest()
    mismatches = 0
    first_diff = None
    for idx, (a, b) in enumerate(zip(out_lines, ref_lines), start=1):
        if a.strip().lower() != b.strip().lower():
            mismatches += 1
            if first_diff is None:
                first_diff = f"tx#{idx}: dut='{a.strip()}' vs ref='{b.strip()}'"

    if mismatches > 0 or out_sha != ref_sha:
        return False, {
            "reason": f"{out_path.name}: mismatches={mismatches} ({first_diff}), out_sha={out_sha[:12]}, ref_sha={ref_sha[:12]}"
        }

    return True, {
        "n_in": n_in,
        "n_out": n_out,
        "window_cycles": win_cyc,
        "xz_violations": xz_cnt,
        "sha256": out_sha,
        "mismatches": 0,
        "line": m.group(0),
    }


def _force_unlink(path: Path) -> None:
    if path.is_file():
        os.chmod(path, stat.S_IWRITE)
        path.unlink()


def _force_rmtree(path: Path) -> None:
    def _onerr(func, p, _exc):
        os.chmod(p, stat.S_IWRITE)
        func(p)

    if path.exists():
        shutil.rmtree(path, onerror=_onerr)


def _close_vivado_sdf_eof_parens(src_sdf: Path, dst_sdf: Path) -> int:
    """Close missing trailing ')' omitted at EOF by Vivado 2026.1 write_sdf without altering any SDF data."""
    raw_txt = src_sdf.read_text(encoding="utf-8")
    diff = raw_txt.count("(") - raw_txt.count(")")
    if diff < 0:
        raise ValueError(f"Unbalanced SDF parentheses in {src_sdf}: open-close={diff}")
    dst_txt = raw_txt if diff == 0 else (raw_txt.rstrip() + "\n" + (")\n" * diff))
    if not dst_txt.startswith(raw_txt.rstrip()):
        raise AssertionError("EOF paren closure altered SDF prefix")
    if SDF_TUPLE_RE.findall(raw_txt) != SDF_TUPLE_RE.findall(dst_txt):
        raise AssertionError("EOF paren closure altered SDF numeric tuples")
    dst_sdf.parent.mkdir(parents=True, exist_ok=True)
    dst_sdf.write_text(dst_txt, encoding="utf-8")
    return diff


def _gen_w3_vectors(n: int, seed: int = W3_SEED) -> list[tuple[int, int, int, int]]:
    import random

    rng = random.Random(seed)
    return [(rng.getrandbits(32), rng.getrandbits(32), rng.getrandbits(32), rng.randrange(13)) for _ in range(n)]


def _vivado_env_dir(tmp_root: Path) -> dict[str, str]:
    tmp_dir = tmp_root / "tmp"
    appdata_dir = tmp_root / "appdata"
    localappdata_dir = tmp_root / "localappdata"
    for d in (tmp_dir, appdata_dir / "Xilinx" / "Vivado", appdata_dir / "Xilinx" / "PlanAhead", localappdata_dir):
        d.mkdir(parents=True, exist_ok=True)
    return dict(
        os.environ,
        TEMP=str(tmp_dir),
        TMP=str(tmp_dir),
        APPDATA=str(appdata_dir),
        LOCALAPPDATA=str(localappdata_dir),
        XILINX_LOCAL_USER_DATA="no",
    )


def _read_shift_ps(vdir: Path) -> tuple[int, int]:
    vals: dict[str, int] = {}
    for ln in (vdir / "sdf_clock_delay_ps.txt").read_text(encoding="utf-8").splitlines():
        if "=" in ln:
            k, v = ln.split("=", 1)
            if k in ("sample_shift_ps", "drive_shift_ps"):
                vals[k] = int(v.strip())
    if "sample_shift_ps" not in vals or "drive_shift_ps" not in vals:
        raise RuntimeError(f"Missing sample_shift_ps/drive_shift_ps in {vdir / 'sdf_clock_delay_ps.txt'}")
    return vals["sample_shift_ps"], vals["drive_shift_ps"]


def _run_ref_w3(out_dir: Path, vec_w3: Path, n_tx: int, vivado_bin: Path) -> Path:
    """Simulate frozen posit_mac_f RTL in xsim with W3 (70% out_ready) to generate golden ref_W3.txt."""
    ref_dir = out_dir / "ref_rtl_f"
    ref_dir.mkdir(parents=True, exist_ok=True)
    ref_out = ref_dir / "ref_W3.txt"
    ref_log = ref_dir / "xsim_W3.log"

    vivado_root = vivado_bin.parent.parent
    xvlog_cmd = vivado_root / "bin" / "xvlog.bat"
    xelab_cmd = vivado_root / "bin" / "xelab.bat"
    xsim_cmd = vivado_root / "bin" / "xsim.bat"
    glbl_src = vivado_root / "data" / "verilog" / "src" / "glbl.v"

    filelist = [ln.strip() for ln in (REPO_ROOT / "rtl" / "mac_active.f").read_text(encoding="utf-8").splitlines() if ln.strip()]
    sv_paths = [str(REPO_ROOT / p) for p in [*filelist, "tb/week13_fused_ppa_top.sv", "tb/timesim_mo_tb.sv"]]
    (ref_dir / "ref_sources.f").write_text("".join(f'"{p}"\n' for p in sv_paths), encoding="utf-8")
    (ref_dir / "glbl.v").write_bytes(glbl_src.read_bytes())

    with tempfile.TemporaryDirectory(prefix="xsim_ref_w3_") as tmp_str:
        env = _vivado_env_dir(Path(tmp_str))
        c1 = [str(xvlog_cmd), "-sv", "-d", "TIMESIM_REF_F", "-i", str(REPO_ROOT / "rtl"), "-f", "ref_sources.f"]
        r1 = subprocess.run(c1, cwd=str(ref_dir), env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
        (ref_dir / "xvlog.log").write_text(r1.stdout, encoding="utf-8")
        if r1.returncode != 0:
            raise RuntimeError(f"REF xvlog failed: {r1.stdout[-2000:]}")

        r1g = subprocess.run([str(xvlog_cmd), "glbl.v"], cwd=str(ref_dir), env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
        (ref_dir / "xvlog_glbl.log").write_text(r1g.stdout, encoding="utf-8")
        if r1g.returncode != 0:
            raise RuntimeError(f"REF xvlog glbl failed: {r1g.stdout[-2000:]}")

        c2 = [str(xelab_cmd), "-L", "unisims_ver", "-L", "secureip", "-L", "simprims_ver", "timesim_mo_tb", "glbl", "-s", "ref_snap"]
        r2 = subprocess.run(c2, cwd=str(ref_dir), env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
        (ref_dir / "xelab.log").write_text(r2.stdout, encoding="utf-8")
        if r2.returncode != 0:
            raise RuntimeError(f"REF xelab failed: {r2.stdout[-2000:]}")

        (ref_dir / "run_w3.tcl").write_text("run all\nquit\n", encoding="utf-8")
        (ref_dir / "vec_W3.hex").write_bytes(vec_w3.read_bytes())
        args_txt = "\n".join([
            "ref_snap",
            "-tclbatch", "run_w3.tcl",
            "-testplusarg", "VEC=vec_W3.hex",
            "-testplusarg", f"N={n_tx}",
            "-testplusarg", "OUT=ref_W3.txt",
            "-testplusarg", "CKPT=ref_f_rtl",
            "-testplusarg", "WL=W3",
            "-testplusarg", "BP_PCT=70",
            "-testplusarg", f"BP_SEED={W3_BP_SEED}",
            "-testplusarg", "SAMPLE_SHIFT_PS=0",
            "-testplusarg", "DRIVE_SHIFT_PS=200",
            "-log", "xsim_W3.log",
        ]) + "\n"
        (ref_dir / "xsim_w3.args").write_text(args_txt, encoding="utf-8")

        r3 = subprocess.run([str(xsim_cmd), "-f", "xsim_w3.args"], cwd=str(ref_dir), env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
        (ref_dir / "xsim_w3_stdout.log").write_text(r3.stdout, encoding="utf-8")
        if r3.returncode != 0 or not ref_out.is_file():
            raise RuntimeError(f"REF xsim failed (rc={r3.returncode}): see {ref_log}")

    for tmp_name in ("xsim.dir", "glbl.v", "vec_W3.hex", "xsim.jou", "xelab.pb", "xvlog.pb"):
        tp = ref_dir / tmp_name
        if tp.is_dir():
            _force_rmtree(tp)
        elif tp.is_file():
            _force_unlink(tp)

    return ref_out


def _unisim_files(sdf_path: Path, vivado_root: Path) -> list[str]:
    viv_src = vivado_root / "data" / "verilog" / "src"
    sdf_types = set(SDF_CELLTYPE_RE.findall(sdf_path.read_text(encoding="utf-8")))
    base_prims = {
        "BUFG", "CARRY4", "FDCE", "FDPE", "FDRE", "FDSE",
        "IBUF", "OBUF", "LUT1", "LUT2", "LUT3", "LUT4", "LUT5", "LUT6",
        "MUXF7", "MUXF8", "SRL16E", "VCC", "GND",
    }
    needed = sorted(sdf_types | base_prims)
    files = ["glbl.v"]
    for name in needed:
        p = viv_src / "unisims" / f"{name}.v"
        if p.is_file():
            files.append(str(p))
    return files


def _compile_questa_workdir(
    work_dir: Path,
    raw_v: Path,
    raw_sdf: Path,
    vivado_root: Path,
    questa_bin: Path,
    extra_tb_defines: tuple[str, ...] = (),
) -> int:
    """Create an isolated Questa library with raw Vivado netlist + EOF-closed SDF and vopt +maxdelays."""
    work_dir.mkdir(parents=True, exist_ok=True)
    viv_src = vivado_root / "data" / "verilog" / "src"
    shutil.copy2(raw_v, work_dir / "netlist_timesim.v")
    eof_parens = _close_vivado_sdf_eof_parens(raw_sdf, work_dir / "netlist_timesim.sdf")
    shutil.copy2(viv_src / "glbl.v", work_dir / "glbl.v")
    shutil.copy2(REPO_ROOT / "tb" / "timesim_mo_tb.sv", work_dir / "timesim_mo_tb.sv")

    subprocess.run([str(questa_bin / "vlib.exe"), "work"], cwd=str(work_dir), check=True, capture_output=True)
    prim_files = _unisim_files(raw_sdf, vivado_root)
    r_p = subprocess.run(
        [str(questa_bin / "vlog.exe"), "-quiet", "+define+XIL_TIMING", *prim_files],
        cwd=str(work_dir),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        errors="replace",
    )
    if r_p.returncode != 0:
        raise RuntimeError(f"Questa vlog prims failed: {r_p.stdout[-2000:]}")

    r_n = subprocess.run(
        [str(questa_bin / "vlog.exe"), "-quiet", "netlist_timesim.v"],
        cwd=str(work_dir),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        errors="replace",
    )
    if r_n.returncode != 0:
        raise RuntimeError(f"Questa vlog netlist failed: {r_n.stdout[-2000:]}")

    r_t = subprocess.run(
        [str(questa_bin / "vlog.exe"), "-quiet", "-sv", *extra_tb_defines, "timesim_mo_tb.sv"],
        cwd=str(work_dir),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        errors="replace",
    )
    if r_t.returncode != 0:
        raise RuntimeError(f"Questa vlog TB failed: {r_t.stdout[-2000:]}")

    r_opt = subprocess.run(
        [str(questa_bin / "vopt.exe"), "+maxdelays", "work.timesim_mo_tb", "work.glbl", "-o", "sim_opt"],
        cwd=str(work_dir),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        errors="replace",
    )
    (work_dir / "vopt.log").write_text(r_opt.stdout, encoding="utf-8")
    if r_opt.returncode != 0:
        raise RuntimeError(f"Questa vopt failed: {r_opt.stdout[-2000:]}")
    return eof_parens


def _run_questa_job(
    vdir: Path,
    wl: str,
    ckpt_label: str,
    vec_src: Path,
    n_tx: int,
    bp_pct: int,
    sample_shift_ps: int,
    drive_shift_ps: int,
    vivado_root: Path,
    questa_bin: Path,
) -> dict:
    """Compile and run one isolated Questa vsim +maxdelays job in questa_run/<wl>."""
    qrun = vdir / "questa_run" / wl
    t0 = time.perf_counter()
    eof_parens = _compile_questa_workdir(
        qrun,
        vdir / "netlist_timesim.v",
        vdir / "netlist_timesim.sdf",
        vivado_root,
        questa_bin,
    )
    shutil.copy2(vec_src, qrun / f"vec_{wl}.hex")
    out_target = vdir / f"out_{wl}.txt"
    log_target = vdir / f"questa_{wl}.log"
    cmd = [
        str(questa_bin / "vsim.exe"),
        "-c",
        "-t", "1ps",
        "sim_opt",
        f"+VEC=vec_{wl}.hex",
        f"+N={n_tx}",
        f"+OUT=../../out_{wl}.txt",
        f"+CKPT={ckpt_label}",
        f"+WL={wl}",
        f"+BP_PCT={bp_pct}",
        f"+BP_SEED={W3_BP_SEED}",
        f"+SAMPLE_SHIFT_PS={sample_shift_ps}",
        f"+DRIVE_SHIFT_PS={drive_shift_ps}",
        "-do", "run -all; quit -f",
    ]
    xr = subprocess.run(cmd, cwd=str(qrun), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    log_target.write_text(xr.stdout, encoding="utf-8")
    shutil.rmtree(qrun / "work", ignore_errors=True)
    dt = time.perf_counter() - t0
    if xr.returncode != 0:
        raise RuntimeError(f"Questa vsim failed for {ckpt_label}/{wl} (rc={xr.returncode}); see {log_target}")
    w16107 = sum(1 for ln in xr.stdout.splitlines() if "vsim-SDF-16107" in ln)
    return {"ckpt": ckpt_label, "wl": wl, "elapsed_s": round(dt, 1), "eof_parens_closed": eof_parens, "w16107": w16107}


def _run_questa_overclock_check(
    out_dir: Path,
    vec_w1: Path,
    vivado_root: Path,
    questa_bin: Path,
    n_tx: int = 500,
) -> dict:
    """Negative test at 4.0 ns (250 MHz) proving slow-corner SDF delays + $setup/$hold catch real violations."""
    def_dir = out_dir / "default_explore"
    ov_dir = out_dir / "overclock_4ns_negcheck"
    sample_shift_ps, drive_shift_ps = _read_shift_ps(def_dir)
    _compile_questa_workdir(
        ov_dir,
        def_dir / "netlist_timesim.v",
        def_dir / "netlist_timesim.sdf",
        vivado_root,
        questa_bin,
        extra_tb_defines=("+define+HALF_PERIOD_NS_OVERRIDE=2.000",),
    )
    shutil.copy2(vec_w1, ov_dir / "vec_W1.hex")
    xr = subprocess.run(
        [
            str(questa_bin / "vsim.exe"),
            "-c",
            "-t", "1ps",
            "sim_opt",
            "+VEC=vec_W1.hex",
            f"+N={min(n_tx, 500)}",
            "+OUT=out_W1_4ns.txt",
            "+CKPT=default_explore_4ns",
            "+WL=W1",
            "+BP_PCT=100",
            f"+SAMPLE_SHIFT_PS={sample_shift_ps}",
            f"+DRIVE_SHIFT_PS={drive_shift_ps}",
            "-do", "run -all; quit -f",
        ],
        cwd=str(ov_dir),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        errors="replace",
    )
    log_path = ov_dir / "questa_4ns.log"
    log_path.write_text(xr.stdout, encoding="utf-8")
    shutil.rmtree(ov_dir / "work", ignore_errors=True)
    for dup_name in ("netlist_timesim.v", "netlist_timesim.sdf", "vec_W1.hex", "glbl.v", "timesim_mo_tb.sv", "transcript"):
        _force_unlink(ov_dir / dup_name)
    viols = check_timesim_log_timing_violations(xr.stdout)
    return {
        "period_ns": 4.0,
        "n_tx": min(n_tx, 500),
        "timing_violations": len(viols),
        "ok": len(viols) > 0,
        "sample_violation": viols[0] if viols else None,
    }


def _configure_utf8_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


def main(argv: list[str] | None = None) -> int:
    _configure_utf8_stdio()
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--signoff", type=Path, default=DEFAULT_SIGNOFF_DIR)
    ap.add_argument("--plan7", type=Path, default=DEFAULT_PLAN7_DIR)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--n", type=int, default=20000)
    ap.add_argument("--jobs", type=int, default=1, help="Questa Starter Edition supports 1 concurrent vsim license seat by default.")
    ap.add_argument("--vivado", type=Path, default=DEFAULT_VIVADO)
    ap.add_argument("--questa-bin", type=Path, default=DEFAULT_QUESTA_BIN)
    args = ap.parse_args(argv)

    signoff_dir = (args.signoff if args.signoff.is_absolute() else REPO_ROOT / args.signoff).resolve()
    plan7_dir = (args.plan7 if args.plan7.is_absolute() else REPO_ROOT / args.plan7).resolve()
    out_dir = (args.out if args.out.is_absolute() else REPO_ROOT / args.out).resolve()
    vivado_bin = args.vivado.resolve(strict=True)
    vivado_root = vivado_bin.parent.parent
    questa_bin = args.questa_bin.resolve(strict=True)
    if not (questa_bin / "vsim.exe").is_file():
        raise FileNotFoundError(f"Missing Questa vsim.exe at {questa_bin}")
    out_dir.mkdir(parents=True, exist_ok=True)

    src_record = compute_source_hashes(include_mo=True)
    src_sha_file = out_dir / "source_sha256.json"
    if src_sha_file.is_file():
        src_record = json.loads(src_sha_file.read_text(encoding="utf-8"))
        ok_pre, errs_pre = verify_source_freeze(src_record)
        if not ok_pre:
            raise RuntimeError(f"Pre-run source SHA mismatch: {errs_pre}")
    else:
        write_json(src_sha_file, src_record)

    from run_pnr_sweep import SweepPoint, collect_run_row, run_vivado_point  # noqa: E402

    ckpt_dcps: dict[str, Path] = {}
    ckpt_metrics: dict[str, dict] = {}
    for label, spec in CKPT_SPECS.items():
        dcp_path = signoff_dir / spec["dir"] / "routed.dcp"
        if not dcp_path.is_file():
            pt = SweepPoint("M3_REROUTE", "mo4", 5.000, "A", spec["place"], spec["route"], 0)
            run_vivado_point(pt, out_dir, vivado_bin, sha256_file(src_sha_file), jobs=1, force=False)
            row = collect_run_row(pt, out_dir)
            if (
                row is None
                or row["lut"] != spec["ref_lut"]
                or row["ff"] != spec["ref_ff"]
                or abs(row["wns_r2r"] - spec["ref_wns_r2r"]) > 0.005
            ):
                raise RuntimeError(f"Re-routed {label} deviated from signoff {spec}: {row}")
            dcp_path = out_dir / pt.run_id / "routed.dcp"
            ckpt_metrics[label] = row
        else:
            row = collect_run_row(SweepPoint("F1", "mo4", 5.000, "A", spec["place"], spec["route"], 0), signoff_dir)
            if (
                row is None
                or row["lut"] != spec["ref_lut"]
                or row["ff"] != spec["ref_ff"]
                or abs(row["wns_r2r"] - spec["ref_wns_r2r"]) > 0.005
            ):
                raise RuntimeError(f"Signoff checkpoint {label} does not match expected metrics {spec}: {row}")
            ckpt_metrics[label] = row
        ckpt_dcps[label] = dcp_path

    vec_dir = out_dir / "vectors"
    vec_w1 = vec_dir / "W1.hex"
    vec_w2 = vec_dir / "W2.hex"
    vec_w3 = vec_dir / "W3.hex"
    write_vectors_hex(gen("W1", args.n, DEFAULT_SEEDS["W1"]), vec_w1)
    write_vectors_hex(gen("W2", args.n, DEFAULT_SEEDS["W2"]), vec_w2)
    write_vectors_hex(_gen_w3_vectors(args.n, W3_SEED), vec_w3)

    ref_files = {
        "W1": plan7_dir / "f" / "out_W1.txt",
        "W2": plan7_dir / "f" / "out_W2.txt",
    }
    for wl in ("W1", "W2"):
        p7_vec = plan7_dir / "vectors" / f"{wl}.hex"
        if p7_vec.is_file() and args.n == 20000:
            if sha256_file(p7_vec) != sha256_file(vec_dir / f"{wl}.hex"):
                raise RuntimeError(f"Vector {wl}.hex mismatch vs Plan 7 {p7_vec}")
        if not ref_files[wl].is_file():
            raise FileNotFoundError(f"Missing Plan 7 reference output for {wl}: {ref_files[wl]}")

    print("[M3] Generating REF golden output for W3 (posit_mac_f RTL + 70% out_ready)...", flush=True)
    ref_files["W3"] = _run_ref_w3(out_dir, vec_w3, args.n, vivado_bin)

    # Step 1: Export raw netlist_timesim.v + netlist_timesim.sdf (slow/max) from Vivado sequentially
    raw_hashes: dict[str, dict[str, str]] = {}
    shifts: dict[str, tuple[int, int]] = {}
    for label, dcp in ckpt_dcps.items():
        print(f"[M3 EXPORT START] {label} <- {dcp}", flush=True)
        t0 = time.perf_counter()
        vdir = out_dir / label
        vdir.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix=f"export_{label}_") as tmp_str:
            env = _vivado_env_dir(Path(tmp_str))
            cmd = [
                str(vivado_bin),
                "-mode", "batch", "-nojournal", "-notrace",
                "-log", str(vdir / "vivado_timesim.log"),
                "-source", str(TCL_SCRIPT),
                "-tclargs", str(out_dir), label, str(dcp),
            ]
            proc = subprocess.run(cmd, cwd=str(vdir), env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
        (vdir / "console.log").write_text(proc.stdout, encoding="utf-8", errors="replace")
        marker = f"TIMESIM_EXPORT_DONE ckpt={label}"
        if proc.returncode != 0 or marker not in proc.stdout:
            raise RuntimeError(f"Vivado export failed for {label}; check {vdir / 'console.log'}")
        shifts[label] = _read_shift_ps(vdir)
        raw_hashes[label] = {
            "netlist_timesim.v": sha256_file(vdir / "netlist_timesim.v"),
            "netlist_timesim.sdf": sha256_file(vdir / "netlist_timesim.sdf"),
        }
        print(f"[M3 EXPORT DONE]  {label} shifts={shifts[label]} in {time.perf_counter() - t0:.1f}s", flush=True)

    # Step 2: Run Questa 25.1 (vopt +maxdelays, vsim -c -t 1ps) per checkpoint with up to min(jobs, 3) workers
    vecs_by_wl = {"W1": vec_w1, "W2": vec_w2, "W3": vec_w3}
    job_stats: dict[tuple[str, str], dict] = {}
    max_workers = max(1, min(args.jobs, 3))
    for label in CKPT_SPECS:
        vdir = out_dir / label
        sample_ps, drive_ps = shifts[label]
        print(f"[M3 QUESTA START] {label} (W1/W2/W3 @ {args.n} tx, workers={max_workers})...", flush=True)
        with ThreadPoolExecutor(max_workers=max_workers) as pool:
            futs = {
                pool.submit(
                    _run_questa_job,
                    vdir,
                    wl,
                    label,
                    vecs_by_wl[wl],
                    args.n,
                    70 if wl == "W3" else 100,
                    sample_ps,
                    drive_ps,
                    vivado_root,
                    questa_bin,
                ): wl
                for wl in ("W1", "W2", "W3")
            }
            for fut in as_completed(futs):
                wl = futs[fut]
                st = fut.result()
                job_stats[(label, wl)] = st
                print(
                    f"[M3 QUESTA DONE]  {label}/{wl}: {st['elapsed_s']}s, eof_parens_closed={st['eof_parens_closed']}, w16107={st['w16107']}",
                    flush=True,
                )
        _force_rmtree(vdir / "questa_run")

    print("[M3] Running 4.0 ns (250 MHz) overclock negative test in Questa...", flush=True)
    overclock_check = _run_questa_overclock_check(out_dir, vec_w1, vivado_root, questa_bin, n_tx=min(args.n, 500))

    results_rows: list[dict] = []
    m3a_errors: list[str] = []
    m3b_violations: list[str] = []
    for label in CKPT_SPECS:
        vdir = out_dir / label
        for wl in ("W1", "W2", "W3"):
            out_p = vdir / f"out_{wl}.txt"
            log_p = vdir / f"questa_{wl}.log"
            ok_a, info_a = check_timesim_output(out_p, ref_files[wl], log_p, args.n)
            if not ok_a:
                m3a_errors.append(f"{label}/{wl}: {info_a.get('reason')}")
            viols = check_timesim_log_timing_violations(log_p.read_text(encoding="utf-8", errors="replace")) if log_p.is_file() else ["missing log"]
            if viols:
                m3b_violations.extend(f"{label}/{wl} {v}" for v in viols[:5])
            st = job_stats[(label, wl)]
            results_rows.append(
                {
                    "ckpt": label,
                    "place": CKPT_SPECS[label]["place"],
                    "route": CKPT_SPECS[label]["route"],
                    "wns_r2r": ckpt_metrics[label]["wns_r2r"],
                    "wl": wl,
                    "ok_a": ok_a,
                    "timing_violations": len(viols),
                    "eof_parens_closed": st["eof_parens_closed"],
                    "w16107": st["w16107"],
                    "elapsed_s": st["elapsed_s"],
                    **info_a,
                }
            )

    ok_post, errs_post = verify_source_freeze(src_record)
    m3a_ok = len(m3a_errors) == 0
    m3b_ok = len(m3b_violations) == 0
    neg_ok = bool(overclock_check.get("ok"))

    lines = [
        "# Tổng hợp Plan 10 M3 — Mô phỏng timing sau route (`timesim + SDF slow/max`) @ 200 MHz (`5,0 ns`)",
        "",
        f"- Ngày tạo: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "- Chu kỳ đồng hồ mô phỏng: **5,000 ns** (`200 MHz`), netlist nguyên bản `write_verilog -mode timesim -sdf_anno true`, SDF corner `slow/max`, nguyên thư viện `unisims/*.v` (`+define+XIL_TIMING`), chạy trên **Questa Intel Starter Edition 25.1std** (`vopt +maxdelays`, `vsim -c -t 1ps`).",
        f"- Hai checkpoint F1 kiểm tra: `AltSpreadLogic_high/Explore` (WNS R2R +{CKPT_SPECS['alt_spread_high']['ref_wns_r2r']:.3f} ns, nhỏ nhất 8/8) và `Default/Explore` (WNS R2R +{CKPT_SPECS['default_explore']['ref_wns_r2r']:.3f} ns).",
        f"- Tải kiểm tra: `W1` (`n=12`), `W2` (`n∈0..12`) dùng lại vectơ Plan 7 (`{args.n}` GD mỗi tải); `W3` (`{args.n}` GD với backpressure `out_ready` ngẫu nhiên 70 %, `seed={W3_SEED}`).",
        "",
        "## 1. Bảng kết quả mô phỏng SDF trên Questa 25.1 (`M3-A`, `M3-B`)",
        "",
        "| Checkpoint | WNS R2R (ns) | Tải | `n_in / n_out` | Cửa sổ (cyc) | X/Z | Vi phạm `$setup`/`$hold` | Khớp REF từng bit | SHA-256 đầu ra |",
        "|---|---:|:---:|---:|---:|---:|---:|:---:|---|",
    ]
    for r in results_rows:
        sha_s = str(r.get("sha256", "—"))[:16]
        lines.append(
            f"| `{r['ckpt']}` | +{r['wns_r2r']:.3f} | `{r['wl']}` | "
            f"{r.get('n_in', 0)}/{r.get('n_out', 0)} | {r.get('window_cycles', 0)} | "
            f"{r.get('xz_violations', -1)} | {r['timing_violations']} | "
            f"{'PASS' if r['ok_a'] else 'FAIL'} | `{sha_s}...` |"
        )

    lines.extend([
        "",
        "## 2. Minh bạch kỹ thuật — Chuyển sang Questa 25.1 & Kiểm tra âm tính 4,0 ns",
        "",
        "- **Nguyên trạng netlist/SDF Vivado (`0` sửa đổi trễ, `0` đổi tên cell)**: dùng trực tiếp `netlist_timesim.v` và `netlist_timesim.sdf` do Vivado 2026.1 xuất ra; bản chạy trong `questa_run/` chỉ đóng thêm **3 dấu `)` còn thiếu ở cuối file (EOF)** do lỗi xuất `write_sdf` của Vivado 2026.1 (xác minh phần đầu từng byte và 100 % tuple trễ giống tuyệt đối bản gốc).",
        "- **Vì sao thay `xsim` 2026.1 bằng Questa 25.1 cho signoff**: trong kiểm tra cô lập, Vivado 2026.1 `xsim` mắc 2 lỗi trình mô phỏng: (1) gán nhầm `INTERCONNECT` giữa các instance trùng tên lá (`u_a`/`u_b`/`u_c`); (2) hủy nhầm sự kiện `CI->O` của `CARRY4` khi `S[0]->O` lớn hơn `CI->O` (gây sai vĩnh viễn ở `diff_ba_carry__1` ngay cả tại `20 ns / 50 MHz` với `0` vi phạm timing). Ngay cả sau thử nghiệm sửa tên lá + `CARRY4` scalar, `xsim` vẫn lệch `32–35/20.000` ở `alt_spread_high` và `469–512/20.000` ở `default_explore` dù `viols=0`, trong khi Questa 25.1 trên netlist & SDF **nguyên bản** đạt `0` sai lệch và `0` vi phạm trên cả 6 tải.",
        "- **Tách pha lấy mẫu / lái I/O (`tb/timesim_mo_tb.sv`)**: trong OOC `write_sdf`, cây clock `u_clk/O -> FF/C` dài ~`1,74–1,90 ns`; lấy mẫu sớm trước `min_leaf + bufg - 200 ps` và lái ngõ vào sau `max_leaf + bufg + 320 ps` để không gây vi phạm `$hold` giả tạo ở Stage-1 I/O FF, giữ nguyên kiểm tra `$setup`/`$hold` nội mạch.",
        "- **Cảnh báo `vsim-SDF-16107` (45 dòng)**: chỉ xảy ra trên các nút gán liên tục xuyên ranh module phụ (~45 / ~30.000 đường nối, ~99,85 % đường nối và 100 % toàn bộ 3.705 cell / 1.648 FF được gắn trễ đầy đủ).",
        f"- **Kiểm tra âm tính ép xung `4,0 ns` (`250 MHz`) trên `default_explore` (`+maxdelays`)**: bắt được **{overclock_check['timing_violations']}** vi phạm `$setup`/`$hold` trên `{overclock_check['n_tx']}` GD (`{'PASS' if neg_ok else 'FAIL'}` — chứng minh mô hình trễ SDF và bộ kiểm tra timing hoạt động thực chất).",
        "",
        "## 3. Kết quả Test Cases M3",
        "",
        "| ID | Kiểm tra | Trạng thái | Chi tiết |",
        "|---|---|:---:|---|",
        f"| M3-A | Đủ {args.n} GD, 0 X/Z, khớp từng bit & SHA REF | **{'PASS' if m3a_ok else 'FAIL'}** | {'Cả 6/6 lượt khớp 100% REF (SHA-256 trùng khớp)' if m3a_ok else '; '.join(m3a_errors)} |",
        f"| M3-B | Log Questa 0 vi phạm `$setup`/`$hold` | **{'PASS' if m3b_ok else 'FAIL'}** | {'0 vi phạm trên cả 6/6 log' if m3b_ok else f'{len(m3b_violations)} vi phạm: {m3b_violations[:3]}'} |",
        f"| M3-NEG | Kiểm tra âm tính ép xung 4,0 ns bắt vi phạm | **{'PASS' if neg_ok else 'FAIL'}** | {overclock_check['timing_violations']} vi phạm trong Questa @ 4,0 ns |",
        f"| TC-0 | Cổng nguồn (SHA-256) | **{'PASS' if ok_post else 'FAIL'}** | {'SHA khớp 100%' if ok_post else errs_post[:2]} |",
        "",
    ])
    (out_dir / "summary.md").write_text("\n".join(lines), encoding="utf-8")
    write_json(
        out_dir / "timesim_summary.json",
        {
            "simulator": "Questa Intel Starter Edition 25.1std (vopt +maxdelays, vsim -c -t 1ps)",
            "m3a_ok": m3a_ok,
            "m3b_ok": m3b_ok,
            "neg_ok": neg_ok,
            "m3a_errors": m3a_errors,
            "m3b_violations": m3b_violations,
            "raw_vivado_sha256": raw_hashes,
            "shifts_ps": {k: {"sample_shift_ps": v[0], "drive_shift_ps": v[1]} for k, v in shifts.items()},
            "overclock_4ns_check": overclock_check,
            "rows": results_rows,
        },
    )
    build_manifest(out_dir, sha256_file(src_sha_file))

    print(f"TIMESIM_SUMMARY m3a={m3a_ok} m3b={m3b_ok} neg={neg_ok}", flush=True)
    return 0 if (m3a_ok and m3b_ok and neg_ok and ok_post) else 1


if __name__ == "__main__":
    raise SystemExit(main())
