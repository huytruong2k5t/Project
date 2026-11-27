#!/usr/bin/env python3
"""Verify Plan 8 (Pha A / Pha B) numbers, phrasing rules, table consistency, build health, and freeze scope."""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import difflib
import hashlib
import json
from pathlib import Path
import re
import sys
from typing import Sequence

TEX_FILES_EXCLUDE_DIRS = {".build", ".snap", ".tools", "tools"}

# Unconditionally banned outdated MAC-F numbers (153.85 MHz / 8.53 M MAC/s era)
UNCONDITIONAL_BANNED_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("8,53 / 8.53", re.compile(r"(?<![\d{])(?:8\{,\}53|8,53|8\.53)(?!\d)")),
    ("3,57 / 3.57", re.compile(r"(?<![\d{])(?:3\{,\}57|3,57|3\.57)(?!\d)")),
    ("1,33 lần", re.compile(r"(?<![\d{])(?:1\{,\}33|1,33|1\.33)\s*lần\b")),
    ("120 us", re.compile(r"(?<![\d{])120(?:\\,|~|\s)*(?:\$)?\\mu(?:\$)?s\b")),
    ("119,9", re.compile(r"(?<![\d{])(?:119\{,\}9|119,9|119\.9)(?!\d)")),
    ("32,8%", re.compile(r"(?<![\d{])(?:32\{,\}8|32,8|32\.8)(?:\s*|\s*\\)%")),
    ("18,71", re.compile(r"(?<![\d{])(?:18\{,\}71|18,71|18\.71)(?!\d)")),
    ("1,43e5", re.compile(r"(?:1\{,\}43|1,43|1\.43)\s*(?:\{\s*\\times\s*\}|\\times|×)\s*10\^\{?5\}?")),
    ("6,15", re.compile(r"(?<![\d{])(?:6\{,\}15|6,15|6\.15)(?!\d)")),
)

# Conditionally allowed old Fmax baseline strings (history / baseline comparison rows only)
HISTORICAL_FMAX_RE = re.compile(
    r"(?<![\d{])(?:153\{,\}85?|153[.,]85?|154\{,\}42|154[.,]42)(?!\d)"
)

FORBIDDEN_PHRASES: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("multi-seed", re.compile(r"\bmulti[- ]seed\b", re.IGNORECASE)),
    ("dư địa lớn", re.compile(r"dư\s+địa\s+lớn", re.IGNORECASE)),
)

PHASE_A_MULTILANE_FILES: tuple[str, ...] = (
    "council/03_multilane.tex",
    "council/04_multilane.tex",
    "council/05_multilane.tex",
    "council/tables/multilane_ppa.tex",
)

PHASE_A_ENERGY_RE = re.compile(
    r"(?:\bmW\b|\bnJ\b|(?<![\d{])(?:0[.,{]*699|1[.,{]*249|1[.,{]*988|0[.,{]*591|0[.,{]*555|0[.,{]*853)(?!\d))"
)

FROZEN_EXEMPT_TABLE = "council/tables/app_benchmarks.tex"

ALLOWED_SCOPE_EXACT = {
    "council.tex",
    "DIFF_phaseA_20261121.patch",
}
ALLOWED_SCOPE_PREFIXES = (
    "council/",
    "tools/",
    ".snap/",
    ".build/",
)
ALLOWED_NEW_TOP_PDF_GLOB = re.compile(r"^Ban_thao_hoi_dong_Posit_MAC_2026\d{4}_phase[AB]\.pdf$")


@dataclass
class CheckResult:
    cid: str
    passed: bool
    summary: str
    details: list[str]


def _normalize_tex_text(s: str) -> str:
    """Normalize LaTeX brace commas and thin spaces for robust numeric/phrase checks."""
    out = re.sub(r"\\texttt\{([^}]*)\}", r"\1", s)
    out = re.sub(r"\\textbf\{([^}]*)\}", r"\1", out)
    out = re.sub(r"\\textsuperscript\{[^}]*\}", "", out)
    out = out.replace("\\_", "_")
    out = out.replace("$", "")
    out = out.replace("{,}", ",")
    out = out.replace("\\,", " ")
    out = out.replace("~", " ")
    out = re.sub(r"\s+", " ", out)
    return out.strip()


