#include <stdint.h>
#include "platform.h"
#include "xil_io.h"
#include "xil_printf.h"
#include "xparameters.h"
#include "test_vectors.h"

#ifdef XPAR_POSIT_MAC_AXI_TOP_0_BASEADDR
#define MAC_BASE ((uint32_t)XPAR_POSIT_MAC_AXI_TOP_0_BASEADDR)
#else
#define MAC_BASE 0x43C00000u
#endif

#define REG_ID        0x00u
#define REG_CTRL      0x04u
#define REG_STATUS    0x08u
#define REG_A         0x0Cu
#define REG_B         0x10u
#define REG_C         0x14u
#define REG_CFG_N     0x18u
#define REG_RES_D     0x1Cu
#define REG_RES_FLAGS 0x20u
#define REG_CNT_IN    0x24u
#define REG_CNT_OUT   0x28u
#define REG_LAT_LAST  0x2Cu

#define CTRL_PUSH     (1u << 0)
#define CTRL_SOFT_RST (1u << 1)
#define CTRL_POP      (1u << 2)
#define CTRL_CLR_CNT  (1u << 3)

#define ST_PENDING         (1u << 0)
#define ST_IN_READY        (1u << 1)
#define ST_FIFO_EMPTY      (1u << 2)
#define ST_FIFO_FULL       (1u << 3)
#define ST_PUSH_ERR        (1u << 4)
#define ST_POP_ERR         (1u << 5)
#define ST_CORE_RST_ACTIVE (1u << 6)
#define ST_FIFO_CNT(s)     (((s) >> 8) & 0x1Fu)

#define POLL_LIMIT 200000u

static inline uint32_t mac_rd(uint32_t off) {
    return Xil_In32(MAC_BASE + off);
}

static inline void mac_wr(uint32_t off, uint32_t val) {
    Xil_Out32(MAC_BASE + off, val);
}

static int wait_status_clear(uint32_t mask, uint32_t *st_out) {
    for (uint32_t i = 0; i < POLL_LIMIT; ++i) {
        uint32_t st = mac_rd(REG_STATUS);
        if ((st & mask) == 0u) {
            if (st_out) *st_out = st;
            return 0;
        }
    }
    if (st_out) *st_out = mac_rd(REG_STATUS);
    return -1;
}

static void soft_reset_core(void) {
    mac_wr(REG_CTRL, CTRL_SOFT_RST);
    wait_status_clear(ST_CORE_RST_ACTIVE, NULL);
}

static int push_tx(uint32_t a, uint32_t b, uint32_t c, uint32_t n, int write_n) {
    mac_wr(REG_A, a);
    mac_wr(REG_B, b);
    mac_wr(REG_C, c);
    if (write_n) {
        mac_wr(REG_CFG_N, n & 0xFu);
    }
    mac_wr(REG_CTRL, CTRL_PUSH);
    return wait_status_clear(ST_PENDING, NULL);
}

static int pop_and_check(const char *set_name, uint32_t idx, const posit_vec_t *v,
                         uint32_t *mismatch_prints) {
    uint32_t st = 0;
    if (wait_status_clear(ST_FIFO_EMPTY, &st) != 0) {
        if (*mismatch_prints < 10u) {
            xil_printf("MISMATCH set=%s idx=%u a=%08x b=%08x c=%08x n=%u got=TIMEOUT exp=%08x gf=%02x ef=%02x\r\n",
                       set_name, (unsigned)idx, v->a, v->b, v->c, (unsigned)v->n,
                       v->d, (unsigned)st, (unsigned)v->flags);
            (*mismatch_prints)++;
        }
        return -1;
    }
    uint32_t got_d = mac_rd(REG_RES_D);
    uint32_t got_f = mac_rd(REG_RES_FLAGS) & 0x1Fu;
    mac_wr(REG_CTRL, CTRL_POP);
    if (got_d != v->d || got_f != (v->flags & 0x1Fu)) {
        if (*mismatch_prints < 10u) {
            xil_printf("MISMATCH set=%s idx=%u a=%08x b=%08x c=%08x n=%u got=%08x exp=%08x gf=%02x ef=%02x\r\n",
                       set_name, (unsigned)idx, v->a, v->b, v->c, (unsigned)v->n,
                       got_d, v->d, (unsigned)got_f, (unsigned)v->flags);
            (*mismatch_prints)++;
        }
        return -1;
    }
    return 0;
}

static uint32_t run_single_set(const char *name, const posit_vec_t *vecs, uint32_t count,
                               int fixed_n, uint32_t *mismatch_prints) {
    uint32_t fails = 0;
    if (fixed_n >= 0) {
        mac_wr(REG_CFG_N, (uint32_t)fixed_n & 0xFu);
    }
    for (uint32_t i = 0; i < count; ++i) {
        if (push_tx(vecs[i].a, vecs[i].b, vecs[i].c, vecs[i].n, fixed_n < 0) != 0) {
            fails++;
            if (*mismatch_prints < 10u) {
                xil_printf("MISMATCH set=%s idx=%u a=%08x b=%08x c=%08x n=%u got=PUSH_TO exp=%08x gf=00 ef=%02x\r\n",
                           name, (unsigned)i, vecs[i].a, vecs[i].b, vecs[i].c,
                           (unsigned)vecs[i].n, vecs[i].d, (unsigned)vecs[i].flags);
                (*mismatch_prints)++;
            }
            continue;
        }
        if (pop_and_check(name, i, &vecs[i], mismatch_prints) != 0) {
            fails++;
        }
    }
    return fails;
}

