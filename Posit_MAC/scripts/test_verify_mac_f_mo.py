#!/usr/bin/env python3
"""Unit tests (T-S1, T-S2) for scripts/verify_mac_f_mo.py check subcommand."""

from __future__ import annotations

from pathlib import Path
import subprocess
import sys

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import verify_mac_f_mo as mod  # noqa: E402

SCRIPT_PATH = SCRIPTS_DIR / "verify_mac_f_mo.py"


def _write_complete_logs(out_dir: Path, overrides: dict[tuple[str, int], int] | None = None, skip: set[tuple[str, int]] | None = None) -> None:
    logs_dir = out_dir / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    overrides = overrides or {}
    skip = skip or set()
    for test, exp in mod.EXPECTED_ACCEPTED.items():
        for lanes in mod.EXPECTED_LANES:
            if (test, lanes) in skip:
                continue
            cnt = overrides.get((test, lanes), exp)
            ln = f"RESULT test={test} lanes={lanes} accepted={cnt} completed={cnt} mismatches=0 PASS\n"
            (logs_dir / f"{test}_L{lanes}.log").write_text(ln, encoding="utf-8")


def test_ts1_check_detects_missing_test_and_passes_complete(tmp_path: Path) -> None:
    """T-S1: Complete 30/30 passes; removing T9 lanes=1 causes nonzero exit naming T9 L1."""
    full_dir = tmp_path / "full"
    _write_complete_logs(full_dir)
    res_ok = subprocess.run(
        [sys.executable, str(SCRIPT_PATH), "check", "--out", str(full_dir)],
        capture_output=True,
        text=True,
    )
    assert res_ok.returncode == 0, res_ok.stdout + res_ok.stderr
    assert "CHECK_PASS 30/30" in res_ok.stdout

    missing_dir = tmp_path / "missing_t9_l1"
    _write_complete_logs(missing_dir, skip={("T9", 1)})
    res_bad = subprocess.run(
        [sys.executable, str(SCRIPT_PATH), "check", "--out", str(missing_dir)],
        capture_output=True,
        text=True,
    )
    assert res_bad.returncode != 0
    combined = res_bad.stdout + res_bad.stderr
    assert "T9" in combined
    assert "L1" in combined


def test_ts2_check_detects_truncated_transactions(tmp_path: Path) -> None:
    """T-S2: EXPECTED_ACCEPTED matches full Plan 2 counts and rejects T2 lanes=4 accepted=50000."""
    expected_map = {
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
    assert mod.EXPECTED_ACCEPTED == expected_map

    trunc_dir = tmp_path / "truncated_t2_l4"
    _write_complete_logs(trunc_dir, overrides={("T2", 4): 50_000})
    res = subprocess.run(
        [sys.executable, str(SCRIPT_PATH), "check", "--out", str(trunc_dir)],
        capture_output=True,
        text=True,
    )
    assert res.returncode != 0
    combined = res.stdout + res.stderr
    assert "T2" in combined
    assert "50000" in combined