def _split_sentences(raw_text: str) -> list[tuple[int, str]]:
    """Split TeX text (comments stripped) into (start_line, sentence_text) pairs."""
    cleaned_lines: list[tuple[int, str]] = []
    for idx, line in enumerate(raw_text.splitlines(), start=1):
        # Strip unescaped TeX comments
        stripped = re.sub(r"(?<!\\)%.*$", "", line)
        if stripped.strip():
            cleaned_lines.append((idx, stripped))

    sentences: list[tuple[int, str]] = []
    cur_parts: list[str] = []
    cur_start = 1

    def flush() -> None:
        nonlocal cur_parts
        if cur_parts:
            joined = " ".join(p.strip() for p in cur_parts if p.strip()).strip()
            if joined:
                sentences.append((cur_start, joined))
            cur_parts = []

    # Protect decimals, abbreviations like "vs.", and TeX table end \\
    sent_end_re = re.compile(r"(?<!\d)(?<!\bvs)(?<!\bet al)\.(?=\s|$)|\\\\(?:\s*\[[^\]]*\])?")
    for lineno, txt in cleaned_lines:
        if not cur_parts:
            cur_start = lineno
        pos = 0
        for m in sent_end_re.finditer(txt):
            chunk = txt[pos : m.end()]
            cur_parts.append(chunk)
            flush()
            pos = m.end()
            cur_start = lineno
        rem = txt[pos:].strip()
        if rem:
            if not cur_parts:
                cur_start = lineno
            cur_parts.append(rem)
        # Blank-line paragraph break also closes a heading/bullet
    flush()
    return sentences


def _iter_council_tex(root: Path) -> list[tuple[str, Path]]:
    items: list[tuple[str, Path]] = []
    ctex = root / "council.tex"
    if ctex.is_file():
        items.append(("council.tex", ctex))
    cdir = root / "council"
    if cdir.is_dir():
        for p in sorted(cdir.rglob("*.tex")):
            rel = p.relative_to(root).as_posix()
            items.append((rel, p))
    return items


def check_r1_build(root: Path) -> CheckResult:
    log_path = root / ".build" / "council.log"
    if not log_path.is_file():
        return CheckResult("R1", True, "Bỏ qua R1 trên cây test giả (không có .build/council.log)", [])

    log_txt = log_path.read_text(encoding="utf-8", errors="replace")
    stdout_path = root / ".build" / "tectonic_last_stdout.txt"
    combined = log_txt
    if stdout_path.is_file():
        combined += "\n" + stdout_path.read_text(encoding="utf-8", errors="replace")

    m_pages = re.search(r"Output written on [^\r\n]*\((\d+)\s+pages?\b", combined)
    pages_str = m_pages.group(1) if m_pages else "?"

    undef_lines = [
        ln.strip()
        for ln in combined.splitlines()
        if re.search(r"(?:Reference|Citation).*undefined|There were undefined references", ln, re.IGNORECASE)
    ]
    overfull_vals = [float(m.group(1)) for m in re.finditer(r"Overfull \\hbox \(([0-9.]+)pt too wide\)", combined)]
    overfull_gt5 = [v for v in overfull_vals if v > 5.0]

    base_file = root / ".snap" / "before_20261121" / "baseline_build.json"
    base_gt5 = None
    base_pages = None
    if base_file.is_file():
        base_data = json.loads(base_file.read_text(encoding="utf-8"))
        base_gt5 = base_data.get("overfull_gt5pt")
        base_pages = base_data.get("pages")

    ok_undef = len(undef_lines) == 0
    ok_overfull = True if base_gt5 is None else (len(overfull_gt5) <= int(base_gt5))
    passed = ok_undef and ok_overfull
    details = [
        f"pages={pages_str} (baseline={base_pages})",
        f"undefined_warnings={len(undef_lines)}",
        f"overfull_gt5pt={len(overfull_gt5)} (baseline={base_gt5}, values={overfull_gt5})",
    ]
    details.extend(undef_lines[:10])
    return CheckResult(
        "R1",
        passed,
        f"Build log: pages={pages_str}, undefined={len(undef_lines)}, Overfull>5pt={len(overfull_gt5)} (baseline={base_gt5})",
        details,
    )


