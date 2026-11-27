// Extended Verilator driver for Plan 10 M4 applications (32-tap FIR, 128-dim NN dot product)
// Built on top of frozen mac_f_mo_diff_tb.sv (u_dut vs u_ref with cfg_ops=1) and frozen harness Sim.
#include <algorithm>
#include <cstdint>
#include <deque>
#include <fstream>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

#define main unused_diff_harness_main
#include "mac_f_mo_harness.cpp"
#undef main

namespace {

struct PairVec {
    std::vector<uint32_t> a;
    std::vector<uint32_t> b;
};

std::vector<PairVec> read_chains(const std::string& path, int chain_len) {
    std::ifstream ifs(path);
    if (!ifs.is_open()) {
        throw std::runtime_error("Cannot open input file: " + path);
    }
    std::vector<PairVec> chains;
    PairVec cur;
    std::string sa, sb;
    while (ifs >> sa >> sb) {
        cur.a.push_back(static_cast<uint32_t>(std::stoul(sa, nullptr, 16)));
        cur.b.push_back(static_cast<uint32_t>(std::stoul(sb, nullptr, 16)));
        if (static_cast<int>(cur.a.size()) == chain_len) {
            chains.push_back(std::move(cur));
            cur = PairVec{};
        }
    }
    if (!cur.a.empty()) {
        throw std::runtime_error("Partial chain remaining in " + path);
    }
    return chains;
}

} // namespace

