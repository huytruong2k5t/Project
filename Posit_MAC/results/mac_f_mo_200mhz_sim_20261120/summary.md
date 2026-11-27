# Verification Summary — `posit_mac_f_mo` (mac_f_mo_200mhz_sim_20261120)

## Test Results (`T1..T10` × `LANES ∈ {1, 2, 4}`)

```text
RESULT test=T1 lanes=1 accepted=0 completed=0 mismatches=0 PASS
RESULT test=T1 lanes=2 accepted=0 completed=0 mismatches=0 PASS
RESULT test=T1 lanes=4 accepted=0 completed=0 mismatches=0 PASS
RESULT test=T10 lanes=1 accepted=1024 completed=1024 mismatches=0 PASS
RESULT test=T10 lanes=2 accepted=1024 completed=1024 mismatches=0 PASS
RESULT test=T10 lanes=4 accepted=1024 completed=1024 mismatches=0 PASS
RESULT test=T2 lanes=1 accepted=1000000 completed=1000000 mismatches=0 PASS
RESULT test=T2 lanes=2 accepted=1000000 completed=1000000 mismatches=0 PASS
RESULT test=T2 lanes=4 accepted=1000000 completed=1000000 mismatches=0 PASS
RESULT test=T3_p30 lanes=1 accepted=200000 completed=200000 mismatches=0 PASS
RESULT test=T3_p70 lanes=1 accepted=200000 completed=200000 mismatches=0 PASS
RESULT test=T3_p90 lanes=1 accepted=200000 completed=200000 mismatches=0 PASS
RESULT test=T3 lanes=1 accepted=600000 completed=600000 mismatches=0 PASS
RESULT test=T3_p30 lanes=2 accepted=200000 completed=200000 mismatches=0 PASS
RESULT test=T3_p70 lanes=2 accepted=200000 completed=200000 mismatches=0 PASS
RESULT test=T3_p90 lanes=2 accepted=200000 completed=200000 mismatches=0 PASS
RESULT test=T3 lanes=2 accepted=600000 completed=600000 mismatches=0 PASS
RESULT test=T3_p30 lanes=4 accepted=200000 completed=200000 mismatches=0 PASS
RESULT test=T3_p70 lanes=4 accepted=200000 completed=200000 mismatches=0 PASS
RESULT test=T3_p90 lanes=4 accepted=200000 completed=200000 mismatches=0 PASS
RESULT test=T3 lanes=4 accepted=600000 completed=600000 mismatches=0 PASS
RESULT test=T4 lanes=1 accepted=5324 completed=5324 mismatches=0 PASS
RESULT test=T4 lanes=2 accepted=5324 completed=5324 mismatches=0 PASS
RESULT test=T4 lanes=4 accepted=5324 completed=5324 mismatches=0 PASS
RESULT test=T5_alt lanes=1 accepted=50000 completed=50000 mismatches=0 PASS
RESULT test=T5_burst lanes=1 accepted=50000 completed=50000 mismatches=0 PASS
RESULT test=T5 lanes=1 accepted=100000 completed=100000 mismatches=0 PASS
RESULT test=T5_alt lanes=2 accepted=50000 completed=50000 mismatches=0 PASS
RESULT test=T5_burst lanes=2 accepted=50000 completed=50000 mismatches=0 PASS
RESULT test=T5 lanes=2 accepted=100000 completed=100000 mismatches=0 PASS
RESULT test=T5_alt lanes=4 accepted=50000 completed=50000 mismatches=0 PASS
RESULT test=T5_burst lanes=4 accepted=50000 completed=50000 mismatches=0 PASS
RESULT test=T5 lanes=4 accepted=100000 completed=100000 mismatches=0 PASS
RESULT test=T6 lanes=1 accepted=10000 completed=10000 mismatches=0 PASS
RESULT test=T6 lanes=2 accepted=10000 completed=10000 mismatches=0 PASS
RESULT test=T6 lanes=4 accepted=10000 completed=10000 mismatches=0 PASS
RESULT test=T7 lanes=1 accepted=50000 completed=50000 mismatches=0 PASS
RESULT test=T7 lanes=2 accepted=50000 completed=50000 mismatches=0 PASS
RESULT test=T7 lanes=4 accepted=50000 completed=50000 mismatches=0 PASS
RESULT test=T8 lanes=1 accepted=200000 completed=200000 mismatches=0 PASS
RESULT test=T8 lanes=2 accepted=200000 completed=200000 mismatches=0 PASS
RESULT test=T8 lanes=4 accepted=200000 completed=200000 mismatches=0 PASS
RESULT test=T9 lanes=1 accepted=200000 completed=200000 mismatches=0 PASS
RESULT test=T9 lanes=2 accepted=200000 completed=200000 mismatches=0 PASS
RESULT test=T9 lanes=4 accepted=200000 completed=200000 mismatches=0 PASS
```