def _is_historical_fmax_allowed(rel: str, line: str, file_lines: Sequence[str], lineno_1: int) -> bool:
    if rel in ("council/tables/fmax_sweep_summary.tex", FROZEN_EXEMPT_TABLE):
        return True
    if rel == "council/tables/fpga_synth_vs_route.tex":
        return any(tok in line for tok in ("6,5", "6{,}5", "10\\,ns", "10 ns", "Ghi chú"))
    if rel in ("council/05.tex", "council/05_analysis.tex"):
        # Allowed ONLY inside tightening progression paragraphs / notes comparing intermediate 6.5 ns step -> 5.8 ns
        win_lo = max(0, lineno_1 - 6)
        win_hi = min(len(file_lines), lineno_1 + 5)
        ctx = "\n".join(file_lines[win_lo:win_hi])
        # Never allowed in chain timing (107 us) or final throughput bullet or conclusion
        if "tab:chain-cycles" in line or "nhanh hơn" in line or "chuỗi $1.024$" in ctx or "6,90" in ctx:
            return False
        if any(k in ctx for k in ("6,5", "6{,}5", "trung gian", "siết", "quét 8 chiến lược", "một lượt", "trước tách", "10\\,ns", "$10$\\,ns", "10{,}000\\,ns", "$10{,}000$\\,ns", "10 ns")):
            return True
    return False


def check_r2_banned_old(root: Path) -> CheckResult:
    violations: list[str] = []
    remaining_153_154: list[str] = []
    notes: list[str] = []

    for rel, path in _iter_council_tex(root):
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        for idx, raw_ln in enumerate(lines, start=1):
            ln = re.sub(r"(?<!\\)%.*$", "", raw_ln)
            if not ln.strip():
                continue

            if rel == FROZEN_EXEMPT_TABLE:
                if HISTORICAL_FMAX_RE.search(ln):
                    notes.append(f"[FROZEN EXEMPT §4/R7] {rel}:{idx}: {raw_ln.strip()}")
                    remaining_153_154.append(f"{rel}:{idx} [FROZEN_EXEMPT]: {raw_ln.strip()}")
                continue

            for label, rx in UNCONDITIONAL_BANNED_PATTERNS:
                if rx.search(ln):
                    violations.append(f"{rel}:{idx}: [banned '{label}'] {raw_ln.strip()}")

            if HISTORICAL_FMAX_RE.search(ln):
                allowed = _is_historical_fmax_allowed(rel, ln, lines, idx)
                tag = "ALLOWED_HIST" if allowed else "FORBIDDEN"
                remaining_153_154.append(f"{rel}:{idx} [{tag}]: {raw_ln.strip()}")
                if not allowed:
                    violations.append(f"{rel}:{idx}: [unexempt 153.8/154.42] {raw_ln.strip()}")

    passed = len(violations) == 0
    details = violations + notes + (["--- Remaining 153.8 / 154.42 occurrences ---"] + remaining_153_154 if remaining_153_154 else [])
    return CheckResult(
        "R2",
        passed,
        f"Old banned numbers: violations={len(violations)}, remaining_hist={len(remaining_153_154)}",
        details,
    )


def _extract_block(txt: str, start_pat: str, end_pat: str) -> str:
    m1 = re.search(start_pat, txt)
    if not m1:
        return ""
    m2 = re.search(end_pat, txt[m1.end() :])
    return txt[m1.end() : m1.end() + m2.start()] if m2 else txt[m1.end() :]


