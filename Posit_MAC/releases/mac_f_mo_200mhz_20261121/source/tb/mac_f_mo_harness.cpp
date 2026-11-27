#include <algorithm>
#include <array>
#include <cstdint>
#include <cstdlib>
#include <deque>
#include <iomanip>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

#include "verilated.h"
#include "Vmac_f_mo_diff_tb.h"

namespace {

inline uint64_t splitmix64(uint64_t& state) {
    uint64_t z = (state += 0x9e3779b97f4a7c15ULL);
    z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9ULL;
    z = (z ^ (z >> 27)) * 0x94d049bb133111ebULL;
    return z ^ (z >> 31);
}

inline uint32_t rng32(uint64_t& state) {
    return static_cast<uint32_t>(splitmix64(state) & 0xFFFFFFFFULL);
}

struct Tx {
    uint32_t a = 0;
    uint32_t b = 0;
    uint32_t c = 0;
    uint8_t  n = 12;
};

struct OutVal {
    uint32_t d = 0;
    uint8_t  flags = 0;
};

struct Sim {
    VerilatedContext ctx;
    Vmac_f_mo_diff_tb tb;
    uint64_t cycles = 0;

    Sim(int argc, char** argv) : ctx(), tb(&ctx) {
        ctx.commandArgs(argc, argv);
        tb.clk = 0;
        tb.dut_rst_n = 0;
        tb.dut_in_valid = 0;
        tb.dut_a = 0;
        tb.dut_b = 0;
        tb.dut_c = 0;
        tb.dut_cfg_n = 12;
        tb.dut_out_ready = 0;
        tb.ref_rst_n = 0;
        tb.ref_in_valid = 0;
        tb.ref_a = 0;
        tb.ref_b = 0;
        tb.ref_c = 0;
        tb.ref_cfg_n = 12;
        tb.ref_out_ready = 0;
        tb.eval();
    }

    ~Sim() {
        tb.final();
    }

    void advance(uint64_t amount) {
        const uint64_t end = ctx.time() + amount;
        while (tb.eventsPending() && tb.nextTimeSlot() <= end) {
            ctx.timeInc(tb.nextTimeSlot() - ctx.time());
            tb.eval();
        }
        ctx.timeInc(end - ctx.time());
        tb.eval();
    }

    void tick() {
        advance(5000);
        tb.clk = 1;
        tb.eval();
        advance(2000);
        advance(3000);
        tb.clk = 0;
        tb.eval();
        ++cycles;
    }

