# Verification Summary — `posit_mac_f_mo` (mac_f_mo_20261127_relayout)

## Test Results (`T1..T10` × `LANES ∈ {1, 2, 4}`)

```text
RESULT test=T10 lanes=1 accepted=1024 completed=1024 mismatches=0 PASS
RESULT test=T10 lanes=2 accepted=1024 completed=1024 mismatches=0 PASS
RESULT test=T10 lanes=4 accepted=1024 completed=1024 mismatches=0 PASS
RESULT test=T1 lanes=1 accepted=0 completed=0 mismatches=0 PASS
RESULT test=T1 lanes=2 accepted=0 completed=0 mismatches=0 PASS
RESULT test=T1 lanes=4 accepted=0 completed=0 mismatches=0 PASS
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
| `T9_n12` | 1 | 903512 | 1803500 | 0.1107 | 0.0554 | **1.9961×** | — |
| `T9_n12` | 2 | 462653 | 1803500 | 0.2161 | 0.0554 | **3.8982×** | — |
| `T9_n12` | 4 | 241123 | 1803500 | 0.4147 | 0.0554 | **7.4796×** | — |
| `T9_rnd` | 1 | 787431 | 1687419 | 0.1270 | 0.0593 | **2.1429×** | 3 |
| `T9_rnd` | 2 | 412973 | 1687419 | 0.2421 | 0.0593 | **4.0860×** | — |
| `T9_rnd` | 4 | 221606 | 1687419 | 0.4513 | 0.0593 | **7.6145×** | — |

## T10 Application: 4 Interleaved 256-Step FIR Chains (1,024 MACs total, `n=12`)

| LANES | DUT cycles | REF sequential cycles | Speedup vs REF |
|---:|---:|---:|---:|
| 1 | 9163 | 18367 | **2.0045×** |
| 2 | 5510 | 18367 | **3.3334×** |
| 4 | 5458 | 18367 | **3.3652×** |

## FF/LUT thực tế theo cấp

FF/LUT thực tế theo cấp: xem `report_utilization -hierarchical` trong thư mục PPA.
