#!/usr/bin/env python3
"""Unit tests (T-S1..T-S4 and TC-P5 saturation reference) for Plan 7 SAIF power scripts."""

from __future__ import annotations

import math
from pathlib import Path
import re
import subprocess
import sys

SCRIPTS_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPTS_DIR.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))


def _write_power_rpt(path: Path, *, match_pct: float = 95.0, matched: int = 1900, total: int = 2000, confidence: str = "High", dyn_mw: float = 20.0, unit_w: bool = False) -> None:
    if unit_w:
        rows = (
            f"| Total On-Chip Power (W)  | {(dyn_mw + 68.0) / 1000.0:.3f} |\n"
            f"| Dynamic (W)              | {dyn_mw / 1000.0:.3f} |\n"
            "| Device Static (W)        | 0.068 |\n"
            f"| Confidence Level         | {confidence} |\n"
            f"| Design Nets Matched      | {match_pct:.0f}% ({matched}/{total}) |\n"
            f"| Clocks | {0.2 * dyn_mw / 1000.0:.3f} | 3 | --- | --- |\n"
            f"| Slice Logic | {0.4 * dyn_mw / 1000.0:.3f} | 100 | --- | --- |\n"
            f"| Signals | {0.4 * dyn_mw / 1000.0:.3f} | 100 | --- | --- |\n"
        )
    else:
        rows = (
            f"| Total On-Chip Power (mW) | {dyn_mw + 68.4:.3f} |\n"
            f"| Dynamic (mW)             | {dyn_mw:.3f} |\n"
            "| Device Static (mW)       | 68.400 |\n"
            f"| Confidence Level         | {confidence} |\n"
            f"| Design Nets Matched      | {match_pct:.1f}% ({matched}/{total}) |\n"
        )
    path.write_text(rows, encoding="utf-8")


def _write_power_xml_mw(path: Path, *, dyn: float, static: float, clocks: float, logic: float, signals: float) -> None:
    path.write_text(
        f"""<?xml version="1.0" encoding="UTF-8" standalone="no" ?>
<RptDoc title="Power Report" version="1">
  <section title="Summary">
    <table>
      <tablerow><tablecell contents="Total On-Chip Power (mW)"/><tablecell contents="{dyn + static:.3f}"/></tablerow>
      <tablerow><tablecell contents="Dynamic (mW)"/><tablecell contents="{dyn:.3f}"/></tablerow>
      <tablerow><tablecell contents="Device Static (mW)"/><tablecell contents="{static:.3f}"/></tablerow>
      <tablerow><tablecell contents="Confidence Level"/><tablecell contents="High"/></tablerow>
      <tablerow><tablecell contents="Design Nets Matched"/><tablecell contents="95% (1900/2000)"/></tablerow>
    </table>
    <section title="On-Chip Components">
      <table>
        <tablerow><tableheader contents="On-Chip"/><tableheader contents="Power (mW)"/></tablerow>
        <tablerow><tablecell contents="Clocks"/><tablecell contents="{clocks:.3f}"/></tablerow>
        <tablerow><tablecell contents="Slice Logic"/><tablecell contents="{logic:.3f}"/></tablerow>
        <tablerow><tablecell contents="Signals"/><tablecell contents="{signals:.3f}"/></tablerow>
      </table>
    </section>
  </section>
</RptDoc>
""",
        encoding="utf-8",
    )


def _write_power_xml_w(path: Path, *, dyn: float, static: float, clocks: float, logic: float, signals: float) -> None:
    path.write_text(
        f"""<?xml version="1.0" encoding="UTF-8" standalone="no" ?>
<RptDoc title="Power Report" version="1">
  <section title="Summary">
    <table>
      <tablerow><tablecell contents="Total On-Chip Power (W)"/><tablecell contents="{dyn + static:.4f}"/></tablerow>
      <tablerow><tablecell contents="Dynamic (W)"/><tablecell contents="{dyn:.4f}"/></tablerow>
      <tablerow><tablecell contents="Device Static (W)"/><tablecell contents="{static:.4f}"/></tablerow>
    </table>
    <section title="On-Chip Components">
      <table>
        <tablerow><tableheader contents="On-Chip"/><tableheader contents="Power (W)"/></tablerow>
        <tablerow><tablecell contents="Clocks"/><tablecell contents="{clocks:.4f}"/></tablerow>
        <tablerow><tablecell contents="Slice Logic"/><tablecell contents="{logic:.4f}"/></tablerow>
        <tablerow><tablecell contents="Signals"/><tablecell contents="{signals:.4f}"/></tablerow>
      </table>
    </section>
  </section>
</RptDoc>
""",
        encoding="utf-8",
    )


def test_ts1_vector_determinism_and_domains(tmp_path: Path) -> None:
    """T-S1: Deterministic W1/W2 generation, exact cfg_n and 32-bit operand domains, CLI hex format."""
    import gen_power_vectors as mod  # noqa: E402

    w1_a = mod.gen("W1", 1000, 0x5A170001)
    w1_b = mod.gen("W1", 1000, 0x5A170001)
    assert w1_a == w1_b
    assert len(w1_a) == 1000
    for a, b, c, n in w1_a:
        assert 0 <= a < (1 << 32)
        assert 0 <= b < (1 << 32)
        assert 0 <= c < (1 << 32)
        assert n == 12

    w2 = mod.gen("W2", 1000, 0x5A170002)
    assert len(w2) == 1000
    seen_n: set[int] = set()
    for a, b, c, n in w2:
        assert 0 <= a < (1 << 32)
        assert 0 <= b < (1 << 32)
        assert 0 <= c < (1 << 32)
        assert 0 <= n <= 12
        seen_n.add(n)
    assert seen_n == set(range(13))

    hex_out = tmp_path / "W1_16.hex"
    res = subprocess.run(
        [sys.executable, str(SCRIPTS_DIR / "gen_power_vectors.py"), "--workload", "W1", "--n", "16", "--out", str(hex_out)],
        capture_output=True,
        text=True,
    )
    assert res.returncode == 0, res.stdout + res.stderr
    lines = hex_out.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 16
    line_re = re.compile(r"^[0-9a-f]{8} [0-9a-f]{8} [0-9a-f]{8} [0-9a-c]$")
    assert all(line_re.match(ln) for ln in lines)


