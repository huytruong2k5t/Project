#include <cstdint>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <random>
#include <sstream>
#include <string>
#include <vector>

#include "posit_mac_full_term.hpp"

namespace {

struct VecEntry {
    uint32_t a;
    uint32_t b;
    uint32_t c;
    uint32_t n;
    uint32_t d;
    uint32_t flags;
};

uint32_t rand_posit(std::mt19937& rng) {
    if ((rng() & 1u) == 0u) {
        return rng();
    }
    // Moderate-scale posit(32,3): regime length 1..6, random sign/es/fraction.
    const uint32_t reg_len = 1u + (rng() % 6u);
    const bool reg_pos = (rng() & 1u) != 0u;
    const uint32_t tail_len = 31u - (reg_len + 1u);
    const uint32_t tail = rng() & ((tail_len == 32u) ? 0xFFFFFFFFu : ((1u << tail_len) - 1u));
    uint32_t mag = 0u;
    if (reg_pos) {
        const uint32_t ones = ((1u << reg_len) - 1u) << (31u - reg_len);
        mag = ones | tail;
    } else {
        const uint32_t bit = 1u << (31u - reg_len - 1u);
        mag = bit | tail;
    }
    mag &= 0x7FFFFFFFu;
    if (mag == 0u) {
        mag = 0x40000000u;
    }
    return (rng() & 1u) ? (0u - mag) : mag;
}

VecEntry eval_vec(uint32_t a, uint32_t b, uint32_t c, uint32_t n) {
    const auto res = full_term32::mac(a, b, c, full_term32::Config{true, n, 1u}, true);
    return VecEntry{a, b, c, n, res.bits, static_cast<uint32_t>(res.flags & 0x1Fu)};
}

void write_c_array(std::ofstream& out, const char* name, const std::vector<VecEntry>& vecs) {
    out << "static const posit_vec_t " << name << "[" << vecs.size() << "] = {\n";
    for (size_t i = 0; i < vecs.size(); ++i) {
        const auto& v = vecs[i];
        out << "    {0x" << std::hex << std::setfill('0') << std::setw(8) << v.a
            << "u, 0x" << std::setw(8) << v.b
            << "u, 0x" << std::setw(8) << v.c
            << "u, " << std::dec << v.n
            << "u, 0x" << std::hex << std::setfill('0') << std::setw(8) << v.d
            << "u, 0x" << std::setw(2) << v.flags << "u}";
        if (i + 1 < vecs.size()) {
            out << ",";
        }
        out << "\n";
    }
    out << "};\n\n" << std::dec;
}

void write_hex_entries(std::ofstream& out, const std::vector<VecEntry>& vecs) {
    for (const auto& v : vecs) {
        out << std::hex << std::setfill('0')
            << std::setw(8) << v.a << ' '
            << std::setw(8) << v.b << ' '
            << std::setw(8) << v.c << ' '
            << std::setw(1) << v.n << ' '
            << std::setw(8) << v.d << ' '
            << std::setw(2) << v.flags << '\n';
    }
    out << std::dec;
}

}  // namespace