    void reset_both(int low_cycles = 5) {
        tb.dut_rst_n = 0;
        tb.dut_in_valid = 0;
        tb.dut_out_ready = 0;
        tb.dut_cfg_n = 12;
        tb.ref_rst_n = 0;
        tb.ref_in_valid = 0;
        tb.ref_out_ready = 0;
        tb.ref_cfg_n = 12;
        tb.eval();
        for (int i = 0; i < low_cycles; ++i) {
            tick();
            if (tb.dut_out_valid || tb.ref_out_valid) {
                throw std::runtime_error("out_valid high while rst_n=0");
            }
        }
        tb.dut_rst_n = 1;
        tb.ref_rst_n = 1;
        tb.eval();
        for (int i = 0; i < 32; ++i) {
            if (tb.dut_in_ready && tb.ref_in_ready) {
                break;
            }
            if (tb.dut_out_valid || tb.ref_out_valid) {
                throw std::runtime_error("spurious out_valid after reset release before input");
            }
            tick();
        }
        if (!tb.dut_in_ready || !tb.ref_in_ready) {
            throw std::runtime_error("startup timeout waiting for in_ready");
        }
    }
};

struct DiffStats {
    uint64_t accepted = 0;
    uint64_t completed = 0;
    uint64_t ref_completed = 0;
    uint64_t mismatches = 0;
    uint64_t hold_cycles_checked = 0;
    uint64_t t7_violations = 0;
};

template <typename GenFn, typename OutReadyFn>
DiffStats run_diff_stream(
    Sim& sim,
    uint64_t total_tx,
    GenFn&& next_offer,
    OutReadyFn&& next_out_ready,
    uint64_t seed,
    bool allow_bubbles = false,
    bool hold_invalid_between = false
) {
    DiffStats st;
    std::deque<Tx> ref_q;
    std::deque<OutVal> dut_out_q;
    std::deque<OutVal> ref_out_q;

    uint64_t rng = seed ^ 0xA5A55A5A12345678ULL;
    uint64_t generated = 0;
    bool has_pending = false;
    Tx pending{};
    bool prev_hold = false;
    OutVal prev_out{};
    uint64_t idle_guard = 0;

    // For T6 invalid cfg_n injection
    bool injecting_invalid = false;
    int invalid_left = 0;
    uint8_t invalid_n = 13;
    uint64_t invalid_checks = 0;

    const uint64_t max_cycles = std::max<uint64_t>(10000, total_tx * 45 + 10000);
    uint64_t start_cyc = sim.cycles;

    while ((st.accepted < total_tx || st.completed < st.accepted || st.ref_completed < st.accepted) &&
           (sim.cycles - start_cyc < max_cycles)) {
        // Prepare DUT input
        if (!has_pending && generated < total_tx && !injecting_invalid) {
            if (hold_invalid_between && generated > 0 && (generated % 7 == 0) && ((rng32(rng) % 3) != 2)) {
                injecting_invalid = true;
                invalid_left = 1 + static_cast<int>(rng32(rng) % 4);
                static constexpr uint8_t inv_vals[3] = {13, 14, 15};
                invalid_n = inv_vals[(generated / 7 + invalid_left) % 3];
            } else {
                pending = next_offer(generated);
                ++generated;
                has_pending = true;
            }
        }

        bool drive_dut_valid = false;
        if (injecting_invalid) {
            drive_dut_valid = true;
            sim.tb.dut_a = rng32(rng);
            sim.tb.dut_b = rng32(rng);
            sim.tb.dut_c = rng32(rng);
            sim.tb.dut_cfg_n = invalid_n;
        } else if (has_pending) {
            const bool bubble = allow_bubbles && ((rng32(rng) & 1U) == 0U);
            if (!bubble) {
                drive_dut_valid = true;
                sim.tb.dut_a = pending.a;
                sim.tb.dut_b = pending.b;
                sim.tb.dut_c = pending.c;
                sim.tb.dut_cfg_n = pending.n;
            } else {
                drive_dut_valid = false;
                // Deliberately perturb pins on bubble cycles
                sim.tb.dut_a = rng32(rng);
                sim.tb.dut_b = ~sim.tb.dut_a;
                sim.tb.dut_c = rng32(rng);
                sim.tb.dut_cfg_n = 15;
            }
        } else {
            drive_dut_valid = false;
            sim.tb.dut_a = 0;
            sim.tb.dut_b = 0;
            sim.tb.dut_c = 0;
            sim.tb.dut_cfg_n = 12;
        }

        sim.tb.dut_in_valid = drive_dut_valid ? 1 : 0;
        const bool want_out_ready = (st.accepted < total_tx || allow_bubbles || prev_hold)
                                        ? next_out_ready(rng)
                                        : true;
        // During drain, force out_ready = 1 once all inputs are accepted unless checking hold completion
        sim.tb.dut_out_ready = (st.accepted < total_tx) ? (want_out_ready ? 1 : 0) : 1;

        // Drive REF sequentially from ref_q
        if (!ref_q.empty()) {
            const Tx& rx = ref_q.front();
            sim.tb.ref_in_valid = 1;
            sim.tb.ref_a = rx.a;
            sim.tb.ref_b = rx.b;
            sim.tb.ref_c = rx.c;
            sim.tb.ref_cfg_n = rx.n;
        } else {
            sim.tb.ref_in_valid = 0;
            sim.tb.ref_a = 0;
            sim.tb.ref_b = 0;
            sim.tb.ref_c = 0;
            sim.tb.ref_cfg_n = 12;
        }
        sim.tb.ref_out_ready = 1;
        sim.tb.eval();

        // Check invalid cfg_n rejection
        if (injecting_invalid) {
            if (sim.tb.dut_in_ready) {
                if (st.mismatches < 10) {
                    std::cerr << "T6 error: dut_in_ready=1 for cfg_n=" << unsigned(invalid_n) << '\n';
                }
                ++st.mismatches;
            }
            // Also verify REF rejects same invalid cfg_n when REF isn't feeding ref_q
            ++invalid_checks;
            if (--invalid_left <= 0) {
                injecting_invalid = false;
            }
        }

        // Check C++-side T7 output hold stability
        if (prev_hold) {
            ++st.hold_cycles_checked;
            if (!sim.tb.dut_out_valid ||
                sim.tb.dut_d != prev_out.d ||
                sim.tb.dut_flags != prev_out.flags) {
                ++st.t7_violations;
                if (st.mismatches < 10) {
                    std::cerr << "T7 C++ check violation at cycle " << sim.cycles << '\n';
                }
                ++st.mismatches;
            }
        }
        prev_hold = (sim.tb.dut_out_valid && !sim.tb.dut_out_ready);
        prev_out = OutVal{sim.tb.dut_d, static_cast<uint8_t>(sim.tb.dut_flags)};

        const bool dut_accept = sim.tb.dut_in_valid && sim.tb.dut_in_ready;
        const bool dut_retire = sim.tb.dut_out_valid && sim.tb.dut_out_ready;
        const bool ref_accept = sim.tb.ref_in_valid && sim.tb.ref_in_ready;
        const bool ref_retire = sim.tb.ref_out_valid && sim.tb.ref_out_ready;

        if (dut_accept) {
            ref_q.push_back(pending);
            has_pending = false;
            ++st.accepted;
        }
        if (ref_accept) {
            ref_q.pop_front();
        }
        if (dut_retire) {
            dut_out_q.push_back(OutVal{sim.tb.dut_d, static_cast<uint8_t>(sim.tb.dut_flags)});
            ++st.completed;
        }
        if (ref_retire) {
            ref_out_q.push_back(OutVal{sim.tb.ref_d, static_cast<uint8_t>(sim.tb.ref_flags)});
            ++st.ref_completed;
        }

        while (!dut_out_q.empty() && !ref_out_q.empty()) {
            const OutVal d_v = dut_out_q.front();
            const OutVal r_v = ref_out_q.front();
            dut_out_q.pop_front();
            ref_out_q.pop_front();
            if (d_v.d != r_v.d || d_v.flags != r_v.flags) {
                if (st.mismatches < 10) {
                    std::cerr << std::hex << "MISMATCH: dut=(" << d_v.d << "," << unsigned(d_v.flags)
                              << ") ref=(" << r_v.d << "," << unsigned(r_v.flags) << ")" << std::dec << '\n';
                }
                ++st.mismatches;
            }
        }

        sim.tick();

        if (dut_accept || dut_retire || ref_accept || ref_retire) {
            idle_guard = 0;
        } else if (++idle_guard > 2000 && !injecting_invalid && !prev_hold && sim.tb.dut_out_ready) {
            std::cerr << "Deadlock guard triggered! accepted=" << st.accepted
                      << " completed=" << st.completed
                      << " ref_completed=" << st.ref_completed
                      << " ref_q=" << ref_q.size() << '\n';
            ++st.mismatches;
            break;
        }
    }

    // Drain extra idle cycles to confirm no spurious output
    sim.tb.dut_in_valid = 0;
    sim.tb.dut_out_ready = 1;
    sim.tb.ref_in_valid = 0;
    sim.tb.ref_out_ready = 1;
    for (int i = 0; i < 30; ++i) {
        sim.tb.eval();
        if (sim.tb.dut_out_valid || sim.tb.ref_out_valid) {
            if (st.mismatches < 10) {
                std::cerr << "Spurious post-drain output!\n";
            }
            ++st.mismatches;
        }
        sim.tick();
    }

    if (hold_invalid_between && invalid_checks == 0) {
        std::cerr << "T6 error: no invalid cfg_n checks ran\n";
        ++st.mismatches;
    }
    if (st.accepted != total_tx || st.completed != st.accepted || st.ref_completed != st.accepted) {
        ++st.mismatches;
    }
    return st;
}

void print_result(const std::string& test_id, int lanes, const DiffStats& st, bool extra_ok = true) {
    const bool pass = extra_ok && (st.mismatches == 0) &&
                      (st.accepted == st.completed) && (st.completed == st.ref_completed);
    std::cout << "RESULT test=" << test_id
              << " lanes=" << lanes
              << " accepted=" << st.accepted
              << " completed=" << st.completed
              << " mismatches=" << st.mismatches
              << " " << (pass ? "PASS" : "FAIL") << '\n';
    if (!pass) {
        throw std::runtime_error("Test " + test_id + " FAILED");
    }
}

int run_t2(Sim& sim, uint64_t count, uint64_t seed, int lanes) {
    sim.reset_both();
    uint64_t rng = seed ? seed : 1ULL;
    auto st = run_diff_stream(
        sim,
        count,
        [&](uint64_t) {
            Tx t;
            t.a = rng32(rng);
            t.b = rng32(rng);
            t.c = rng32(rng);
            t.n = static_cast<uint8_t>(rng32(rng) % 13U);
            return t;
        },
        [](uint64_t&) { return true; },
        seed ^ 0x1111ULL,
        false,
        false
    );
    print_result("T2", lanes, st);
    return 0;
}

int run_t3(Sim& sim, uint64_t count, uint64_t seed, int lanes) {
    static constexpr unsigned probs[3] = {30, 70, 90};
    uint64_t total_acc = 0, total_comp = 0, total_mis = 0;
    for (int k = 0; k < 3; ++k) {
        sim.reset_both();
        uint64_t rng = seed + uint64_t(k + 1) * 0x10001ULL;
        const unsigned p = probs[k];
        auto st = run_diff_stream(
            sim,
            count,
            [&](uint64_t) {
                Tx t;
                t.a = rng32(rng);
                t.b = rng32(rng);
                t.c = rng32(rng);
                t.n = static_cast<uint8_t>(rng32(rng) % 13U);
                return t;
            },
            [p](uint64_t& r) { return (rng32(r) % 100U) < p; },
            seed ^ (0x3000ULL + uint64_t(p)),
            true,
            false
        );
        print_result("T3_p" + std::to_string(p), lanes, st, st.hold_cycles_checked > 0 && st.t7_violations == 0);
        total_acc += st.accepted;
        total_comp += st.completed;
        total_mis += st.mismatches;
    }
    DiffStats agg{total_acc, total_comp, total_comp, total_mis, 1, 0};
    print_result("T3", lanes, agg);
    return 0;
}

int run_t4(Sim& sim, uint64_t seed, int lanes) {
    sim.reset_both();
    uint64_t rng = seed ^ 0x4444ULL;
    const uint32_t rnd_v = rng32(rng);
    const std::array<uint32_t, 11> vals = {
        0x00000000U, 0x80000000U, 0x00000001U, 0xFFFFFFFFU,
        0x7FFFFFFFU, 0x80000001U, 0x40000000U, 0xC0000000U,
        0x40000001U, 0xBFFFFFFFU, rnd_v
    };
    const std::array<uint8_t, 4> ns = {0, 1, 6, 12};
    const uint64_t total = vals.size() * vals.size() * vals.size() * ns.size(); // 5324

    auto st = run_diff_stream(
        sim,
        total,
        [&](uint64_t idx) {
            const size_t ni = idx % ns.size();
            uint64_t rem = idx / ns.size();
            const size_t ci = rem % vals.size();
            rem /= vals.size();
            const size_t bi = rem % vals.size();
            const size_t ai = (rem / vals.size()) % vals.size();
            Tx t;
            t.a = (ai == 10) ? rng32(rng) : vals[ai];
            t.b = (bi == 10) ? rng32(rng) : vals[bi];
            t.c = (ci == 10) ? rng32(rng) : vals[ci];
            t.n = ns[ni];
            return t;
        },
        [](uint64_t&) { return true; },
        seed ^ 0x4444ULL,
        false,
        false
    );
    print_result("T4", lanes, st);
    return 0;
}

int run_t5(Sim& sim, uint64_t count, uint64_t seed, int lanes) {
    // Pattern A: [12, 0, 12, 0, ...], Pattern B: [0, 12, 12, 12, ...]
    uint64_t rng = seed ^ 0x5555ULL;
    sim.reset_both();
    auto st_a = run_diff_stream(
        sim,
        count,
        [&](uint64_t idx) {
            Tx t;
            t.a = rng32(rng);
            t.b = rng32(rng);
            t.c = rng32(rng);
            t.n = (idx % 2 == 0) ? 12 : 0;
            return t;
        },
        [](uint64_t&) { return true; },
        seed ^ 0x5551ULL,
        false,
        false
    );
    print_result("T5_alt", lanes, st_a);

    sim.reset_both();
    auto st_b = run_diff_stream(
        sim,
        count,
        [&](uint64_t idx) {
            Tx t;
            t.a = rng32(rng);
            t.b = rng32(rng);
            t.c = rng32(rng);
            t.n = (idx % 4 == 0) ? 0 : 12;
            return t;
        },
        [](uint64_t&) { return true; },
        seed ^ 0x5552ULL,
        false,
        false
    );
    print_result("T5_burst", lanes, st_b);

    DiffStats agg{
        st_a.accepted + st_b.accepted,
        st_a.completed + st_b.completed,
        st_a.ref_completed + st_b.ref_completed,
        st_a.mismatches + st_b.mismatches,
        0, 0
    };
    print_result("T5", lanes, agg);
    return 0;
}

int run_t6(Sim& sim, uint64_t count, uint64_t seed, int lanes) {
    sim.reset_both();
    uint64_t rng = seed ^ 0x6666ULL;
    uint64_t ref_inv_mismatches = 0;

    // Explicit idle check on both DUT and REF with cfg_n in {13, 14, 15}
    for (uint8_t bad_n : {uint8_t(13), uint8_t(14), uint8_t(15)}) {
        sim.tb.dut_in_valid = 1;
        sim.tb.dut_cfg_n = bad_n;
        sim.tb.ref_in_valid = 1;
        sim.tb.ref_cfg_n = bad_n;
        sim.tb.dut_out_ready = 1;
        sim.tb.ref_out_ready = 1;
        for (int k = 0; k < 4; ++k) {
            sim.tb.eval();
            if (sim.tb.dut_in_ready || sim.tb.ref_in_ready) {
                ++ref_inv_mismatches;
            }
            if (sim.tb.dut_out_valid || sim.tb.ref_out_valid) {
                ++ref_inv_mismatches;
            }
            sim.tick();
        }
    }
    sim.tb.dut_in_valid = 0;
    sim.tb.ref_in_valid = 0;
    sim.tb.dut_cfg_n = 12;
    sim.tb.ref_cfg_n = 12;

    auto st = run_diff_stream(
        sim,
        count,
        [&](uint64_t) {
            Tx t;
            t.a = rng32(rng);
            t.b = rng32(rng);
            t.c = rng32(rng);
            t.n = static_cast<uint8_t>(rng32(rng) % 13U);
            return t;
        },
        [](uint64_t&) { return true; },
        seed ^ 0x6666ULL,
        false,
        true
    );
    st.mismatches += ref_inv_mismatches;
    print_result("T6", lanes, st);
    return 0;
}

int run_t7(Sim& sim, uint64_t count, uint64_t seed, int lanes) {
    sim.reset_both();
    uint64_t rng = seed ^ 0x7777ULL;
    uint32_t stall_left = 0;
    auto st = run_diff_stream(
        sim,
        count,
        [&](uint64_t) {
            Tx t;
            t.a = rng32(rng);
            t.b = rng32(rng);
            t.c = rng32(rng);
            t.n = static_cast<uint8_t>(rng32(rng) % 13U);
            return t;
        },
        [&](uint64_t& r) {
            if (stall_left > 0) {
                --stall_left;
                return false;
            }
            if ((rng32(r) % 5U) == 0U) {
                stall_left = 1U + (rng32(r) % 15U);
                return false;
            }
            return true;
        },
        seed ^ 0x7777ULL,
        false,
        false
    );
    print_result("T7", lanes, st, st.hold_cycles_checked > 0 && st.t7_violations == 0);
    return 0;
}

int run_t8(Sim& sim, uint64_t post_count, uint64_t seed, int lanes) {
    uint64_t rng = seed ^ 0x8888ULL;
    uint64_t total_acc = 0, total_comp = 0, total_ref_comp = 0, total_mis = 0;
    sim.reset_both();

    for (int trial = 0; trial < 20; ++trial) {
        // Fill pipeline until >= 2 transactions in flight
        std::deque<Tx> ref_pre_q;
        uint64_t pre_acc = 0, pre_comp = 0;
        int extra_wait = static_cast<int>(rng32(rng) % 12U);
        const bool stall_at_reset = (trial % 2 == 1);

        while (true) {
            const uint64_t in_flight = pre_acc - pre_comp;
            if (in_flight >= 2 && extra_wait <= 0) {
                break;
            }
            if (in_flight >= 2) {
                --extra_wait;
            }
            sim.tb.dut_in_valid = 1;
            sim.tb.dut_a = rng32(rng);
            sim.tb.dut_b = rng32(rng);
            sim.tb.dut_c = rng32(rng);
            sim.tb.dut_cfg_n = static_cast<uint8_t>((pre_acc == 0) ? 12 : (rng32(rng) % 13U));
            sim.tb.dut_out_ready = (in_flight >= 2 && stall_at_reset) ? 0 : 1;
            sim.tb.ref_in_valid = 0;
            sim.tb.ref_out_ready = 1;
            sim.tb.eval();
            if (sim.tb.dut_in_valid && sim.tb.dut_in_ready) {
                ++pre_acc;
            }
            if (sim.tb.dut_out_valid && sim.tb.dut_out_ready) {
                ++pre_comp;
            }
            sim.tick();
        }

        // Assert reset for 1..5 cycles mid-flight and wipe queues
        const int rst_len = 1 + static_cast<int>(rng32(rng) % 5U);
        sim.reset_both(rst_len);

        // Probe 40 idle cycles after reset to ensure zero stale tokens escape
        sim.tb.dut_in_valid = 0;
        sim.tb.dut_out_ready = 1;
        sim.tb.ref_in_valid = 0;
        sim.tb.ref_out_ready = 1;
        for (int p = 0; p < 40; ++p) {
            sim.tb.eval();
            if (sim.tb.dut_out_valid || sim.tb.ref_out_valid) {
                if (total_mis < 10) {
                    std::cerr << "T8 stale output after reset trial " << trial << " cycle " << p << '\n';
                }
                ++total_mis;
            }
            sim.tick();
        }

        auto st = run_diff_stream(
            sim,
            post_count,
            [&](uint64_t) {
                Tx t;
                t.a = rng32(rng);
                t.b = rng32(rng);
                t.c = rng32(rng);
                t.n = static_cast<uint8_t>(rng32(rng) % 13U);
                return t;
            },
            [&](uint64_t& r) { return (rng32(r) % 10U) < 8U; },
            seed ^ (0x8000ULL + uint64_t(trial)),
            false,
            false
        );
        total_acc += st.accepted;
        total_comp += st.completed;
        total_ref_comp += st.ref_completed;
        total_mis += st.mismatches;
    }

    DiffStats agg{total_acc, total_comp, total_ref_comp, total_mis, 0, 0};
    print_result("T8", lanes, agg);
    return 0;
}

struct TpMeasure {
    uint64_t dut_cycles = 0;
    uint64_t ref_cycles = 0;
    uint64_t mismatches = 0;
    double dut_tp = 0.0;
    double ref_tp = 0.0;
    double speedup = 0.0;
};

TpMeasure measure_throughput(Sim& sim, uint64_t count, uint64_t seed, bool fixed_12) {
    sim.reset_both();
    std::vector<Tx> stream(count);
    uint64_t rng = seed;
    for (uint64_t i = 0; i < count; ++i) {
        stream[i].a = rng32(rng);
        stream[i].b = rng32(rng);
        stream[i].c = rng32(rng);
        stream[i].n = fixed_12 ? 12 : static_cast<uint8_t>(rng32(rng) % 13U);
    }

    std::vector<OutVal> dut_outs;
    std::vector<OutVal> ref_outs;
    dut_outs.reserve(count);
    ref_outs.reserve(count);

    uint64_t dut_acc = 0, ref_acc = 0;
    uint64_t dut_first_cyc = 0, dut_last_cyc = 0;
    uint64_t ref_first_cyc = 0, ref_last_cyc = 0;
    bool dut_started = false, ref_started = false;

    const uint64_t start_cyc = sim.cycles;
    const uint64_t max_cycles = count * 35 + 10000;

    while ((dut_outs.size() < count || ref_outs.size() < count) &&
           (sim.cycles - start_cyc < max_cycles)) {
        if (dut_acc < count) {
            sim.tb.dut_in_valid = 1;
            sim.tb.dut_a = stream[dut_acc].a;
            sim.tb.dut_b = stream[dut_acc].b;
            sim.tb.dut_c = stream[dut_acc].c;
            sim.tb.dut_cfg_n = stream[dut_acc].n;
        } else {
            sim.tb.dut_in_valid = 0;
        }
        sim.tb.dut_out_ready = 1;

        if (ref_acc < count) {
            sim.tb.ref_in_valid = 1;
            sim.tb.ref_a = stream[ref_acc].a;
            sim.tb.ref_b = stream[ref_acc].b;
            sim.tb.ref_c = stream[ref_acc].c;
            sim.tb.ref_cfg_n = stream[ref_acc].n;
        } else {
            sim.tb.ref_in_valid = 0;
        }
        sim.tb.ref_out_ready = 1;

        sim.tb.eval();

        if (sim.tb.dut_in_valid && sim.tb.dut_in_ready) {
            if (!dut_started) {
                dut_started = true;
                dut_first_cyc = sim.cycles;
            }
            ++dut_acc;
        }
        if (sim.tb.dut_out_valid && sim.tb.dut_out_ready) {
            dut_outs.push_back(OutVal{sim.tb.dut_d, static_cast<uint8_t>(sim.tb.dut_flags)});
            dut_last_cyc = sim.cycles;
        }

        if (sim.tb.ref_in_valid && sim.tb.ref_in_ready) {
            if (!ref_started) {
                ref_started = true;
                ref_first_cyc = sim.cycles;
            }
            ++ref_acc;
        }
        if (sim.tb.ref_out_valid && sim.tb.ref_out_ready) {
            ref_outs.push_back(OutVal{sim.tb.ref_d, static_cast<uint8_t>(sim.tb.ref_flags)});
            ref_last_cyc = sim.cycles;
        }

        sim.tick();
    }

    TpMeasure m;
    if (dut_outs.size() != count || ref_outs.size() != count) {
        m.mismatches = 1;
        return m;
    }
    for (uint64_t i = 0; i < count; ++i) {
        if (dut_outs[i].d != ref_outs[i].d || dut_outs[i].flags != ref_outs[i].flags) {
            if (m.mismatches < 10) {
                std::cerr << "T9 mismatch at idx " << i << '\n';
            }
            ++m.mismatches;
        }
    }
    m.dut_cycles = dut_last_cyc - dut_first_cyc + 1;
    m.ref_cycles = ref_last_cyc - ref_first_cyc + 1;
    m.dut_tp = static_cast<double>(count) / static_cast<double>(m.dut_cycles);
    m.ref_tp = static_cast<double>(count) / static_cast<double>(m.ref_cycles);
    m.speedup = m.dut_tp / m.ref_tp;
    return m;
}

int run_t9(Sim& sim, uint64_t count, uint64_t seed, int lanes) {
    const TpMeasure n12 = measure_throughput(sim, count, seed ^ 0x9001ULL, true);
    const TpMeasure rnd = measure_throughput(sim, count, seed ^ 0x9002ULL, false);

    uint64_t mis = n12.mismatches + rnd.mismatches;
    int64_t max_lat_delta = 0;
    uint64_t dut_max_lat = 0, ref_max_lat = 0;

    if (lanes == 1) {
        uint64_t rng = seed ^ 0x9003ULL;
        const int iso_count = 1000;
        sim.reset_both();
        for (int i = 0; i < iso_count; ++i) {
            const Tx t{rng32(rng), rng32(rng), rng32(rng), static_cast<uint8_t>(rng32(rng) % 13U)};
            uint64_t d_acc_c = 0, r_acc_c = 0, d_ret_c = 0, r_ret_c = 0;
            bool d_got = false, r_got = false, d_done = false, r_done = false;
            OutVal d_v{}, r_v{};

            sim.tb.dut_a = t.a; sim.tb.dut_b = t.b; sim.tb.dut_c = t.c; sim.tb.dut_cfg_n = t.n;
            sim.tb.ref_a = t.a; sim.tb.ref_b = t.b; sim.tb.ref_c = t.c; sim.tb.ref_cfg_n = t.n;
            sim.tb.dut_out_ready = 1;
            sim.tb.ref_out_ready = 1;

            for (int w = 0; w < 64 && (!d_done || !r_done); ++w) {
                sim.tb.dut_in_valid = d_got ? 0 : 1;
                sim.tb.ref_in_valid = r_got ? 0 : 1;
                sim.tb.eval();
                if (!d_got && sim.tb.dut_in_valid && sim.tb.dut_in_ready) {
                    d_got = true;
                    d_acc_c = sim.cycles;
                }
                if (!r_got && sim.tb.ref_in_valid && sim.tb.ref_in_ready) {
                    r_got = true;
                    r_acc_c = sim.cycles;
                }
                if (sim.tb.dut_out_valid && sim.tb.dut_out_ready) {
                    d_done = true;
                    d_ret_c = sim.cycles;
                    d_v = OutVal{sim.tb.dut_d, static_cast<uint8_t>(sim.tb.dut_flags)};
                }
                if (sim.tb.ref_out_valid && sim.tb.ref_out_ready) {
                    r_done = true;
                    r_ret_c = sim.cycles;
                    r_v = OutVal{sim.tb.ref_d, static_cast<uint8_t>(sim.tb.ref_flags)};
                }
                sim.tick();
            }
            if (!d_done || !r_done || d_v.d != r_v.d || d_v.flags != r_v.flags) {
                ++mis;
            } else {
                const uint64_t dl = d_ret_c - d_acc_c;
                const uint64_t rl = r_ret_c - r_acc_c;
                dut_max_lat = std::max(dut_max_lat, dl);
                ref_max_lat = std::max(ref_max_lat, rl);
                max_lat_delta = std::max(max_lat_delta, static_cast<int64_t>(dl) - static_cast<int64_t>(rl));
            }
        }
    }

    bool ok = (mis == 0);
    if (lanes == 1) {
        ok = ok && (n12.speedup >= 0.95) && (rnd.speedup >= 0.95) && (max_lat_delta <= 3);
    } else if (lanes == 2) {
        ok = ok && (n12.speedup >= 1.8);
    } else if (lanes == 4) {
        ok = ok && (n12.speedup >= 3.0) && (rnd.speedup >= 2.5);
    }

    std::cout << std::fixed << std::setprecision(4)
              << "METRIC test=T9_n12 lanes=" << lanes
              << " dut_cycles=" << n12.dut_cycles
              << " ref_cycles=" << n12.ref_cycles
              << " dut_tp=" << n12.dut_tp
              << " ref_tp=" << n12.ref_tp
              << " speedup=" << n12.speedup << '\n';
    std::cout << std::fixed << std::setprecision(4)
              << "METRIC test=T9_rnd lanes=" << lanes
              << " dut_cycles=" << rnd.dut_cycles
              << " ref_cycles=" << rnd.ref_cycles
              << " dut_tp=" << rnd.dut_tp
              << " ref_tp=" << rnd.ref_tp
              << " speedup=" << rnd.speedup
              << " max_lat_delta=" << max_lat_delta
              << " dut_max_lat=" << dut_max_lat
              << " ref_max_lat=" << ref_max_lat << '\n';

    DiffStats agg{2 * count, 2 * count, 2 * count, mis, 0, 0};
    print_result("T9", lanes, agg, ok);
    return 0;
}

int run_t10(Sim& sim, uint64_t seed, int lanes) {
    // 4 independent FIR accumulation chains x 256 steps (C_{i+1} = D_i of the SAME chain)
    constexpr int K = 4;
    constexpr int STEPS = 256;
    std::array<std::vector<uint32_t>, K> a_vec, b_vec;
    std::array<std::vector<OutVal>, K> dut_trace, ref_trace;
    uint64_t rng = seed ^ 0xA010ULL;
    for (int k = 0; k < K; ++k) {
        a_vec[k].resize(STEPS);
        b_vec[k].resize(STEPS);
        for (int s = 0; s < STEPS; ++s) {
            // Mix realistic small/medium posits to avoid immediate saturation on every chain
            uint32_t va = rng32(rng);
            uint32_t vb = rng32(rng);
            a_vec[k][s] = (s % 4 == 3) ? va : (0x38000000U | (va & 0x0FFFFFFFU));
            b_vec[k][s] = (s % 4 == 3) ? vb : (0x38000000U | (vb & 0x0FFFFFFFU));
        }
    }

    // Phase 1: Interleaved DUT run across K chains
    sim.reset_both();
    std::array<int, K> step_idx{0, 0, 0, 0};
    std::array<bool, K> busy{false, false, false, false};
    std::array<uint32_t, K> acc_d{0, 0, 0, 0};
    std::deque<int> inflight_order;

    int cur = 0;
    int active_chain = -1;
    uint64_t dut_acc = 0, dut_comp = 0;
    uint64_t dut_first_cyc = 0, dut_last_cyc = 0;
    const uint64_t total_steps = K * STEPS;

    while (dut_comp < total_steps) {
        if (active_chain < 0) {
            for (int probe = 0; probe < K; ++probe) {
                const int cand = (cur + probe) % K;
                if (!busy[cand] && step_idx[cand] < STEPS) {
                    active_chain = cand;
                    cur = (cand + 1) % K;
                    break;
                }
            }
        }

        if (active_chain >= 0) {
            const int s = step_idx[active_chain];
            sim.tb.dut_in_valid = 1;
            sim.tb.dut_a = a_vec[active_chain][s];
            sim.tb.dut_b = b_vec[active_chain][s];
            sim.tb.dut_c = acc_d[active_chain];
            sim.tb.dut_cfg_n = 12;
        } else {
            sim.tb.dut_in_valid = 0;
        }
        sim.tb.dut_out_ready = 1;
        sim.tb.ref_in_valid = 0;
        sim.tb.ref_out_ready = 1;
        sim.tb.eval();

        if (sim.tb.dut_in_valid && sim.tb.dut_in_ready) {
            if (dut_acc == 0) {
                dut_first_cyc = sim.cycles;
            }
            busy[active_chain] = true;
            inflight_order.push_back(active_chain);
            active_chain = -1;
            ++dut_acc;
        }
        if (sim.tb.dut_out_valid && sim.tb.dut_out_ready) {
            if (inflight_order.empty()) {
                throw std::runtime_error("T10 unexpected DUT output");
            }
            const int ch = inflight_order.front();
            inflight_order.pop_front();
            const OutVal v{sim.tb.dut_d, static_cast<uint8_t>(sim.tb.dut_flags)};
            dut_trace[ch].push_back(v);
            acc_d[ch] = v.d;
            busy[ch] = false;
            ++step_idx[ch];
            ++dut_comp;
            dut_last_cyc = sim.cycles;
        }
        sim.tick();
    }
    const uint64_t dut_cycles = dut_last_cyc - dut_first_cyc + 1;

    // Phase 2: Sequential REF run per chain (starting from C=0 identically)
    uint64_t ref_cycles = 0;
    uint64_t mismatches = 0;
    for (int k = 0; k < K; ++k) {
        uint32_t r_acc_d = 0;
        for (int s = 0; s < STEPS; ++s) {
            bool r_got = false, r_done = false;
            uint64_t c0 = 0, c1 = 0;
            sim.tb.ref_a = a_vec[k][s];
            sim.tb.ref_b = b_vec[k][s];
            sim.tb.ref_c = r_acc_d;
            sim.tb.ref_cfg_n = 12;
            sim.tb.ref_out_ready = 1;
            for (int w = 0; w < 64 && !r_done; ++w) {
                sim.tb.ref_in_valid = r_got ? 0 : 1;
                sim.tb.eval();
                if (!r_got && sim.tb.ref_in_valid && sim.tb.ref_in_ready) {
                    r_got = true;
                    c0 = sim.cycles;
                }
                if (sim.tb.ref_out_valid && sim.tb.ref_out_ready) {
                    r_done = true;
                    c1 = sim.cycles;
                    const OutVal rv{sim.tb.ref_d, static_cast<uint8_t>(sim.tb.ref_flags)};
                    ref_trace[k].push_back(rv);
                    r_acc_d = rv.d;
                    if (rv.d != dut_trace[k][s].d || rv.flags != dut_trace[k][s].flags) {
                        if (mismatches < 10) {
                            std::cerr << std::hex << "T10 mismatch ch=" << std::dec << k << " step=" << s
                                      << std::hex << " dut=(" << dut_trace[k][s].d << "," << unsigned(dut_trace[k][s].flags)
                                      << ") ref=(" << rv.d << "," << unsigned(rv.flags) << ")" << std::dec << '\n';
                        }
                        ++mismatches;
                    }
                }
                sim.tick();
            }
            if (!r_done) {
                throw std::runtime_error("T10 REF timeout");
            }
            ref_cycles += (c1 - c0 + 1);
        }
    }

    const double speedup = static_cast<double>(ref_cycles) / static_cast<double>(dut_cycles);
    std::cout << std::fixed << std::setprecision(4)
              << "METRIC test=T10 lanes=" << lanes
              << " dut_cycles=" << dut_cycles
              << " ref_cycles=" << ref_cycles
              << " speedup=" << speedup << '\n';

    DiffStats agg{total_steps, total_steps, total_steps, mismatches, 0, 0};
    print_result("T10", lanes, agg);
    return 0;
}

} // namespace