def test_ts2_energy_nj_formula() -> None:
    """T-S2: energy_nj(p_mw, cycles, n) accurately computes mW * (cycles * 10 ns) / n / 1000."""
    import summarize_power_saif as mod  # noqa: E402

    e1 = mod.energy_nj(29.0, 24120, 20000)
    e2 = mod.energy_nj(4.0, 180350, 20000)
    e3 = mod.energy_nj(29.0, 48225, 20000)
    assert math.isclose(e1, 0.3497, abs_tol=1e-4)
    assert math.isclose(e2, 0.3607, abs_tol=1e-4)
    assert math.isclose(e3, 0.6993, abs_tol=1e-4)


def test_ts3_parse_match_pct_and_power_xml(tmp_path: Path) -> None:
    """T-S3: Parse Design Nets Matched (%) from .rpt and sub-mW fields from W-unit .xpe & mW-unit XML."""
    import summarize_power_saif as mod  # noqa: E402

    rpt_int = tmp_path / "power_saif_int.rpt"
    _write_power_rpt(rpt_int, match_pct=93.0, matched=1900, total=2043, unit_w=True)
    assert math.isclose(mod.parse_match_pct(rpt_int), 93.0, abs_tol=1e-6)

    rpt_flt = tmp_path / "power_saif_flt.rpt"
    _write_power_rpt(rpt_flt, match_pct=95.4, matched=1950, total=2043, unit_w=False)
    assert math.isclose(mod.parse_match_pct(rpt_flt), 95.4, abs_tol=1e-6)

    # Synthetic XPE / W-unit XML
    xpe_w = tmp_path / "sample_w.xpe"
    _write_power_xml_w(xpe_w, dyn=0.0123, static=0.0684, clocks=0.0021, logic=0.0052, signals=0.0050)
    pw_w = mod.parse_power_xpe(xpe_w)
    assert math.isclose(pw_w["dynamic_mw"], 12.3, abs_tol=1e-6)
    assert math.isclose(pw_w["static_mw"], 68.4, abs_tol=1e-6)
    assert math.isclose(pw_w["clocks_mw"], 2.1, abs_tol=1e-6)
    assert math.isclose(pw_w["logic_mw"], 5.2, abs_tol=1e-6)
    assert math.isclose(pw_w["signals_mw"], 5.0, abs_tol=1e-6)

    # Real Vivado 2026.1 <RptDoc> XML from N=200 debug mo4 W1 (`set_units -power mW` + normalized SAIF)
    xml_mw = tmp_path / "vivado_real_mw.xml"
    xml_mw.write_text(REAL_VIVADO_SAIF_XML_MW, encoding="utf-8")
    pw_mw = mod.parse_power_xpe(xml_mw)
    assert math.isclose(pw_mw["dynamic_mw"], 24.486, abs_tol=1e-6)
    assert math.isclose(pw_mw["static_mw"], 68.452, abs_tol=1e-6)
    assert math.isclose(pw_mw["clocks_mw"], 6.333, abs_tol=1e-6)
    assert math.isclose(pw_mw["logic_mw"], 8.529, abs_tol=1e-6)
    assert math.isclose(pw_mw["signals_mw"], 9.718, abs_tol=1e-6)