def check_r3_required_new(root: Path) -> CheckResult:
    missing: list[str] = []

    req_172_comma = (
        "council.tex",
        "council/01.tex",
        "council/03_add_pack.tex",
        "council/05.tex",
        "council/06.tex",
        "council/tables/fpga_power_throughput.tex",
        "council/tables/literature_comparison.tex",
        "council/tables/fpga_synth_vs_route.tex",
        "council/tables/fmax_sweep_summary.tex",
    )
    for rel in req_172_comma:
        p = root / rel
        if not p.is_file():
            missing.append(f"Missing file {rel}")
            continue
        txt = _normalize_tex_text(p.read_text(encoding="utf-8", errors="replace"))
        if rel == "council.tex":
            tomtat = _extract_block(txt, r"\\chapter\*\{Tóm tắt đồ án\}", r"\\chapter\*\{Abstract\}")
            abstract = _extract_block(txt, r"\\chapter\*\{Abstract\}", r"\\reportcontents")
            if "172,4" not in tomtat:
                missing.append("council.tex (Tóm tắt) missing 172,4")
            if "172.4" not in abstract:
                missing.append("council.tex (Abstract) missing 172.4")
            for name, blk in (("Tóm tắt", tomtat), ("Abstract", abstract)):
                if not ("200" in blk and "R2R" in blk and "8/8" in blk):
                    missing.append(f"council.tex ({name}) missing 200 + R2R + 8/8")
        else:
            if "172,4" not in txt:
                missing.append(f"{rel} missing 172,4")

    checks_per_file: list[tuple[str, Sequence[str]]] = [
        ("council/05.tex", ("9,56", "4,00", "1,49", "107")),
        ("council/tables/fpga_power_throughput.tex", ("9,56", "172,41")),
        ("council/06.tex", ("9,56", "4,00", "200", "R2R", "8/8")),
        ("council/05_multilane.tex", ("200", "R2R", "8/8")),
    ]
    for rel, toks in checks_per_file:
        p = root / rel
        if not p.is_file():
            missing.append(f"Missing file {rel}")
            continue
        txt = _normalize_tex_text(p.read_text(encoding="utf-8", errors="replace"))
        for t in toks:
            if t not in txt:
                missing.append(f"{rel} missing '{t}'")

    return CheckResult(
        "R3",
        len(missing) == 0,
        f"New required numbers: missing={len(missing)}",
        missing,
    )


def _parse_latex_rows(txt: str) -> list[list[str]]:
    clean = re.sub(r"(?<!\\)%.*$", "", txt, flags=re.MULTILINE)
    rows: list[list[str]] = []
    # Match lines ending with \\ inside tabular body
    for raw_row in clean.split("\\\\"):
        if "&" not in raw_row:
            continue
        # Strip structural markers before row content
        row_s = re.sub(r"\\(?:toprule|midrule|bottomrule|hline|addlinespace\[[^\]]*\]|cmidrule(?:\([^)]*\))?\{[^}]*\}|vspace\{[^}]*\})", "", raw_row)
        row_s = row_s.strip()
        if not row_s or row_s.startswith("\\"):
            # Could still begin with \textbf{...}; check if first token is \begin or \caption
            if re.match(r"\\(?:begin|end|caption|label|centering|footnotesize|small|setlength|renewcommand)\b", row_s):
                # Strip preamble lines glued before first row
                lines = [ln for ln in row_s.splitlines() if not re.match(r"\s*\\(?:begin|end|caption|label|centering|footnotesize|small|setlength|renewcommand|toprule|midrule|bottomrule|hline)\b", ln)]
                row_s = " ".join(lines).strip()
        if "&" not in row_s:
            continue
        cells = [_normalize_tex_text(c) for c in row_s.split("&")]
        rows.append(cells)
    return rows