## T9 Throughput & Latency Comparison vs REF (`posit_mac_f`, `count=100,000`)

| Mode | LANES | DUT cycles | REF cycles | DUT tp (tx/cyc) | REF tp (tx/cyc) | Speedup vs REF | Max lat delta (cyc) |
|---|---:|---:|---:|---:|---:|---:|---:|
| `T9_n12` | 1 | 903511 | 1803500 | 0.1107 | 0.0554 | **1.9961×** | — |
| `T9_n12` | 2 | 462652 | 1803500 | 0.2161 | 0.0554 | **3.8982×** | — |
| `T9_n12` | 4 | 241122 | 1803500 | 0.4147 | 0.0554 | **7.4796×** | — |
| `T9_rnd` | 1 | 787430 | 1687419 | 0.1270 | 0.0593 | **2.1429×** | 2 |
| `T9_rnd` | 2 | 412972 | 1687419 | 0.2421 | 0.0593 | **4.0860×** | — |
| `T9_rnd` | 4 | 221605 | 1687419 | 0.4513 | 0.0593 | **7.6145×** | — |

## T10 Application: 4 Interleaved 256-Step FIR Chains (1,024 MACs total, `n=12`)

| LANES | DUT cycles | REF sequential cycles | Speedup vs REF |
|---:|---:|---:|---:|
| 1 | 9162 | 18367 | **2.0047×** |
| 2 | 5275 | 18367 | **3.4819×** |
| 4 | 5204 | 18367 | **3.5294×** |

## Wrapper FF Breakdown (Manual Bit-Count Comparison vs Frozen `mac_f_wrapper`)

- Frozen `mac_f_wrapper` control/context/bridge FFs (excl. parsers/core/add/pack): **60–62 FFs** (`reset_bridge_q` 1 + `meta_sync1/2` 2 + `busy_q` 1 + `n_q` 4 + `ops_q` 1 + `zero_q` 1 + `nar_q` 1 + `c_nar_q` 1 + `core_sf_inc_q` 11 + `c_sign_q` 1 + `c_zero_q` 1 + `c_sf_q` 11 + `c_frac_q` 26).
- Shared FFs in simplified `mac_f_mo_wrapper`: **13 FFs** (`reset_bridge_q` 1 + `meta_sync1/2` 2 + `cfg_p1/p2_valid_q` 2 + `cfg_n_p1/p2_q` 8) + pointers `2 * $clog2(LANES)` FFs (`0` for L=1, `2` for L=2, `4` for L=4).
- Per-lane context & holding FFs in simplified `mac_f_mo_wrapper`: **93 FFs/lane**:
  - Context (52 FFs/lane): `zero_q` (1) + `nar_q` (1) + `core_sf_inc_q` (11) + `c_sign_q` (1) + `c_zero_q` (1) + `c_sf_q` (11) + `c_frac_q` (26).
  - Holding (41 FFs/lane): `hold_valid_q` (1) + `hold_a_sign_q` (1) + `hold_a_sf_q` (11) + `hold_a_frac_q` (26) + `hold_flags_lo_q` (2).
  - Plus `mul_iter_core` per lane: 120 FFs/lane → **213 FFs/lane** total added per extra lane.
- Wrapper-only FFs (excl. parsers/add/pack): `LANES=1`: **106** (+44 vs 62 baseline, +5.6% total MAC-F FFs); `LANES=2`: **201**; `LANES=4`: **389**.