# Verbatim Vivado 2026.1 <RptDoc> XML captured from results/power_saif_20261121/debug/mo4/power_saif_W1.xml
REAL_VIVADO_SAIF_XML_MW = r'''<?xml version="1.0" encoding="UTF-8" standalone="no" ?>
<RptDoc cmdline="" designname="" designstate="" partname="" speedfile="" title="Power Report" version="1">

  <section class="" title="Summary">
    <table class="" style="2" title="" useFootnoteNumbers="0">
      <footnote text="Specify Design Power Budget using, set_operating_conditions -design_power_budget &lt;value in Watts>"/>
      <tablerow class="" suppressoutput="0" wordwrap="0">
        <tablecell class="" contents="Total On-Chip Power (mW)" halign="0" type="string"/>
        <tablecell class="" contents="92.938" halign="0" type="string"/>
      </tablerow>
      <tablerow class="" suppressoutput="0" wordwrap="0">
        <tablecell class="" contents="Design Power Budget (mW)" halign="0" type="string"/>
        <tablecell class="" contents="Unspecified*" halign="0" type="string"/>
      </tablerow>
      <tablerow class="" suppressoutput="0" wordwrap="0">
        <tablecell class="" contents="Power Budget Margin (mW)" halign="0" type="string"/>
        <tablecell class="" contents="NA" halign="0" type="string"/>
      </tablerow>
      <tablerow class="" suppressoutput="0" wordwrap="0">
        <tablecell class="" contents="Dynamic (mW)" halign="0" type="string"/>
        <tablecell class="" contents="24.486" halign="0" type="string"/>
      </tablerow>
      <tablerow class="" suppressoutput="0" wordwrap="0">
        <tablecell class="" contents="Device Static (mW)" halign="0" type="string"/>
        <tablecell class="" contents="68.452" halign="0" type="string"/>
      </tablerow>
      <tablerow class="" suppressoutput="0" wordwrap="0">
        <tablecell class="" contents="Effective TJA (C/W)" halign="0" type="string"/>
        <tablecell class="" contents="5.0" halign="0" type="string"/>
      </tablerow>
      <tablerow class="" suppressoutput="0" wordwrap="0">
        <tablecell class="" contents="Max Ambient (C)" halign="0" type="string"/>
        <tablecell class="" contents="84.5" halign="0" type="string"/>
      </tablerow>
      <tablerow class="" suppressoutput="0" wordwrap="0">
        <tablecell class="" contents="Junction Temperature (C)" halign="0" type="string"/>
        <tablecell class="" contents="25.5" halign="0" type="string"/>
      </tablerow>
      <tablerow class="" suppressoutput="0" wordwrap="0">
        <tablecell class="" contents="Confidence Level" halign="0" type="string"/>
        <tablecell class="" contents="High" halign="0" type="string"/>
      </tablerow>
      <tablerow class="" suppressoutput="0" wordwrap="0">
        <tablecell class="" contents="Setting File" halign="0" type="string"/>
        <tablecell class="" contents="---" halign="0" type="string"/>
      </tablerow>
      <tablerow class="" suppressoutput="0" wordwrap="0">
        <tablecell class="" contents="Simulation Activity File" halign="0" type="string"/>
        <tablecell class="" contents="W1.saif" halign="0" type="string"/>
      </tablerow>
      <tablerow class="" suppressoutput="0" wordwrap="0">
        <tablecell class="" contents="Design Nets Matched" halign="0" type="string"/>
        <tablecell class="" contents="100%   (4104/4104)" halign="0" type="string"/>
      </tablerow>
    </table>
    <section class="" title="On-Chip Components">
      <table class="" style="2" title="" useFootnoteNumbers="0">
        <tablerow class="" suppressoutput="0" wordwrap="0">
          <tableheader class="" contents="On-Chip" halign="1" width="-1"/>
          <tableheader class="" contents="Power (mW)" halign="1" width="-1"/>
          <tableheader class="" contents="Used" halign="1" width="-1"/>
          <tableheader class="" contents="Available" halign="1" width="-1"/>
          <tableheader class="" contents="Utilization (%)" halign="1" width="-1"/>
        </tablerow>
        <tablerow class="" suppressoutput="0" wordwrap="0">
          <tablecell class="" contents="Clocks" halign="0" type="string"/>
          <tablecell class="" contents="    6.333" halign="0" type="string"/>
          <tablecell class="" contents="       3" halign="0" type="string"/>
          <tablecell class="" contents="      ---" halign="0" type="string"/>
          <tablecell class="" contents="            ---" halign="0" type="string"/>
        </tablerow>
        <tablerow class="" suppressoutput="0" wordwrap="0">
          <tablecell class="" contents="Slice Logic" halign="0" type="string"/>
          <tablecell class="" contents="    8.529" halign="0" type="string"/>
          <tablecell class="" contents="    3724" halign="0" type="string"/>
          <tablecell class="" contents="      ---" halign="0" type="string"/>
          <tablecell class="" contents="            ---" halign="0" type="string"/>
        </tablerow>
        <tablerow class="" suppressoutput="0" wordwrap="0">
          <tablecell class="" contents="  LUT as Logic" halign="0" type="string"/>
          <tablecell class="" contents="    7.648" halign="0" type="string"/>
          <tablecell class="" contents="    1660" halign="0" type="string"/>
          <tablecell class="" contents="    20800" halign="0" type="string"/>
          <tablecell class="" contents="           7.98" halign="0" type="string"/>
        </tablerow>
        <tablerow class="" suppressoutput="0" wordwrap="0">
          <tablecell class="" contents="  Register" halign="0" type="string"/>
          <tablecell class="" contents="    0.547" halign="0" type="string"/>
          <tablecell class="" contents="    1648" halign="0" type="string"/>
          <tablecell class="" contents="    41600" halign="0" type="string"/>
          <tablecell class="" contents="           3.96" halign="0" type="string"/>
        </tablerow>
        <tablerow class="" suppressoutput="0" wordwrap="0">
          <tablecell class="" contents="  CARRY4" halign="0" type="string"/>
          <tablecell class="" contents="    0.329" halign="0" type="string"/>
          <tablecell class="" contents="      88" halign="0" type="string"/>
          <tablecell class="" contents="     8150" halign="0" type="string"/>
          <tablecell class="" contents="           1.08" halign="0" type="string"/>
        </tablerow>
        <tablerow class="" suppressoutput="0" wordwrap="0">
          <tablecell class="" contents="  F7/F8 Muxes" halign="0" type="string"/>
          <tablecell class="" contents="    0.004" halign="0" type="string"/>
          <tablecell class="" contents="       7" halign="0" type="string"/>
          <tablecell class="" contents="    32600" halign="0" type="string"/>
          <tablecell class="" contents="           0.02" halign="0" type="string"/>
        </tablerow>
        <tablerow class="" suppressoutput="0" wordwrap="0">
          <tablecell class="" contents="  Others" halign="0" type="string"/>
          <tablecell class="" contents="    0.000" halign="0" type="string"/>
          <tablecell class="" contents="      28" halign="0" type="string"/>
          <tablecell class="" contents="      ---" halign="0" type="string"/>
          <tablecell class="" contents="            ---" halign="0" type="string"/>
        </tablerow>
        <tablerow class="" suppressoutput="0" wordwrap="0">
          <tablecell class="" contents="Signals" halign="0" type="string"/>
          <tablecell class="" contents="    9.718" halign="0" type="string"/>
          <tablecell class="" contents="    2716" halign="0" type="string"/>
          <tablecell class="" contents="      ---" halign="0" type="string"/>
          <tablecell class="" contents="            ---" halign="0" type="string"/>
        </tablerow>
        <tablerow class="" suppressoutput="0" wordwrap="0">
          <tablecell class="" contents="Static Power" halign="0" type="string"/>
          <tablecell class="" contents="   68.452" halign="0" type="string"/>
          <tablecell class="" contents="" halign="0" type="string"/>
          <tablecell class="" contents="" halign="0" type="string"/>
          <tablecell class="" contents="" halign="0" type="string"/>
        </tablerow>
        <tablerow class="" suppressoutput="0" wordwrap="0">
          <tablecell class="" contents="Total" halign="0" type="string"/>
          <tablecell class="" contents="   93.031" halign="0" type="string"/>
          <tablecell class="" contents="" halign="0" type="string"/>
          <tablecell class="" contents="" halign="0" type="string"/>
          <tablecell class="" contents="" halign="0" type="string"/>
        </tablerow>
      </table>
    </section>
    <section class="" title="Power Supply Summary">
      <table class="" style="2" title="" useFootnoteNumbers="0">
        <tablerow class="" suppressoutput="0" wordwrap="0">
          <tableheader class="" contents="Source" halign="1" width="-1"/>
          <tableheader class="" contents="Voltage (V)" halign="1" width="-1"/>
          <tableheader class="" contents="Total (A)" halign="1" width="-1"/>
          <tableheader class="" contents="Dynamic (A)" halign="1" width="-1"/>
          <tableheader class="" contents="Static (A)" halign="1" width="-1"/>
          <tableheader class="" contents="Powerup (A)" halign="1" width="-1"/>
          <tableheader class="" contents="Budget (A)" halign="1" width="-1"/>
          <tableheader class="" contents="Margin (A)" halign="1" width="-1"/>
        </tablerow>
        <tablerow class="" suppressoutput="0" wordwrap="0">
          <tablecell class="" contents="Vccint" halign="0" type="string"/>
          <tablecell class="" contents="1.000000" decimalplaces="3" halign="0" type="double"/>
          <tablecell class="" contents="0.034064" decimalplaces="3" halign="0" type="double"/>
          <tablecell class="" contents="0.024486" decimalplaces="3" halign="0" type="double"/>
          <tablecell class="" contents="0.009578" decimalplaces="3" halign="0" type="double"/>
          <tablecell class="" contents="      NA" halign="0" type="string"/>
          <tablecell class="" contents="Unspecified" halign="0" type="string"/>
          <tablecell class="" contents="NA" halign="0" type="string"/>
        </tablerow>
        <tablerow class="" suppressoutput="0" wordwrap="0">
          <tablecell class="" contents="Vccaux" halign="0" type="string"/>
          <tablecell class="" contents="1.800000" decimalplaces="3" halign="0" type="double"/>
          <tablecell class="" contents="0.012618" decimalplaces="3" halign="0" type="double"/>
          <tablecell class="" contents="0.000000" decimalplaces="3" halign="0" type="double"/>
          <tablecell class="" contents="0.012618" decimalplaces="3" halign="0" type="double"/>
          <tablecell class="" contents="      NA" halign="0" type="string"/>
          <tablecell class="" contents="Unspecified" halign="0" type="string"/>
          <tablecell class="" contents="NA" halign="0" type="string"/>
        </tablerow>
        <tablerow class="" suppressoutput="0" wordwrap="0">
          <tablecell class="" contents="Vcco33" halign="0" type="string"/>
          <tablecell class="" contents="3.300000" decimalplaces="3" halign="0" type="double"/>
          <tablecell class="" contents="0.000000" decimalplaces="3" halign="0" type="double"/>
          <tablecell class="" contents="0.000000" decimalplaces="3" halign="0" type="double"/>
          <tablecell class="" contents="0.000000" decimalplaces="3" halign="0" type="double"/>
          <tablecell class="" contents="      NA" halign="0" type="string"/>
          <tablecell class="" contents="Unspecified" halign="0" type="string"/>
          <tablecell class="" contents="NA" halign="0" type="string"/>
        </tablerow>
        <tablerow class="" suppressoutput="0" wordwrap="0">
          <tablecell class="" contents="Vcco25" halign="0" type="string"/>
          <tablecell class="" contents="2.500000" decimalplaces="3" halign="0" type="double"/>
          <tablecell class="" contents="0.000000" decimalplaces="3" halign="0" type="double"/>
          <tablecell class="" contents="0.000000" decimalplaces="3" halign="0" type="double"/>
          <tablecell class="" contents="0.000000" decimalplaces="3" halign="0" type="double"/>
          <tablecell class="" contents="      NA" halign="0" type="string"/>
          <tablecell class="" contents="Unspecified" halign="0" type="string"/>
          <tablecell class="" contents="NA" halign="0" type="string"/>
        </tablerow>
        <tablerow class="" suppressoutput="0" wordwrap="0">
          <tablecell class="" contents="Vcco18" halign="0" type="string"/>
          <tablecell class="" contents="1.800000" decimalplaces="3" halign="0" type="double"/>
          <tablecell class="" contents="0.000000" decimalplaces="3" halign="0" type="double"/>
          <tablecell class="" contents="0.000000" decimalplaces="3" halign="0" type="double"/>
          <tablecell class="" contents="0.000000" decimalplaces="3" halign="0" type="double"/>
          <tablecell class="" contents="      NA" halign="0" type="string"/>
          <tablecell class="" contents="Unspecified" halign="0" type="string"/>
          <tablecell class="" contents="NA" halign="0" type="string"/>
        </tablerow>
        <tablerow class="" suppressoutput="0" wordwrap="0">
          <tablecell class="" contents="Vcco15" halign="0" type="string"/>
          <tablecell class="" contents="1.500000" decimalplaces="3" halign="0" type="double"/>
          <tablecell class="" contents="0.000000" decimalplaces="3" halign="0" type="double"/>
          <tablecell class="" contents="0.000000" decimalplaces="3" halign="0" type="double"/>
          <tablecell class="" contents="0.000000" decimalplaces="3" halign="0" type="double"/>
          <tablecell class="" contents="      NA" halign="0" type="string"/>
          <tablecell class="" contents="Unspecified" halign="0" type="string"/>
          <tablecell class="" contents="NA" halign="0" type="string"/>
        </tablerow>
        <tablerow class="" suppressoutput="0" wordwrap="0">
          <tablecell class="" contents="Vcco135" halign="0" type="string"/>
          <tablecell class="" contents="1.350000" decimalplaces="3" halign="0" type="double"/>
          <tablecell class="" contents="0.000000" decimalplaces="3" halign="0" type="double"/>
          <tablecell class="" contents="0.000000" decimalplaces="3" halign="0" type="double"/>
          <tablecell class="" contents="0.000000" decimalplaces="3" halign="0" type="double"/>
          <tablecell class="" contents="      NA" halign="0" type="string"/>
          <tablecell class="" contents="Unspecified" halign="0" type="string"/>
          <tablecell class="" contents="NA" halign="0" type="string"/>
        </tablerow>
        <tablerow class="" suppressoutput="0" wordwrap="0">
          <tablecell class="" contents="Vcco12" halign="0" type="string"/>
          <tablecell class="" contents="1.200000" decimalplaces="3" halign="0" type="double"/>
          <tablecell class="" contents="0.000000" decimalplaces="3" halign="0" type="double"/>
          <tablecell class="" contents="0.000000" decimalplaces="3" halign="0" type="double"/>
          <tablecell class="" contents="0.000000" decimalplaces="3" halign="0" type="double"/>
          <tablecell class="" contents="      NA" halign="0" type="string"/>
          <tablecell class="" contents="Unspecified" halign="0" type="string"/>
          <tablecell class="" contents="NA" halign="0" type="string"/>
        </tablerow>
        <tablerow class="" suppressoutput="0" wordwrap="0">
          <tablecell class="" contents="Vccaux_io" halign="0" type="string"/>
          <tablecell class="" contents="1.800000" decimalplaces="3" halign="0" type="double"/>
          <tablecell class="" contents="0.000000" decimalplaces="3" halign="0" type="double"/>
          <tablecell class="" contents="0.000000" decimalplaces="3" halign="0" type="double"/>
          <tablecell class="" contents="0.000000" decimalplaces="3" halign="0" type="double"/>
          <tablecell class="" contents="      NA" halign="0" type="string"/>
          <tablecell class="" contents="Unspecified" halign="0" type="string"/>
          <tablecell class="" contents="NA" halign="0" type="string"/>
        </tablerow>
        <tablerow class="" suppressoutput="0" wordwrap="0">
          <tablecell class="" contents="Vccbram" halign="0" type="string"/>
          <tablecell class="" contents="1.000000" decimalplaces="3" halign="0" type="double"/>
          <tablecell class="" contents="0.000162" decimalplaces="3" halign="0" type="double"/>
          <tablecell class="" contents="0.000000" decimalplaces="3" halign="0" type="double"/>
          <tablecell class="" contents="0.000162" decimalplaces="3" halign="0" type="double"/>
          <tablecell class="" contents="      NA" halign="0" type="string"/>
          <tablecell class="" contents="Unspecified" halign="0" type="string"/>
          <tablecell class="" contents="NA" halign="0" type="string"/>
        </tablerow>
        <tablerow class="" suppressoutput="0" wordwrap="0">
          <tablecell class="" contents="MGTAVcc" halign="0" type="string"/>
          <tablecell class="" contents="1.000000" decimalplaces="3" halign="0" type="double"/>
          <tablecell class="" contents="0.000000" decimalplaces="3" halign="0" type="double"/>
          <tablecell class="" contents="0.000000" decimalplaces="3" halign="0" type="double"/>
          <tablecell class="" contents="0.000000" decimalplaces="3" halign="0" type="double"/>
          <tablecell class="" contents="      NA" halign="0" type="string"/>
          <tablecell class="" contents="Unspecified" halign="0" type="string"/>
          <tablecell class="" contents="NA" halign="0" type="string"/>
        </tablerow>
        <tablerow class="" suppressoutput="0" wordwrap="0">
          <tablecell class="" contents="MGTAVtt" halign="0" type="string"/>
          <tablecell class="" contents="1.200000" decimalplaces="3" halign="0" type="double"/>
          <tablecell class="" contents="0.000000" decimalplaces="3" halign="0" type="double"/>
          <tablecell class="" contents="0.000000" decimalplaces="3" halign="0" type="double"/>
          <tablecell class="" contents="0.000000" decimalplaces="3" halign="0" type="double"/>
          <tablecell class="" contents="      NA" halign="0" type="string"/>
          <tablecell class="" contents="Unspecified" halign="0" type="string"/>
          <tablecell class="" contents="NA" halign="0" type="string"/>
        </tablerow>
        <tablerow class="" suppressoutput="0" wordwrap="0">
          <tablecell class="" contents="Vccadc" halign="0" type="string"/>
          <tablecell class="" contents="1.800000" decimalplaces="3" halign="0" type="double"/>
          <tablecell class="" contents="0.020000" decimalplaces="3" halign="0" type="double"/>
          <tablecell class="" contents="0.000000" decimalplaces="3" halign="0" type="double"/>
          <tablecell class="" contents="0.020000" decimalplaces="3" halign="0" type="double"/>
          <tablecell class="" contents="      NA" halign="0" type="string"/>
          <tablecell class="" contents="Unspecified" halign="0" type="string"/>
          <tablecell class="" contents="NA" halign="0" type="string"/>
        </tablerow>
      </table>
    </section>
    <section class="" title="Confidence Level">
      <table class="" style="2" title="" useFootnoteNumbers="0">
        <tablerow class="" suppressoutput="0" wordwrap="0">
          <tableheader class="" contents="User Input Data" halign="1" width="-1"/>
          <tableheader class="" contents="Confidence" halign="1" width="-1"/>
          <tableheader class="" contents="Details" halign="1" width="-1"/>
          <tableheader class="" contents="Action" halign="1" width="-1"/>
        </tablerow>
        <tablerow class="" suppressoutput="0" wordwrap="0">
          <tablecell class="" contents="Design implementation state" halign="0" type="string"/>
          <tablecell class="" contents="High" halign="0" type="string"/>
          <tablecell class="" contents="Design is routed" halign="0" type="string"/>
          <tablecell class="" contents="" halign="0" type="string"/>
        </tablerow>
        <tablerow class="" suppressoutput="0" wordwrap="0">
          <tablecell class="" contents="Clock nodes activity" halign="0" type="string"/>
          <tablecell class="" contents="High" halign="0" type="string"/>
          <tablecell class="" contents="User specified more than 95% of clocks" halign="0" type="string"/>
          <tablecell class="" contents="" halign="0" type="string"/>
        </tablerow>
        <tablerow class="" suppressoutput="0" wordwrap="0">
          <tablecell class="" contents="I/O nodes activity" halign="0" type="string"/>
          <tablecell class="" contents="High" halign="0" type="string"/>
          <tablecell class="" contents="User specified more than 95% of inputs" halign="0" type="string"/>
          <tablecell class="" contents="" halign="0" type="string"/>
        </tablerow>
        <tablerow class="" suppressoutput="0" wordwrap="0">
          <tablecell class="" contents="Internal nodes activity" halign="0" type="string"/>
          <tablecell class="" contents="High" halign="0" type="string"/>
          <tablecell class="" contents="User specified more than 25% of internal nodes" halign="0" type="string"/>
          <tablecell class="" contents="" halign="0" type="string"/>
        </tablerow>
        <tablerow class="" suppressoutput="0" wordwrap="0">
          <tablecell class="" contents="Device models" halign="0" type="string"/>
          <tablecell class="" contents="High" halign="0" type="string"/>
          <tablecell class="" contents="Device models are Production" halign="0" type="string"/>
          <tablecell class="" contents="" halign="0" type="string"/>
        </tablerow>
        <tablerow class="" suppressoutput="0" wordwrap="0">
          <tablecell class="" contents="" halign="0" type="string"/>
          <tablecell class="" contents="" halign="0" type="string"/>
          <tablecell class="" contents="" halign="0" type="string"/>
          <tablecell class="" contents="" halign="0" type="string"/>
        </tablerow>
        <tablerow class="" suppressoutput="0" wordwrap="0">
          <tablecell class="" contents="Overall confidence level" halign="0" type="string"/>
          <tablecell class="" contents="High" halign="0" type="string"/>
          <tablecell class="" contents="" halign="0" type="string"/>
          <tablecell class="" contents="" halign="0" type="string"/>
        </tablerow>
      </table>
    </section>
  </section>

  <section class="" title="Settings">
    <section class="" title="Environment">
      <table class="" style="2" title="" useFootnoteNumbers="0">
        <tablerow class="" suppressoutput="0" wordwrap="0">
          <tablecell class="" contents="Ambient Temp (C)" halign="0" type="string"/>
          <tablecell class="" contents="25.0" halign="0" type="string"/>
        </tablerow>
        <tablerow class="" suppressoutput="0" wordwrap="0">
          <tablecell class="" contents="ThetaJA (C/W)" halign="0" type="string"/>
          <tablecell class="" contents="5.0" halign="0" type="string"/>
        </tablerow>
        <tablerow class="" suppressoutput="0" wordwrap="0">
          <tablecell class="" contents="Airflow (LFM)" halign="0" type="string"/>
          <tablecell class="" contents="250" halign="0" type="string"/>
        </tablerow>
        <tablerow class="" suppressoutput="0" wordwrap="0">
          <tablecell class="" contents="Heat Sink" halign="0" type="string"/>
          <tablecell class="" contents="medium (Medium Profile)" halign="0" type="string"/>
        </tablerow>
        <tablerow class="" suppressoutput="0" wordwrap="0">
          <tablecell class="" contents="ThetaSA (C/W)" halign="0" type="string"/>
          <tablecell class="" contents="4.6" halign="0" type="string"/>
        </tablerow>
        <tablerow class="" suppressoutput="0" wordwrap="0">
          <tablecell class="" contents="Board Selection" halign="0" type="string"/>
          <tablecell class="" contents="medium (10&quot;x10&quot;)" halign="0" type="string"/>
        </tablerow>
        <tablerow class="" suppressoutput="0" wordwrap="0">
          <tablecell class="" contents="# of Board Layers" halign="0" type="string"/>
          <tablecell class="" contents="12to15 (12 to 15 Layers)" halign="0" type="string"/>
        </tablerow>
        <tablerow class="" suppressoutput="0" wordwrap="0">
          <tablecell class="" contents="Board Temperature (C)" halign="0" type="string"/>
          <tablecell class="" contents="25.0" halign="0" type="string"/>
        </tablerow>
      </table>
    </section>
    <section class="" title="Clock Constraints">
      <table class="" style="2" title="" useFootnoteNumbers="0">
        <tablerow class="" suppressoutput="0" wordwrap="0">
          <tableheader class="" contents="Clock" halign="1" width="-1"/>
          <tableheader class="" contents="Domain" halign="1" width="-1"/>
          <tableheader class="" contents="Constraint (ns)" halign="1" width="-1"/>
        </tablerow>
        <tablerow class="" suppressoutput="0" wordwrap="0">
          <tablecell class="" contents="clk" halign="0" type="string"/>
          <tablecell class="" contents="clk" halign="0" type="string"/>
          <tablecell class="" contents="           10.0" halign="0" type="string"/>
        </tablerow>
      </table>
    </section>
  </section>

  <section class="" title="Detailed Reports">
    <section class="" title="By Hierarchy">
      <table class="" style="2" title="" useFootnoteNumbers="0">
        <tablerow class="" suppressoutput="0" wordwrap="0">
          <tableheader class="" contents="Name" halign="1" width="-1"/>
          <tableheader class="" contents="Power (mW)" halign="1" width="-1"/>
        </tablerow>
        <tablerow class="" suppressoutput="0" wordwrap="0">
          <tablecell class="" contents="mac_f_mo_ppa_top" halign="0" type="string"/>
          <tablecell class="" contents="   24.579" halign="0" type="string"/>
        </tablerow>
        <tablerow class="" suppressoutput="0" wordwrap="0">
          <tablecell class="" contents="  u_dut" halign="0" type="string"/>
          <tablecell class="" contents="   24.579" halign="0" type="string"/>
        </tablerow>
        <tablerow class="" suppressoutput="0" wordwrap="0">
          <tablecell class="" contents="    u_wrapper" halign="0" type="string"/>
          <tablecell class="" contents="   24.579" halign="0" type="string"/>
        </tablerow>
        <tablerow class="" suppressoutput="0" wordwrap="0">
          <tablecell class="" contents="      g_lane[0].u_core" halign="0" type="string"/>
          <tablecell class="" contents="    1.613" halign="0" type="string"/>
        </tablerow>
        <tablerow class="" suppressoutput="0" wordwrap="0">
          <tablecell class="" contents="      g_lane[1].u_core" halign="0" type="string"/>
          <tablecell class="" contents="    2.262" halign="0" type="string"/>
        </tablerow>
        <tablerow class="" suppressoutput="0" wordwrap="0">
          <tablecell class="" contents="      g_lane[2].u_core" halign="0" type="string"/>
          <tablecell class="" contents="    1.569" halign="0" type="string"/>
        </tablerow>
        <tablerow class="" suppressoutput="0" wordwrap="0">
          <tablecell class="" contents="      g_lane[3].u_core" halign="0" type="string"/>
          <tablecell class="" contents="    1.735" halign="0" type="string"/>
        </tablerow>
        <tablerow class="" suppressoutput="0" wordwrap="0">
          <tablecell class="" contents="      u_a" halign="0" type="string"/>
          <tablecell class="" contents="    1.785" halign="0" type="string"/>
        </tablerow>
        <tablerow class="" suppressoutput="0" wordwrap="0">
          <tablecell class="" contents="      u_add" halign="0" type="string"/>
          <tablecell class="" contents="    7.427" halign="0" type="string"/>
        </tablerow>
        <tablerow class="" suppressoutput="0" wordwrap="0">
          <tablecell class="" contents="      u_b" halign="0" type="string"/>
          <tablecell class="" contents="    1.806" halign="0" type="string"/>
        </tablerow>
        <tablerow class="" suppressoutput="0" wordwrap="0">
          <tablecell class="" contents="      u_c" halign="0" type="string"/>
          <tablecell class="" contents="    1.613" halign="0" type="string"/>
        </tablerow>
        <tablerow class="" suppressoutput="0" wordwrap="0">
          <tablecell class="" contents="      u_pack" halign="0" type="string"/>
          <tablecell class="" contents="    1.324" halign="0" type="string"/>
        </tablerow>
      </table>
    </section>
  </section>

</RptDoc>
'''