def check_r4_tables(root: Path, phase: str) -> CheckResult:
    errs: list[str] = []

    # 1) chain_cycles.tex F column
    cc_path = root / "council" / "tables" / "chain_cycles.tex"
    if not cc_path.is_file():
        errs.append("Missing council/tables/chain_cycles.tex")
    else:
        cc_txt = cc_path.read_text(encoding="utf-8", errors="replace")
        cc_norm = _normalize_tex_text(cc_txt)
        if "F 172,4" not in cc_norm and "172,4 MHz" not in cc_norm:
            errs.append("chain_cycles.tex missing 'F (172,4 MHz)' column header")
        expected_f = ["1,73", "6,71", "26,8", "107", "1,66", "6,59", "26,7", "107", "1,66", "6,75", "26,7", "107"]
        rows = _parse_latex_rows(cc_txt)
        data_rows = [r for r in rows if len(r) == 8 and any(k in r[0] for k in ("Cùng dấu", "Xen dấu", "Gần triệt tiêu"))]
        obs_f = [r[6].replace("$", "").strip() for r in data_rows]
        if obs_f != expected_f:
            errs.append(f"chain_cycles.tex col F mismatch: got {obs_f}, expected {expected_f}")

    # 2) fpga_power_throughput.tex MAC-F row
    fpt_path = root / "council" / "tables" / "fpga_power_throughput.tex"
    if not fpt_path.is_file():
        errs.append("Missing council/tables/fpga_power_throughput.tex")
    else:
        fpt_raw = fpt_path.read_text(encoding="utf-8", errors="replace")
        fpt_rows = _parse_latex_rows(fpt_raw)
        macf_row = next((r for r in fpt_rows if len(r) == 9 and "MAC-F" in r[0]), None)
        if macf_row is None:
            errs.append("fpga_power_throughput.tex missing 9-col MAC-F row")
        else:
            exp_cells = {
                1: "1.221",
                2: "781",
                3: "0",
                4: "172,4",
                5: "14--25 (18,0)",
                6: "6,90--12,3 (9,56)",
                7: "4 / 72",
                8: "0,721",
            }
            for idx, exp in exp_cells.items():
                if macf_row[idx] != exp:
                    errs.append(f"fpga_power_throughput.tex MAC-F col {idx}='{macf_row[idx]}', expected '{exp}'")
        if not re.search(r"1\{,\}28\s*(?:\{\s*\\times\s*\}|\\times|×)\s*10\^5", fpt_raw):
            errs.append("fpga_power_throughput.tex footnote missing 1,28×10^5")

    # 3) multilane_ppa.tex exact cells from Plan 8 §3.2
    mlp_path = root / "council" / "tables" / "multilane_ppa.tex"
    if not mlp_path.is_file():
        errs.append("Missing council/tables/multilane_ppa.tex")
    else:
        mlp_raw = mlp_path.read_text(encoding="utf-8", errors="replace")
        mlp_rows = _parse_latex_rows(mlp_raw)
        expected_ml = [
            ("MAC-F", ("1.221", "781", "0", "172,4", "0,0554 / 0,0593", "9,56 / 10,2", "1,28")),
            ("mo1", ("1.264", "1.164", "0", "185,2", "0,1107 / 0,1270", "20,5 / 23,5", "6,17")),
            ("mo2", ("1.425", "1.329", "0", "200", "0,2161 / 0,2421", "43,2 / 48,4", "3,30")),
            ("mo4", ("1.660", "1.648", "0", "200", "0,4147 / 0,4513", "82,9 / 90,3", "2,00")),
        ]
        for key, toks in expected_ml:
            row = next((r for r in mlp_rows if r and key in r[0]), None)
            if row is None:
                errs.append(f"multilane_ppa.tex missing row '{key}'")
                continue
            row_joined = " | ".join(row)
            for tok in toks:
                if tok not in row_joined:
                    errs.append(f"multilane_ppa.tex row '{key}' missing '{tok}' in '{row_joined}'")

    # 4) In Phase B, also verify multilane_energy_saif.tex if present
    if phase == "B":
        saif_path = root / "council" / "tables" / "multilane_energy_saif.tex"
        if not saif_path.is_file():
            errs.append("Phase B requires council/tables/multilane_energy_saif.tex")
        else:
            saif_norm = _normalize_tex_text(saif_path.read_text(encoding="utf-8", errors="replace"))
            for tok in ("4,7", "9,0", "9,5", "14,8", "15,5", "24,5", "25,0", "0,853", "0,794", "0,818", "0,748", "0,687", "0,639", "0,591", "0,555"):
                if tok not in saif_norm:
                    errs.append(f"multilane_energy_saif.tex missing '{tok}'")

    return CheckResult("R4", len(errs) == 0, f"Table verification: errors={len(errs)}", errs)


