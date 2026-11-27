# Verification Summary — `posit_mac_f_mo` (mac_f_mo_20261120)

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
| `T9_n12` | 1 | 1003509 | 1803500 | 0.0997 | 0.0554 | **1.7972×** | — |
| `T9_n12` | 2 | 511642 | 1803500 | 0.1954 | 0.0554 | **3.5249×** | — |
| `T9_n12` | 4 | 264770 | 1803500 | 0.3777 | 0.0554 | **6.8116×** | — |
| `T9_rnd` | 1 | 887428 | 1687419 | 0.1127 | 0.0593 | **1.9015×** | 1 |
| `T9_rnd` | 2 | 461021 | 1687419 | 0.2169 | 0.0593 | **3.6602×** | — |
| `T9_rnd` | 4 | 244439 | 1687419 | 0.4091 | 0.0593 | **6.9032×** | — |

## T10 Application: 4 Interleaved 256-Step FIR Chains (1,024 MACs total, `n=12`)

| LANES | DUT cycles | REF sequential cycles | Speedup vs REF |
|---:|---:|---:|---:|
| 1 | 10184 | 18367 | **1.8035×** |
| 2 | 5269 | 18367 | **3.4859×** |
| 4 | 4951 | 18367 | **3.7098×** |

## Wrapper FF Breakdown (Manual Bit-Count Comparison vs Frozen `mac_f_wrapper`)

- Frozen `mac_f_wrapper` control/context/bridge FFs (excl. parsers/core/add/pack): **60–62 FFs** (`reset_bridge_q` 1 + `meta_sync1/2` 2 + `busy_q` 1 + `n_q` 4 + `ops_q` 1 + `zero_q` 1 + `nar_q` 1 + `c_nar_q` 1 + `core_sf_inc_q` 11 + `c_sign_q` 1 + `c_zero_q` 1 + `c_sf_q` 11 + `c_frac_q` 26).
- Shared FFs in simplified `mac_f_mo_wrapper`: **13 FFs** (`reset_bridge_q` 1 + `meta_sync1/2` 2 + `cfg_p1/p2_valid_q` 2 + `cfg_n_p1/p2_q` 8) + pointers `2 * $clog2(LANES)` FFs (`0` for L=1, `2` for L=2, `4` for L=4).
- Per-lane context & holding FFs in simplified `mac_f_mo_wrapper`: **93 FFs/lane**:
  - Context (52 FFs/lane): `zero_q` (1) + `nar_q` (1) + `core_sf_inc_q` (11) + `c_sign_q` (1) + `c_zero_q` (1) + `c_sf_q` (11) + `c_frac_q` (26).
  - Holding (41 FFs/lane): `hold_valid_q` (1) + `hold_a_sign_q` (1) + `hold_a_sf_q` (11) + `hold_a_frac_q` (26) + `hold_flags_lo_q` (2).
  - Plus `mul_iter_core` per lane: 120 FFs/lane → **213 FFs/lane** total added per extra lane.
- Wrapper-only FFs (excl. parsers/add/pack): `LANES=1`: **106** (+44 vs 62 baseline, +5.6% total MAC-F FFs); `LANES=2`: **201**; `LANES=4`: **389**.
## T11 Legacy Core Non-Regression & SHA-256 Check

- `SHARED_RESULTS_ROOT=results/mac_f_mo_20261120/t11_old_regress SHARED_BUILD_TAG=mo_regress make lint && make build && make smoke FIXED_RUN=mo_regress`: **PASS**
  - `SHARED_PORTS_LINT_PASS 30 modules 66 instances; all current verification ports driven/consumed`
  - `SHARED_BUILD_PASS units`, `SHARED_BUILD_PASS nf`, `SHARED_BUILD_PASS f`
  - `SHARED_MAC_PASS F=0 completed=10000 aborted=59 stage=23956` (`mismatches=0`)
  - `SHARED_MAC_PASS F=1 completed=10000 aborted=49 stage=24029` (`mismatches=0`)
- `source_sha256_before.json` vs `source_sha256_after.json`: **83 / 83 pre-existing `rtl/` & `tb/` files identical (`mismatches=0`)**.

## Hypothesis Verification Summary (`H0..H7`)

| ID | Simplification / Assumption Verified | Assertion / Check Mechanism | Result Across `T1..T10` × `LANES={1,2,4}` |
|---|---|---|---|
| **H0** | Remove `cfg_ops` port (hardwire `OPS = 1`) | `.cfg_ops(1'b1)` on `u_ops`; differential vs `posit_mac_f(.cfg_ops(2'd1))`; T6 `cfg_n ∈ {13,14,15}` rejection | **PASS** (0 mismatches) |
| **H1** | Remove `ctx_busy_q[l]`; `release_result[l] = core_done[l]` | `lane_free[l] = core_ready[l] && !hold_valid_q[l]`; `assert (!(lane_launch[i] && hold_valid_q[i]))` | **PASS** (0 assertion hits) |
| **H2** | 2-stage lockstep `cfg_n` pipeline instead of depth-4 FIFO | `assert (cfg_p1_ready == ready_a)`, `assert (cfg_p2_valid_q == valid_a)`, `assert (cfg_n_p2_q <= 4'd12)` | **PASS** (0 assertion hits) |
| **H3** | Simplify `in_ready`/`pair_retire` using parser & reset lockstep | `assert (ready_b==ready_a && ready_c==ready_a)`, `assert (valid_b==valid_a && valid_c==valid_a)`, `assert (core_run == {LANES{1'b1}})` | **PASS** (0 assertion hits) |
| **H4** | Drop `c_nar_q[l]` (1 FF/lane); wire `.b_is_nar(1'b0)` to `posit_add` | `nar_q[l] = nar_a \|\| nar_b \|\| nar_c`; T4 exhaustive NaR corners + T2/T3 differential | **PASS** (0 mismatches) |
| **H5** | Store 2-bit `hold_flags_lo_q[l][1:0]` (`flags_in = {3'b000, sel_flags_lo}`) | Differential exact flag comparison `{d, flags}` across all >17M tx | **PASS** (0 mismatches) |
| **H6** | Avoid duplicating C ctx, `zero_q`, `nar_q` into holding reg | `assert (!(core_done[i] && hold_valid_q[i]))`; T5 `[12,0]`/`[0,12,12,12]` + T3 backpressure | **PASS** (0 assertion hits) |
| **H7** | Share 1 `ops_sel_comb` + 1 `ops_sf_inc` at dispatch; keep per-lane `mul_prepack_norm_comb` | Differential exact comparison in `T2..T10` including simultaneous `core_done` | **PASS** (0 mismatches) |