def test_ts4_missing_data_fails_summary(tmp_path: Path) -> None:
    """T-S4: Missing mo2/power_saif_W2.xml/.xpe must abort summarize_power_saif.py with nonzero exit."""
    out_dir = tmp_path / "power_saif_out"
    plan6_dir = tmp_path / "plan6_ref"
    old_rpt = tmp_path / "mac_f_power.rpt"
    _write_power_rpt(old_rpt, dyn_mw=4.0, confidence="Medium", unit_w=True)

    # Synthetic P0 checkpoint directory + summary.csv
    p0_dir = out_dir / "f_10p000_A_Default_Default_po0"
    p0_dir.mkdir(parents=True)
    (out_dir / "summary.csv").write_text(
        "variant,period_ns,io_mode,place_dir,route_dir,physopt,lut,ff,dsp,bram,wns_all,whs_all,wns_r2r,whs_r2r,r2r_levels,r2r_datapath_ns,r2r_start,r2r_end,unrouted_nets,drc_errors,runtime_s,pass_r2r\n"
        "f,10.000,A,Default,Default,0,1221,781,0,0,2.247,0.030,3.524,0.030,8,6.200,s/C,e/D,0,0,100.0,true\n",
        encoding="utf-8",
    )

    cyc_map = {
        ("f", "W1"): 360700, ("f", "W2"): 337480,
        ("mo1", "W1"): 180700, ("mo1", "W2"): 157480,
        ("mo2", "W1"): 92540, ("mo2", "W2"): 82600,
        ("mo4", "W1"): 48220, ("mo4", "W2"): 44320,
    }
    lanes_map = {"mo1": 1, "mo2": 2, "mo4": 4}

    for v in ("f", "mo1", "mo2", "mo4"):
        vdir = out_dir / v
        vdir.mkdir(parents=True)
        _write_power_rpt(vdir / "power_vectorless.rpt", dyn_mw=15.0, confidence="Medium")
        _write_power_xml_mw(vdir / "power_vectorless.xml", dyn=15.0, static=68.4, clocks=3.0, logic=6.0, signals=6.0)
        if v in lanes_map:
            (vdir / "mul_core_instances.txt").write_text(
                "".join(f"u_dut/u_wrapper/g_lane[{i}].u_core|REF_NAME=mul_iter_core_mo|ORIG_REF_NAME=\n" for i in range(lanes_map[v])),
                encoding="utf-8",
            )
            p6_v = plan6_dir / f"{v}_10p000_A_Default_Default_po0"
            p6_v.mkdir(parents=True)
            _write_power_rpt(p6_v / "power_100mhz.rpt", dyn_mw=20.0, confidence="Medium", unit_w=True)
        for w in ("W1", "W2"):
            _write_power_rpt(vdir / f"power_saif_{w}.rpt", match_pct=96.0, dyn_mw=18.0)
            _write_power_xml_mw(vdir / f"power_saif_{w}.xml", dyn=18.0, static=68.4, clocks=4.0, logic=7.0, signals=7.0)
            (vdir / f"out_{w}.txt").write_text("00000001 00\n" * 20000, encoding="utf-8")
            (vdir / f"xsim_{w}.log").write_text(
                f"POWER_TB variant={v} workload={w} n_in=20000 n_out=20000 window_cycles={cyc_map[(v, w)]}\n",
                encoding="utf-8",
            )

    # Remove mo2 power_saif_W2.xml so summarize_power_saif.py must fail naming mo2 & power_saif_W2
    (out_dir / "mo2" / "power_saif_W2.xml").unlink()
    res = subprocess.run(
        [
            sys.executable,
            str(SCRIPTS_DIR / "summarize_power_saif.py"),
            "--out-dir", str(out_dir),
            "--plan6-dir", str(plan6_dir),
            "--old-macf-rpt", str(old_rpt),
        ],
        capture_output=True,
        text=True,
    )
    assert res.returncode != 0
    combined = res.stdout + res.stderr
    assert "mo2" in combined
    assert "power_saif_W2" in combined