int main(int argc, char** argv) {
    uint32_t seed = 20261129u;
    std::filesystem::path out_dir = ".";

    if (argc >= 2) {
        seed = static_cast<uint32_t>(std::strtoul(argv[1], nullptr, 0));
    }
    if (argc >= 3) {
        out_dir = argv[2];
    }
    std::filesystem::create_directories(out_dir);

    std::mt19937 rng(seed);

    std::vector<VecEntry> corner;
    corner.reserve(700);

    // Explicit first entry: 1.0 * 1.0 + 1.0 (used by S2)
    corner.push_back(eval_vec(0x40000000u, 0x40000000u, 0x40000000u, 12u));

    // Exhaustive 8x8x8 special-value corner matrix at n=12
    const uint32_t specials[8] = {
        0x00000000u,  // 0
        0x80000000u,  // NaR
        0x7FFFFFFFu,  // +maxpos
        0x80000001u,  // -maxpos
        0x00000001u,  // +minpos
        0xFFFFFFFFu,  // -minpos
        0x40000000u,  // +1.0
        0xC0000000u   // -1.0
    };
    for (uint32_t a : specials) {
        for (uint32_t b : specials) {
            for (uint32_t c : specials) {
                corner.push_back(eval_vec(a, b, c, 12u));
            }
        }
    }

    // Exact/near cancellation cases: c = -prod(a, b)
    for (unsigned i = 0; i < 64u; ++i) {
        const uint32_t a = rand_posit(rng);
        const uint32_t b = rand_posit(rng);
        const auto prod = full_term32::mac(a, b, 0u, full_term32::Config{true, 12u, 1u}, true);
        if (prod.bits != 0u && prod.bits != full_term32::NAR) {
            const uint32_t c = 0u - prod.bits;
            corner.push_back(eval_vec(a, b, c, 12u));
        } else {
            corner.push_back(eval_vec(0x40000000u, 0xC0000000u, 0x40000000u, 12u));
        }
    }
    const uint32_t cancel_ns[3] = {0u, 4u, 8u};
    for (unsigned n : cancel_ns) {
        for (unsigned i = 0; i < 6u; ++i) {
            const uint32_t a = rand_posit(rng);
            const uint32_t b = rand_posit(rng);
            const auto prod = full_term32::mac(a, b, 0u, full_term32::Config{true, n, 1u}, true);
            const uint32_t c = (prod.bits != 0u && prod.bits != full_term32::NAR)
                                   ? (0u - prod.bits)
                                   : 0xC0000000u;
            corner.push_back(eval_vec(a, b, c, n));
        }
    }

    // Targeted near-boundary and rich-fraction cases across n=0,1,6,12
    const uint32_t rich[8] = {
        0x7F000000u, 0x81000000u, 0x01000000u, 0xFF000000u,
        0x40000001u, 0x55555555u, 0x2AAAAAAAu, 0x4AAAAAABu
    };
    const uint32_t rich_ns[4] = {0u, 1u, 6u, 12u};
    for (unsigned ni = 0; ni < 4u; ++ni) {
        for (unsigned i = 0; i < 8u; ++i) {
            const uint32_t a = rich[i];
            const uint32_t b = rich[(i * 3u + ni) & 7u];
            const uint32_t c = rich[(i * 5u + 1u) & 7u];
            corner.push_back(eval_vec(a, b, 0u, rich_ns[ni]));
            corner.push_back(eval_vec(a, b, c, rich_ns[ni]));
        }
    }

    // RAND_N12: 10000 random vectors at n=12
    constexpr size_t kRandN12Count = 10000;
    std::vector<VecEntry> rand_n12;
    rand_n12.reserve(kRandN12Count);
    for (size_t i = 0; i < kRandN12Count; ++i) {
        rand_n12.push_back(eval_vec(rand_posit(rng), rand_posit(rng), rand_posit(rng), 12u));
    }

    // SWEEP_N: 13 x 500 = 6500 random vectors (n = 0..12)
    constexpr size_t kSweepPerN = 500;
    std::vector<VecEntry> sweep_n;
    sweep_n.reserve(13u * kSweepPerN);
    for (uint32_t n = 0; n <= 12u; ++n) {
        for (size_t i = 0; i < kSweepPerN; ++i) {
            sweep_n.push_back(eval_vec(rand_posit(rng), rand_posit(rng), rand_posit(rng), n));
        }
    }

    const size_t total_count = corner.size() + rand_n12.size() + sweep_n.size();

    // 1. Emit test_vectors.h
    {
        std::ofstream hdr(out_dir / "test_vectors.h");
        if (!hdr) {
            std::cerr << "ERROR: cannot open test_vectors.h for writing\n";
            return 1;
        }
        hdr << "#ifndef ZYNQ_MINI_TEST_VECTORS_H\n"
            << "#define ZYNQ_MINI_TEST_VECTORS_H\n\n"
            << "#include <stdint.h>\n\n"
            << "#define VEC_SEED " << seed << "u\n"
            << "#define VEC_CORNER_COUNT " << corner.size() << "u\n"
            << "#define VEC_RAND_N12_COUNT " << rand_n12.size() << "u\n"
            << "#define VEC_SWEEP_N_COUNT " << sweep_n.size() << "u\n"
            << "#define VEC_SWEEP_PER_N " << kSweepPerN << "u\n\n"
            << "typedef struct {\n"
            << "    uint32_t a;\n"
            << "    uint32_t b;\n"
            << "    uint32_t c;\n"
            << "    uint32_t n;\n"
            << "    uint32_t d;\n"
            << "    uint32_t flags;\n"
            << "} posit_vec_t;\n\n";
        write_c_array(hdr, "VEC_CORNER", corner);
        write_c_array(hdr, "VEC_RAND_N12", rand_n12);
        write_c_array(hdr, "VEC_SWEEP_N", sweep_n);
        hdr << "#endif\n";
    }

    // 2. Emit test_vectors.hex
    {
        std::ofstream hex(out_dir / "test_vectors.hex");
        if (!hex) {
            std::cerr << "ERROR: cannot open test_vectors.hex for writing\n";
            return 1;
        }
        write_hex_entries(hex, corner);
        write_hex_entries(hex, rand_n12);
        write_hex_entries(hex, sweep_n);
    }

    // 3. Emit test_vectors_meta.svh
    {
        const auto& s2 = corner[0];
        std::ofstream svh(out_dir / "test_vectors_meta.svh");
        if (!svh) {
            std::cerr << "ERROR: cannot open test_vectors_meta.svh for writing\n";
            return 1;
        }
        svh << "`ifndef TEST_VECTORS_META_SVH\n"
            << "`define TEST_VECTORS_META_SVH\n"
            << "`define VEC_CORNER_COUNT " << corner.size() << "\n"
            << "`define VEC_RAND_N12_COUNT " << rand_n12.size() << "\n"
            << "`define VEC_SWEEP_N_COUNT " << sweep_n.size() << "\n"
            << "`define VEC_SWEEP_PER_N " << kSweepPerN << "\n"
            << "`define VEC_TOTAL_COUNT " << total_count << "\n"
            << "`define VEC_S2_EXP_D 32'h" << std::hex << std::setfill('0') << std::setw(8) << s2.d << "\n"
            << "`define VEC_S2_EXP_FLAGS 5'h" << std::setw(2) << s2.flags << std::dec << "\n"
            << "`endif\n";
    }

    std::cout << "GEN_VECTORS seed=" << seed
              << " corner=" << corner.size()
              << " rand_n12=" << rand_n12.size()
              << " sweep_n=" << sweep_n.size()
              << " total=" << total_count << '\n';
    return 0;
}