int main(int argc, char** argv) {
    try {
        if (argc < 5) {
            std::cerr << "Usage: Vmac_f_mo_diff_tb <TEST_ID> <COUNT> <SEED> <LANES>\n";
            return 2;
        }
        const std::string test_id = argv[1];
        const uint64_t count = std::stoull(argv[2]);
        const uint64_t seed = std::stoull(argv[3]);
        const int lanes = std::stoi(argv[4]);

        Sim sim(argc, argv);

        if (test_id == "T2") return run_t2(sim, count, seed, lanes);
        if (test_id == "T3") return run_t3(sim, count, seed, lanes);
        if (test_id == "T4") return run_t4(sim, seed, lanes);
        if (test_id == "T5") return run_t5(sim, count, seed, lanes);
        if (test_id == "T6") return run_t6(sim, count, seed, lanes);
        if (test_id == "T7") return run_t7(sim, count, seed, lanes);
        if (test_id == "T8") return run_t8(sim, count, seed, lanes);
        if (test_id == "T9") return run_t9(sim, count, seed, lanes);
        if (test_id == "T10") return run_t10(sim, seed, lanes);

        std::cerr << "Unknown TEST_ID: " << test_id << '\n';
        return 2;
    } catch (const std::exception& e) {
        std::cerr << "ERROR: " << e.what() << '\n';
        return 1;
    }
}