def test_tcp5_reference_cycles_per_tx() -> None:
    """Verify corrected Plan 6 Verilator cycles/tx references (cycles / 100,000) and +-10% saturation gate."""
    import summarize_power_saif as mod  # noqa: E402

    expected = {
        ("f", "W1"): 18.035,
        ("mo1", "W1"): 9.035,
        ("mo2", "W1"): 4.627,
        ("mo4", "W1"): 2.411,
        ("f", "W2"): 16.874,
        ("mo1", "W2"): 7.874,
        ("mo2", "W2"): 4.130,
        ("mo4", "W2"): 2.216,
    }
    for key, val in expected.items():
        assert math.isclose(mod.VERILATOR_CYCLES_PER_TX[key], val, abs_tol=1e-3), (key, mod.VERILATOR_CYCLES_PER_TX[key], val)

    ok_hi, _ = mod.check_tcp5_saturation(2.411 * 1.09, 2.411)
    assert ok_hi is True
    bad_hi, _ = mod.check_tcp5_saturation(2.411 * 1.11, 2.411)
    assert bad_hi is False
    ok_lo, _ = mod.check_tcp5_saturation(2.411 * 0.91, 2.411)
    assert ok_lo is True
    bad_lo, _ = mod.check_tcp5_saturation(2.411 * 0.89, 2.411)
    assert bad_lo is False