int main(void) {
    init_platform();

    uint32_t total_checks = 0;
    uint32_t total_fails  = 0;
    uint32_t mismatch_prints = 0;

    soft_reset_core();

    // H1: ID check
    uint32_t id = mac_rd(REG_ID);
    total_checks++;
    if (id == 0x504D4134u) {
        xil_printf("H1 ID=0x%08x PASS\r\n", (unsigned)id);
    } else {
        total_fails++;
        xil_printf("H1 ID=0x%08x FAIL\r\n", (unsigned)id);
    }

    // H2: CORNER set
    uint32_t h2_fail = run_single_set("H2", VEC_CORNER, VEC_CORNER_COUNT, -1, &mismatch_prints);
    total_checks += VEC_CORNER_COUNT;
    total_fails  += h2_fail;
    xil_printf("H2 total=%u fail=%u\r\n", (unsigned)VEC_CORNER_COUNT, (unsigned)h2_fail);

    // H3: RAND_N12 set
    uint32_t h3_fail = run_single_set("H3", VEC_RAND_N12, VEC_RAND_N12_COUNT, 12, &mismatch_prints);
    total_checks += VEC_RAND_N12_COUNT;
    total_fails  += h3_fail;
    xil_printf("H3 total=%u fail=%u\r\n", (unsigned)VEC_RAND_N12_COUNT, (unsigned)h3_fail);

    // H4: SWEEP_N (k = 0..12, 500 per level)
    for (uint32_t k = 0; k <= 12u; ++k) {
        const posit_vec_t *slice = &VEC_SWEEP_N[k * VEC_SWEEP_PER_N];
        uint32_t h4_fail = run_single_set("H4", slice, VEC_SWEEP_PER_N, (int)k, &mismatch_prints);
        total_checks += VEC_SWEEP_PER_N;
        total_fails  += h4_fail;
        xil_printf("H4 n=%u total=%u fail=%u\r\n", (unsigned)k, (unsigned)VEC_SWEEP_PER_N, (unsigned)h4_fail);
    }

    // H5: Single LAT_LAST reference (matching S8 index 300) + 100x16 burst + 24 backpressure
    soft_reset_core();
    uint32_t h5_fail = 0;
    uint32_t h5_checks = 0;
    uint32_t single_lat = 0;
    mac_wr(REG_CFG_N, 12u);
    if (push_tx(VEC_RAND_N12[300].a, VEC_RAND_N12[300].b, VEC_RAND_N12[300].c, 12u, 0) != 0 ||
        pop_and_check("H5_LAT", 300u, &VEC_RAND_N12[300], &mismatch_prints) != 0) {
        h5_fail++;
    } else {
        single_lat = mac_rd(REG_LAT_LAST);
    }
    h5_checks++;

    mac_wr(REG_CTRL, CTRL_CLR_CNT);
    for (uint32_t iter = 0; iter < 100u; ++iter) {
        uint32_t base = (iter * 16u) % (VEC_RAND_N12_COUNT - 16u);
        for (uint32_t j = 0; j < 16u; ++j) {
            const posit_vec_t *v = &VEC_RAND_N12[base + j];
            if (push_tx(v->a, v->b, v->c, 12u, 0) != 0) {
                h5_fail++;
            }
        }
        for (uint32_t j = 0; j < 16u; ++j) {
            const posit_vec_t *v = &VEC_RAND_N12[base + j];
            if (pop_and_check("H5_BURST16", base + j, v, &mismatch_prints) != 0) {
                h5_fail++;
            }
            h5_checks++;
        }
    }

    // Backpressure: 24 PUSH without POP -> verify fifo_full=1, then pop all 24
    for (uint32_t j = 0; j < 24u; ++j) {
        const posit_vec_t *v = &VEC_RAND_N12[100u + j];
        if (push_tx(v->a, v->b, v->c, 12u, 0) != 0) {
            h5_fail++;
        }
    }
    int full_seen = 0;
    for (uint32_t poll = 0; poll < POLL_LIMIT; ++poll) {
        uint32_t st = mac_rd(REG_STATUS);
        if ((st & ST_FIFO_FULL) && (ST_FIFO_CNT(st) == 16u)) {
            full_seen = 1;
            break;
        }
    }
    h5_checks++;
    if (!full_seen) {
        h5_fail++;
    }
    for (uint32_t j = 0; j < 24u; ++j) {
        const posit_vec_t *v = &VEC_RAND_N12[100u + j];
        if (pop_and_check("H5_BP24", 100u + j, v, &mismatch_prints) != 0) {
            h5_fail++;
        }
        h5_checks++;
    }

    uint32_t cnt_in  = mac_rd(REG_CNT_IN);
    uint32_t cnt_out = mac_rd(REG_CNT_OUT);
    h5_checks++;
    if (cnt_in != cnt_out || cnt_in != 1624u) {
        h5_fail++;
    }
    total_checks += h5_checks;
    total_fails  += h5_fail;
    xil_printf("H5 fail=%u cnt_in=%u cnt_out=%u lat_last=%u\r\n",
               (unsigned)h5_fail, (unsigned)cnt_in, (unsigned)cnt_out, (unsigned)single_lat);

    // H6: Summary
    uint32_t total_pass = (total_checks >= total_fails) ? (total_checks - total_fails) : 0u;
    xil_printf("HW_RESULT total=%u pass=%u fail=%u\r\n",
               (unsigned)total_checks, (unsigned)total_pass, (unsigned)total_fails);
    xil_printf("HW_DONE\r\n");

    cleanup_platform();
    return 0;
}
