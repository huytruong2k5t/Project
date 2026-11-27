# Verification Summary — `posit_mac_f_mo` (mac_f_mo_opt_20261120)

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

## Wrapper & Core FF Breakdown — Mốc 2 (Manual Bit-Count vs Frozen `posit_mac_f`)

- Frozen `posit_mac_f` baseline: **781 FFs total** (`60–62` in `mac_f_wrapper` + `120` in `mul_iter_core` + `601` in `3x parsers + add + pack`).
- Shared FFs in Mốc 2 `mac_f_mo_wrapper`:
  - Reset/cfg lockstep: **13 FFs** (`reset_bridge_q` 1 + `meta_sync1/2` 2 + `cfg_p1/p2_valid_q` 2 + `cfg_n_p1/p2_q` 8)
  - Dispatch `ops_reg`: **84 FFs** (`ops_valid_q` 1 + `ops_cfg_n_q` 4 + `ops_x_q` 12 + `ops_y_q` 13 + `ops_sign_q` 1 + `ops_sf_q` 11 + `ops_cut_q` 1 + `ops_zero_q` 1 + `ops_nar_q` 1 + `ops_c_sign_q` 1 + `ops_c_zero_q` 1 + `ops_c_sf_q` 11 + `ops_c_frac_q` 26)
  - Merge `merge_reg`: **82 FFs** (`merge_valid_q` 1 + `merge_a_sign_q` 1 + `merge_a_zero_q` 1 + `merge_a_nar_q` 1 + `merge_a_sf_q` 11 + `merge_a_frac_q` 26 + `merge_b_sign_q` 1 + `merge_b_zero_q` 1 + `merge_b_sf_q` 11 + `merge_b_frac_q` 26 + `merge_flags_lo_q` 2)
  - Round-robin pointers (`wr_ptr_q`, `rd_ptr_q`): `0` (L=1), `2` (L=2), `4` (L=4) → Shared wrapper FFs = **179** (L=1), **181** (L=2), **183** (L=4).
- Per-lane FFs (Mốc 2): **154 FFs/lane** (down 59 FFs/lane vs Mốc 1's 213 FFs/lane):
  - Wrapper context & 1-bit hold (**42 FFs/lane**): `hold_valid_q` (1) + `zero_q` (1) + `nar_q` (1) + `c_sign_q` (1) + `c_zero_q` (1) + `c_sf_q` (11) + `c_frac_q` (26). *(Eliminated `hold_a_*_q` 40 FFs/lane and `core_sf_inc_q` 11 FFs/lane via `release_result = lane_pop` and single shared `u_norm`.)*
  - `mul_iter_core_mo` (**112 FFs/lane**): `meta_sync1/2` (2) + `busy_q/y_q/sign_o/sf_o/input_cut_o` (27) + `emitting_q/fx_q/rem_q/first_q/t1_*` (27) + `t2_*(24b term)` (28) + `acc_q/approx_cut_q/done_q` (28). *(Down from 120 post-route FFs via `rem_q` + `first_q`, no `scale_q`, and 24-bit `t2_term`.)*
- Estimated total FFs (incl. ~601 in `3x parsers + add + pack` + 3 `p1_sign_q` max_fanout replicas): `LANES=1`: **~937 FFs**; `LANES=2`: **~1,093 FFs**; `LANES=4`: **~1,403 FFs** (less than Mốc 1's ~1,468 FFs).

## T11 Legacy Core Non-Regression & SHA-256 Check

- `SHARED_RESULTS_ROOT=results/mac_f_mo_opt_20261120/t11_old_regress SHARED_BUILD_TAG=mo_opt_regress make lint && make build && make smoke FIXED_RUN=mo_opt_regress`: **PASS**
  - `SHARED_PORTS_LINT_PASS 30 modules 66 instances; all current verification ports driven/consumed`
  - `SHARED_BUILD_PASS units`, `SHARED_BUILD_PASS nf`, `SHARED_BUILD_PASS f`
  - `SHARED_MAC_PASS F=0 completed=10000 aborted=59 stage=23956` (`mismatches=0`)
  - `SHARED_MAC_PASS F=1 completed=10000 aborted=49 stage=24029` (`mismatches=0`)
- `source_sha256_before.json` vs `source_sha256_after.json`: **83 / 83 pre-existing `rtl/` & `tb/` files identical (`mismatches=0`)**.

## Mốc 2 Optimization Verification Matrix

| Component / Optimization | What Changed (All New Files in `rtl/mac_f_mo/`) | Verification Result Across `T1..T11` × `LANES={1,2,4}` |
|---|---|---|
| `mul_iter_core_mo.sv` | Prefix-OR in-place leading-1 clear, direct `clz`, `rem_q`+`first_q`, 2-LUT6 24-bit L2 shift, control-only async reset | **PASS** (0 mismatches, 0 assertions) |
| `posit_pack_prepare_mo.sv` + `posit_pack_mo.sv` | Kept strictly 2 stages; 33-bit radix-4/8 shifter (`LUT6`→`LUT6+MUXF7`); parallel thermometer sticky (`0` lost sticky bits); `max_fanout=8` on `p1_sign_q`; control-only async reset | **PASS** (0 mismatches, exact RNE & sticky) |
| `posit_parser_mul_mo.sv` | Parallel `tail_cut_d` directly from `p1_payload_seed_q` & `p1_cnt_q`; control-only async reset | **PASS** (0 mismatches vs `posit_parser_mul`) |
| `posit_add_mo.sv` | Kept 5 stages; control-only async reset on `valid_q[4:0]`; `max_fanout` on `valid_q`/`s1_shift_q` | **PASS** (0 mismatches, 0 stale tokens in `T8`) |
| `mac_f_mo_wrapper.sv` (`ops_reg` + `merge_reg`) | Shared `ops_reg` isolating dispatch; 0-cycle `core_done` bypass to shared `u_norm` + `merge_reg`; 1-bit `hold_valid_q[l]`; `.release_result(lane_pop[l])`; `cfg_ops` omitted (`OPS=1`) | **PASS** (`T9` `LANES=4` **7.48× / 7.61×**, `LANES=1` max lat `+2` ≤ `+2`) |