def test_tcp1_saif_quality_gate() -> None:
    """TC-P1: match 89.9% fails, 90.0% passes, Confidence Low fails."""
    import summarize_power_saif as mod  # noqa: E402

    ok_899, _ = mod.check_tcp1_saif_quality(89.9, "High")
    assert ok_899 is False

    ok_900, _ = mod.check_tcp1_saif_quality(90.0, "High")
    assert ok_900 is True

    ok_med, _ = mod.check_tcp1_saif_quality(90.0, "Medium")
    assert ok_med is True

    ok_low, _ = mod.check_tcp1_saif_quality(98.0, "Low")
    assert ok_low is False


def test_tcp2_sim_output_validation(tmp_path: Path) -> None:
    """TC-P2: reject X/Z in outputs, line count != expected_n, or POWER_TB_TIMEOUT."""
    import summarize_power_saif as mod  # noqa: E402

    valid_log = tmp_path / "xsim_ok.log"
    valid_log.write_text("POWER_TB variant=mo4 workload=W1 n_in=20 n_out=20 window_cycles=50\n", encoding="utf-8")
    valid_out = tmp_path / "out_ok.txt"
    valid_out.write_text("00000001 00\n" * 20, encoding="utf-8")
    ok, _ = mod.check_tcp2_sim_output(valid_out, valid_log, expected_n=20)
    assert ok is True

    bad_x = tmp_path / "out_x.txt"
    bad_x.write_text(("00000001 00\n" * 19) + "0000x001 00\n", encoding="utf-8")
    ok_x, _ = mod.check_tcp2_sim_output(bad_x, valid_log, expected_n=20)
    assert ok_x is False

    bad_z = tmp_path / "out_z.txt"
    bad_z.write_text(("00000001 00\n" * 19) + "00000001 0z\n", encoding="utf-8")
    ok_z, _ = mod.check_tcp2_sim_output(bad_z, valid_log, expected_n=20)
    assert ok_z is False

    bad_cnt = tmp_path / "out_short.txt"
    bad_cnt.write_text("00000001 00\n" * 19, encoding="utf-8")
    ok_cnt, _ = mod.check_tcp2_sim_output(bad_cnt, valid_log, expected_n=20)
    assert ok_cnt is False

    # Also test 20000 expectation with 19999 lines
    ok_20k, _ = mod.check_tcp2_sim_output(bad_cnt, valid_log, expected_n=20000)
    assert ok_20k is False

    to_log = tmp_path / "xsim_to.log"
    to_log.write_text("POWER_TB_TIMEOUT variant=mo4 workload=W1 n_in=10 n_out=0 window_cycles=9000\n", encoding="utf-8")
    ok_to, _ = mod.check_tcp2_sim_output(valid_out, to_log, expected_n=20)
    assert ok_to is False


def test_tcp3_outputs_identical_detects_core_mismatch(tmp_path: Path) -> None:
    """TC-P3: identical out files pass; mo2 differing from f on 1 line fails naming mo2."""
    import summarize_power_saif as mod  # noqa: E402

    base = ["00000001 00\n" for _ in range(10)]
    paths: dict[str, Path] = {}
    for v in ("f", "mo1", "mo2", "mo4"):
        p = tmp_path / f"{v}_out.txt"
        p.write_text("".join(base), encoding="utf-8")
        paths[v] = p

    ok_eq, _ = mod.check_tcp3_outputs_identical(paths)
    assert ok_eq is True

    mod_lines = list(base)
    mod_lines[4] = "00000002 00\n"
    paths["mo2"].write_text("".join(mod_lines), encoding="utf-8")
    ok_diff, msg = mod.check_tcp3_outputs_identical(paths)
    assert ok_diff is False
    assert "mo2" in msg