def check_r5_phrasing(root: Path) -> CheckResult:
    errs: list[str] = []
    matched_sentences: list[str] = []

    target_files = [
        rel
        for rel, _ in _iter_council_tex(root)
        if rel == "council.tex"
        or (rel.startswith("council/") and "/" not in rel[len("council/") :])
        or rel in ("council/tables/literature_comparison.tex", "council/tables/multilane_ppa.tex", "council/tables/fmax_sweep_summary.tex")
    ]

    for rel in target_files:
        p = root / rel
        if not p.is_file():
            continue
        raw = p.read_text(encoding="utf-8", errors="replace")
        for lineno, sent in _split_sentences(raw):
            norm = _normalize_tex_text(sent)
            # Check 1: any sentence mentioning 200 MHz for mo/multilane must contain R2R
            if re.search(r"\b200(?:\.00|\{,\}00|,00)?\s*MHz", norm, re.IGNORECASE) and re.search(
                r"(?:mo[124*]|đa\s+làn|multilane|posit_mac_f_mo)", norm, re.IGNORECASE
            ):
                matched_sentences.append(f"[200MHz+mo] {rel}:{lineno}: {norm}")
                if "r2r" not in norm.lower():
                    errs.append(f"R5 [200 MHz sans R2R] {rel}:{lineno}: {norm}")

            # Check 2: any sentence comparing MAC-F vs FP32 on dependent chain must mention estimate
            if ("fp32" in norm.lower()) and re.search(
                r"(?:chuỗi\s+(?:tích\s+lũy\s+)?phụ\s+thuộc|dependent\s+(?:accumulation\s+)?chain)", norm, re.IGNORECASE
            ):
                matched_sentences.append(f"[FP32+dep-chain] {rel}:{lineno}: {norm}")
                if not re.search(r"(?:ước\s+lượng|estimat|extrapolat)", norm, re.IGNORECASE):
                    errs.append(f"R5 [FP32 dep-chain sans 'ước lượng/estimate'] {rel}:{lineno}: {norm}")

            # Capture cfg_ops / thin-margin sentences for inspection
            if "cfg_ops" in norm and re.search(r"không\s+có|without|no\s+cfg_ops|lacks", norm, re.IGNORECASE):
                matched_sentences.append(f"[no-cfg_ops] {rel}:{lineno}: {norm}")
            if rel == "council/05_multilane.tex" and (
                "biên mỏng" in norm.lower() or ("7/8" in norm and "5,2" in norm)
            ):
                matched_sentences.append(f"[thin-margin/7of8] {rel}:{lineno}: {norm}")

    # Mandatory presence checks
    for rel in ("council/03_multilane.tex", "council.tex"):
        p = root / rel
        if not p.is_file():
            errs.append(f"R5 missing file {rel}")
            continue
        raw = p.read_text(encoding="utf-8", errors="replace")
        if rel == "council.tex":
            raw = _extract_block(raw, r"\\chapter\*\{Tóm tắt đồ án\}", r"\\chapter\*\{Abstract\}")
        norm = _normalize_tex_text(raw)
        if not ("không có" in norm.lower() and "cfg_ops" in norm):
            errs.append(f"R5 {rel} missing \"không có\" + \"cfg_ops\"")

    p05m = root / "council/05_multilane.tex"
    if not p05m.is_file():
        errs.append("R5 missing file council/05_multilane.tex")
    else:
        norm05 = _normalize_tex_text(p05m.read_text(encoding="utf-8", errors="replace"))
        if not ("biên mỏng" in norm05.lower() or ("7/8" in norm05 and "5,2" in norm05)):
            errs.append("R5 council/05_multilane.tex missing biên mỏng or 7/8 at 5,2 ns caveat")

    details = errs + (["--- R5 matched sentences for review ---"] + matched_sentences)
    return CheckResult("R5", len(errs) == 0, f"Conditional phrasing checks: errors={len(errs)}, matched={len(matched_sentences)}", details)