int main(int argc, char** argv) {
    try {
        if (argc < 6) {
            std::cerr << "Usage: Vmac_f_mo_app_tb <MODE> <K> <CHAIN_LEN> <IN_HEX> <OUT_HEX>\n";
            return 2;
        }
        const std::string mode = argv[1];
        const int k_conc = std::stoi(argv[2]);
        const int chain_len = std::stoi(argv[3]);
        const std::string in_path = argv[4];
        const std::string out_path = argv[5];

        if (k_conc <= 0 || chain_len <= 0) {
            throw std::runtime_error("K and CHAIN_LEN must be positive");
        }

        const auto chains = read_chains(in_path, chain_len);
        const int n_chains = static_cast<int>(chains.size());
        if (n_chains <= 0) {
            throw std::runtime_error("No chains loaded from " + in_path);
        }

        Sim sim(argc, argv);
        sim.reset_both();

        // Phase 1: Interleave up to K concurrent active accumulation chains on u_dut
        std::vector<int> tap_idx(n_chains, 0);
        std::vector<bool> chain_busy(n_chains, false);
        std::vector<bool> chain_done(n_chains, false);
        std::vector<uint32_t> acc_d(n_chains, 0);
        std::vector<std::vector<OutVal>> dut_traces(n_chains);
        std::deque<int> inflight_order;

        std::deque<int> active_slots;
        int next_chain = 0;
        while (next_chain < n_chains && static_cast<int>(active_slots.size()) < k_conc) {
            active_slots.push_back(next_chain++);
        }

        int slot_cursor = 0;
        int selected_chain = -1;
        uint64_t total_macs = static_cast<uint64_t>(n_chains) * static_cast<uint64_t>(chain_len);
        uint64_t dut_acc = 0, dut_comp = 0;
        uint64_t first_cyc = 0, last_cyc = 0;
        const uint64_t max_cycles = total_macs * 40ULL + 10000ULL;
        const uint64_t start_cyc = sim.cycles;

        while (dut_comp < total_macs && (sim.cycles - start_cyc < max_cycles)) {
            if (selected_chain < 0 && !active_slots.empty()) {
                const int m = static_cast<int>(active_slots.size());
                for (int probe = 0; probe < m; ++probe) {
                    const int idx = (slot_cursor + probe) % m;
                    const int ch = active_slots[idx];
                    if (!chain_busy[ch] && tap_idx[ch] < chain_len) {
                        selected_chain = ch;
                        slot_cursor = (idx + 1) % m;
                        break;
                    }
                }
            }

            if (selected_chain >= 0) {
                const int t = tap_idx[selected_chain];
                sim.tb.dut_in_valid = 1;
                sim.tb.dut_a = chains[selected_chain].a[t];
                sim.tb.dut_b = chains[selected_chain].b[t];
                sim.tb.dut_c = acc_d[selected_chain];
                sim.tb.dut_cfg_n = 12;
            } else {
                sim.tb.dut_in_valid = 0;
            }
            sim.tb.dut_out_ready = 1;
            sim.tb.ref_in_valid = 0;
            sim.tb.ref_out_ready = 1;
            sim.tb.eval();

            if (sim.tb.dut_in_valid && sim.tb.dut_in_ready) {
                if (dut_acc == 0) first_cyc = sim.cycles;
                chain_busy[selected_chain] = true;
                inflight_order.push_back(selected_chain);
                selected_chain = -1;
                ++dut_acc;
            }
            if (sim.tb.dut_out_valid && sim.tb.dut_out_ready) {
                if (inflight_order.empty()) {
                    throw std::runtime_error("Unexpected DUT output with empty inflight_order");
                }
                const int ch = inflight_order.front();
                inflight_order.pop_front();
                const OutVal ov{sim.tb.dut_d, static_cast<uint8_t>(sim.tb.dut_flags)};
                dut_traces[ch].push_back(ov);
                acc_d[ch] = ov.d;
                chain_busy[ch] = false;
                ++tap_idx[ch];
                ++dut_comp;
                last_cyc = sim.cycles;

                if (tap_idx[ch] == chain_len) {
                    chain_done[ch] = true;
                    auto it = std::find(active_slots.begin(), active_slots.end(), ch);
                    if (it != active_slots.end()) {
                        active_slots.erase(it);
                    }
                    if (next_chain < n_chains) {
                        active_slots.push_back(next_chain++);
                    }
                    if (!active_slots.empty()) {
                        slot_cursor %= static_cast<int>(active_slots.size());
                    } else {
                        slot_cursor = 0;
                    }
                }
            }
            sim.tick();
        }
        if (dut_comp != total_macs) {
            throw std::runtime_error("DUT timeout before completing all chains");
        }
        const uint64_t dut_cycles = last_cyc - first_cyc + 1;

        // Phase 2: Sequential REF (posit_mac_f, cfg_ops=1) verifying every single tap
        uint64_t ref_cycles = 0;
        uint64_t mismatches = 0;
        for (int ch = 0; ch < n_chains; ++ch) {
            uint32_t r_acc = 0;
            for (int t = 0; t < chain_len; ++t) {
                bool r_got = false, r_done = false;
                uint64_t c0 = 0, c1 = 0;
                sim.tb.ref_a = chains[ch].a[t];
                sim.tb.ref_b = chains[ch].b[t];
                sim.tb.ref_c = r_acc;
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
                        r_acc = rv.d;
                        const OutVal dv = dut_traces[ch][t];
                        if (rv.d != dv.d || rv.flags != dv.flags) {
                            if (mismatches < 10) {
                                std::cerr << "APP_MISMATCH mode=" << mode << " ch=" << ch << " tap=" << t
                                          << std::hex << " dut=(" << dv.d << "," << unsigned(dv.flags)
                                          << ") ref=(" << rv.d << "," << unsigned(rv.flags) << ")" << std::dec << '\n';
                            }
                            ++mismatches;
                        }
                    }
                    sim.tick();
                }
                if (!r_done) {
                    throw std::runtime_error("REF timeout");
                }
                ref_cycles += (c1 - c0 + 1);
            }
        }

        std::ofstream ofs(out_path);
        if (!ofs.is_open()) {
            throw std::runtime_error("Cannot open OUT_HEX: " + out_path);
        }
        for (int ch = 0; ch < n_chains; ++ch) {
            const OutVal& last = dut_traces[ch].back();
            ofs << std::hex << std::nouppercase << std::setfill('0')
                << std::setw(8) << last.d << ' ' << std::setw(2) << unsigned(last.flags) << '\n';
        }
        ofs.close();

        const bool ok = (mismatches == 0);
        std::cout << "APP_RESULT mode=" << mode
                  << " lanes=4"
                  << " k=" << k_conc
                  << " chains=" << n_chains
                  << " chain_len=" << chain_len
                  << " total_macs=" << total_macs
                  << " dut_cycles=" << dut_cycles
                  << " ref_cycles=" << ref_cycles
                  << " mismatches=" << mismatches
                  << " " << (ok ? "PASS" : "FAIL") << '\n';
        return ok ? 0 : 1;
    } catch (const std::exception& e) {
        std::cerr << "ERROR: " << e.what() << '\n';
        return 1;
    }
}