def check_r6_forbidden_phrases(root: Path, phase: str) -> CheckResult:
    errs: list[str] = []

    for rel, path in _iter_council_tex(root):
        raw = path.read_text(encoding="utf-8", errors="replace")
        for idx, raw_ln in enumerate(raw.splitlines(), start=1):
            ln = re.sub(r"(?<!\\)%.*$", "", raw_ln)
            if not ln.strip():
                continue
            for label, rx in FORBIDDEN_PHRASES:
                if rx.search(ln):
                    errs.append(f"{rel}:{idx}: [forbidden '{label}'] {raw_ln.strip()}")

        for lineno, sent in _split_sentences(raw):
            norm = _normalize_tex_text(sent)
            if "phys_opt" in norm.lower() and "nâng" in norm.lower():
                errs.append(f"{rel}:{lineno}: [forbidden phys_opt + nâng] {norm}")

            if phase == "A" and rel == "council.tex":
                if re.search(r"\b(?:mo[124]|multilane|đa\s+làn|posit_mac_f_mo)\b", norm, re.IGNORECASE) and re.search(
                    r"(?:\bmW\b|\bnJ\b)", norm
                ):
                    errs.append(f"{rel}:{lineno}: [Phase A mo* energy leak in summary/abstract] {norm}")

            if phase == "A" and rel == "council/06.tex":
                if re.search(r"\b(?:mo[124]|đa\s+làn|posit_mac_f_mo)\b", norm, re.IGNORECASE) and re.search(
                    r"(?:\bmW\b|\bnJ\b)", norm
                ):
                    errs.append(f"{rel}:{lineno}: [Phase A mo* energy leak in 06.tex] {norm}")

            if phase == "B":
                if re.search(r"(?:0[.,]591|0[.,]555)", norm) and re.search(
                    r"(?:0[.,]21|0[.,]22|0[.,]25|\bFP32\b)", norm
                ):
                    errs.append(f"{rel}:{lineno}: [Phase B mixes SAIF nJ/MAC with FP32 vectorless] {norm}")

    if phase == "A":
        for rel in PHASE_A_MULTILANE_FILES:
            p = root / rel
            if not p.is_file():
                continue
            lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
            for idx, raw_ln in enumerate(lines, start=1):
                ln = re.sub(r"(?<!\\)%.*$", "", raw_ln)
                m = PHASE_A_ENERGY_RE.search(ln)
                if m:
                    errs.append(f"{rel}:{idx}: [Phase A energy ban matched '{m.group(0)}'] {raw_ln.strip()}")
            norm = _normalize_tex_text("\n".join(lines))
            if "tab:multilane-energy-saif" in norm:
                errs.append(f"{rel}: [Phase A] must not reference tab:multilane-energy-saif yet")

    return CheckResult("R6", len(errs) == 0, f"Forbidden phrasing & phase {phase} gate: errors={len(errs)}", errs)


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for ch in iter(lambda: fh.read(65536), b""):
            h.update(ch)
    return h.hexdigest()


def check_r7_ac_and_frozen_tables(root: Path) -> CheckResult:
    snap = root / ".snap" / "before_20261121"
    if not snap.is_dir():
        return CheckResult("R7", True, "Bỏ qua R7 trên cây test giả (không có .snap/before_20261121)", [])

    errs: list[str] = []
    # Check frozen SHA for tables
    frozen_file = snap / "frozen_sha256.json"
    repo_root = root.parents[1]
    if frozen_file.is_file():
        fmap = json.loads(frozen_file.read_text(encoding="utf-8"))
        for tbl in (
            "doc/Posit_MAC_LaTeX/council/tables/paired_cancel_metrics.tex",
            "doc/Posit_MAC_LaTeX/council/tables/prepack_accuracy.tex",
            "doc/Posit_MAC_LaTeX/council/tables/app_benchmarks.tex",
        ):
            p = repo_root / tbl
            if tbl not in fmap or not p.is_file() or _sha256_file(p) != fmap[tbl]:
                errs.append(f"Frozen table changed/missing: {tbl}")

    # Diff all pre-existing council.tex & council/**/*.tex against snapshot and verify zero changed lines touch AC-01/AC-03 tokens
    ac_pat = re.compile(r"(?:AC-01|AC-03|520|377\.032|ghép\s+cặp)")
    snap_files: list[str] = ["council.tex"] + [p.relative_to(snap).as_posix() for p in sorted((snap / "council").rglob("*.tex"))]
    for rel in snap_files:
        old_lines = (snap / rel).read_text(encoding="utf-8", errors="replace").splitlines()
        new_p = root / rel
        if not new_p.is_file():
            errs.append(f"Snapshot file deleted: {rel}")
            continue
        new_lines = new_p.read_text(encoding="utf-8", errors="replace").splitlines()
        if old_lines == new_lines:
            continue
        for dl in difflib.unified_diff(old_lines, new_lines, fromfile=f"snap/{rel}", tofile=rel, lineterm=""):
            if dl.startswith(("+++", "---", "@@")):
                continue
            if dl[0] in ("+", "-") and ac_pat.search(dl[1:]):
                errs.append(f"{rel}: diff touches protected AC-01/AC-03 content: {dl}")

    return CheckResult("R7", len(errs) == 0, f"AC-01/AC-03 & frozen tables: errors={len(errs)}", errs)


def check_r8_scope_and_repo_freeze(root: Path, phase: str) -> CheckResult:
    snap = root / ".snap" / "before_20261121"
    if not snap.is_dir():
        return CheckResult("R8", True, "Bỏ qua R8 trên cây test giả (không có .snap/before_20261121)", [])

    errs: list[str] = []
    frozen_file = snap / "frozen_sha256.json"
    repo_root = root.parents[1]
    if not frozen_file.is_file():
        errs.append("Missing frozen_sha256.json in snapshot")
    else:
        fmap = json.loads(frozen_file.read_text(encoding="utf-8"))
        # Check every frozen path in Posit_MAC/rtl, Posit_MAC/results, main.tex, preamble.tex, chapters/*
        for rel_repo, exp_sha in fmap.items():
            p = repo_root / rel_repo
            if not p.is_file() or _sha256_file(p) != exp_sha:
                errs.append(f"Frozen file modified or missing: {rel_repo}")

    # Check scope of files inside doc/Posit_MAC_LaTeX
    for p in sorted(root.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(root).as_posix()
        if rel in ALLOWED_SCOPE_EXACT or any(rel.startswith(pref) for pref in ALLOWED_SCOPE_PREFIXES):
            continue
        if ALLOWED_NEW_TOP_PDF_GLOB.match(rel):
            continue
        if phase == "B" and rel.startswith("DIFF_phaseB_") and rel.endswith(".patch"):
            continue
        # Only pre-existing top-level README/main/chapters/figures/tables should exist outside allowed dirs
        top = rel.split("/")[0]
        if top not in {".tools", "figures", "tables", "chapters", "main.tex", "preamble.tex", "cover.tex", "references.bib", "datapath_export.tex", "README.md", "DOI_CHIEU_BAN_THAO_HOI_DONG.md", "DOI_CHIEU_DATAPATH_RTL.md", "KE_HOACH_CHINH_SUA_BAO_CAO_HOI_DONG.md", "Hinh_datapath_Posit_MAC_240dpi.zip", "Ban_thao_hoi_dong_Posit_MAC_20261113_datapath.pdf", "Bao_cao_tien_do_Posit_MAC_20261114.pdf"}:
            errs.append(f"Unexpected file outside Plan 8 §2 scope: {rel}")

    return CheckResult("R8", len(errs) == 0, f"Scope & frozen SHA-256 ({len(fmap) if frozen_file.is_file() else 0} files): errors={len(errs)}", errs)


def run_checks(root: Path, phase: str) -> tuple[bool, list[CheckResult]]:
    results = [
        check_r1_build(root),
        check_r2_banned_old(root),
        check_r3_required_new(root),
        check_r4_tables(root, phase),
        check_r5_phrasing(root),
        check_r6_forbidden_phrases(root, phase),
        check_r7_ac_and_frozen_tables(root),
        check_r8_scope_and_repo_freeze(root, phase),
    ]
    all_ok = all(r.passed for r in results)
    return all_ok, results


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    ap.add_argument("--phase", choices=("A", "B"), default="A")
    args = ap.parse_args(list(argv) if argv is not None else None)

    root = args.root.resolve()
    all_ok, results = run_checks(root, args.phase)
    for r in results:
        status = "PASS" if r.passed else "FAIL"
        print(f"CHECK {r.cid} {status}: {r.summary}")
        for d in r.details:
            print(f"  {d}")
    print(f"OVERALL PHASE_{args.phase}: {'PASS' if all_ok else 'FAIL'}")
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
