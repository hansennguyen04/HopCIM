// HopCIM: MLPerf Tiny's published anomaly detection network (ad01_int8.tflite, ten fully connected layers, unchanged) on the CIM with cim_gseq's
// dense mode, in three parts of at most 128 weight tiles (docs/AD_BOARD_GATES.md): d0-d3, d4-d8, d9. The results of one part are the inputs of the next.
// Weights: 17 chunks of 16 KiB. On the board the debugger writes each one into ad_buf while the program is stopped at ad_chunk_wait
// (board/board_ad.sh); in the simulator they lie above the board's memory, and ad_cfg.weights, set in the memory image, says so. Same program file.
// The weights cannot be read back, so after loading a part every tile is run once with all inputs at 1 and its 16 column sums are compared.
// Each part is run with 1, 2, .. n of its layers on every window: every layer's bytes are compared, and the cycles go -> interrupt (the endpoint's
// CYCLES counter) are printed next to the prediction, which counts go -> done.
// Needs a bitstream with use_cim_net2 and use_cim_dense. Data: model/gen_ad_board.py.

#include <stdio.h>
#include <stdarg.h>
#include <stdint.h>
#include <stdlib.h>
#include "csr.h"
#include "rv_plic.h"
#include "uart.h"
#include "core_v_mini_mcu.h"
#include "x-heep.h"
#include "../../../hw/ip/hopcim/sw/cim.h"
#include "advec.h"

#define CHUNK_TILES 16
#define FIRST 9u                                      // cycles for fetching a run's first record (model/ad_prediction.json)

volatile struct { uint32_t weights, baud, fault; } ad_cfg = {0u, 9600u, 0u};       // the simulator's memory image changes these three words only
volatile uint32_t ad_buf[CHUNK_TILES * 256];          // one chunk of weights
volatile uint32_t ad_chunk;                           // the chunk the program waits for

__attribute__((noipa)) void ad_chunk_wait(void) { asm volatile("nop"); }           // breakpoint of board/board_ad.sh

static uart_t uart;
static void say(const char *f, ...) {                 // X-HEEP's printf sets the UART back to 9600 baud on every call
    static char b[160];
    va_list a;
    va_start(a, f);
    int n = vsnprintf(b, sizeof b, f, a);
    va_end(a);
    if (n > 0) uart_write(&uart, (const uint8_t *)b, (size_t)(n < (int)sizeof b ? n : (int)sizeof b - 1));
}

static inline uint32_t wall(void) { return CIM_REG(CIM_CYCLES); }
static volatile int net_irq;
static volatile uint32_t t_irq;

static void net_irq_handler(uint32_t id) {
    (void)id;
    t_irq = wall();
    CIM_REG(CIM_NET_STATUS) = CIM_NET_DONE;           // W1C: drop the level interrupt before complete
    net_irq = 1;
}

static void sleep_until_done(void) {                  // race-free: WFI wakes on a pending enabled interrupt even with MIE = 0
    CSR_CLEAR_BITS(CSR_REG_MSTATUS, 0x8);
    while (!net_irq) {
        asm volatile("wfi");
        CSR_SET_BITS(CSR_REG_MSTATUS, 0x8);
        CSR_CLEAR_BITS(CSR_REG_MSTATUS, 0x8);
    }
    CSR_SET_BITS(CSR_REG_MSTATUS, 0x8);
}

// the only place a run is started, for every part and length: cycles from the go write to the interrupt handler
__attribute__((noipa)) static uint32_t run_net(uint32_t ctrl) {
    net_irq = 0;
    uint32_t w_go = wall();
    CIM_REG(CIM_NET_CTRL) = ctrl;
    sleep_until_done();
    return t_irq - w_go;
}

// layer l reads ACT bank l % 2 and writes the other one
static inline uint32_t act(int bank, int byte) { return CIM_BASE + 0x10000u + (uint32_t)bank * 0x4000u + (uint32_t)byte; }

// load the weights of layers l0 .. l1 - 1 into tiles 0 .., then check every tile's column sums; returns the number of wrong sums
static int load_part(int l0, int l1, uint32_t *chunk) {
    int t0 = AD_L[l0].tile0, n = AD_L[l1 - 1].tile0 + AD_L[l1 - 1].tiles - t0, bad = 0;
    for (int t = 0; t < n; t += CHUNK_TILES, (*chunk)++) {
        for (int i = 0; i < CHUNK_TILES * 256; i++) ad_buf[i] = 0x5A5A5A5Au;       // a chunk that never arrives must not pass
        if (ad_cfg.weights) {
            const volatile uint32_t *s = (const volatile uint32_t *)(uintptr_t)(ad_cfg.weights + *chunk * CHUNK_TILES * 1024u);
            for (int i = 0; i < CHUNK_TILES * 256; i++) ad_buf[i] = s[i];
        } else {
            ad_chunk = *chunk;
            ad_chunk_wait();
        }
        for (int k = 0; k < CHUNK_TILES && t + k < n; k++)
            for (int i = 0; i < 256; i++) (&CIM_REG(CIM_W(t + k, 0, 0)))[i] = ad_buf[k * 256 + i];
    }
    for (int r = 0; r < CIM_ROWS; r++) CIM_REG(CIM_X(r)) = 1u;
    for (int t = 0; t < n; t++) {
        cim_go((unsigned)t, 2, 0);
        cim_sync();
        for (int c = 0; c < CIM_COLS; c++) bad += cim_result((unsigned)c) != AD_SUM[t0 + t][c];
    }
    if (ad_cfg.fault && l0 == 0) {                    // gate BT3, simulator only: after the check, flip one weight bit (tile 112 = d3's first, row 5, column 3)
        uint32_t w = ad_cfg.weights + 112u * 1024u + 5u * 16u;
        CIM_REG(CIM_W(112, 5, 0)) = CIM_REG(w) ^ 0x40000000u;
    }
    // parameters and records, with tiles and entries counted from this part's first
    uint32_t e = 0;
    for (int l = l0; l < l1; l++) {
        const ad_layer_t *p = &AD_L[l];
        uint32_t e0 = e;
        for (int i = 0; i < p->n_out; i++, e++) {
            CIM_REG(CIM_NET_BANK) = e >> 9;
            CIM_REG(CIM_NET_PARAM(e & 511u, 0)) = (uint32_t)AD_BIAS[p->bias0 + i];
            CIM_REG(CIM_NET_PARAM(e & 511u, 1)) = p->q;
            CIM_REG(CIM_NET_PARAM(e & 511u, 2)) = p->e;
        }
        e = e0 + 16u * p->c;
        for (int w = 0; w < 8; w++)
            CIM_REG(CIM_NET_DESC(l - l0, w)) = w == 6 ? (p->d[6] & 0x7Fu) | (uint32_t)(p->tile0 - t0) << 7 | (e0 >> 4) << 16 : p->d[w];
    }
    CIM_REG(CIM_NET_BANK) = 0;
    return bad;
}

static int8_t carry[AD_NWIN][640] __attribute__((aligned(4)));                     // the input of the next part: results read from the hardware

int main(void) {
    uart.base_addr = mmio_region_from_addr((uintptr_t)UART_START_ADDRESS);
    uart.baudrate = ad_cfg.baud;
    uart.clk_freq_hz = REFERENCE_CLOCK_Hz;
    uart.nco = (uint32_t)((((uint64_t)ad_cfg.baud * 16u) << 16) / REFERENCE_CLOCK_Hz);
    if (uart_init(&uart) != kErrorOk) return EXIT_FAILURE;
    say("\nHopCIM ad: %d windows, %d layers in 3 parts, %d tiles%s\n", AD_NWIN, AD_NLAYER, AD_NTILE, ad_cfg.weights ? " (simulator)" : "");
    cim_init();
    CSR_SET_BITS(CSR_REG_MSTATUS, 0x8);
    CSR_SET_BITS(CSR_REG_MIE, 1u << 11);
    if (plic_Init() || plic_irq_set_priority(EXT_INTR_3, 1) || plic_irq_set_enabled(EXT_INTR_3, kPlicToggleEnabled)) {
        say("PLIC setup failed\ndone\n");
        return EXIT_FAILURE;
    }
    plic_assign_external_irq_handler(EXT_INTR_3, &net_irq_handler);
    CIM_REG(CIM_IRQ_EN) = CIM_IRQ_SEQ;
    CIM_REG(CIM_NET_DBG) = 1;                         // the ACT window is the second network's

    uint32_t chunk = 0, kmin = ~0u, kmax = 0;
    int wrong = 0, lost = 0, runs = 0, values = 0;
    const uint32_t *in = (const uint32_t *)(const void *)AD_WIN;
    for (int p = 0; p < 3; p++) {
        int l0 = AD_PART[p].l0, l1 = AD_PART[p].l1, bad = load_part(l0, l1, &chunk);
        say("part %d: layers d%d..d%d, %d tiles, %d wrong column sums\n", p + 1, l0, l1 - 1,
            AD_L[l1 - 1].tile0 + AD_L[l1 - 1].tiles - AD_L[l0].tile0, bad);
        if (bad) {
            say("HopCIM ad: LOADING FAULT, not a result\ndone\n");
            return EXIT_FAILURE;
        }
        uint32_t pred = FIRST;
        for (int l = l0; l < l1; l++) {
            const ad_layer_t *q = &AD_L[l];
            uint32_t cmin = ~0u, cmax = 0;
            int w0 = wrong;
            pred += q->pred;
            for (int k = 0; k < AD_NWIN; k++) {
                for (int i = 0; i < AD_L[l0].n_in; i += 4) CIM_REG(act(l0 & 1, i)) = in[k * 160 + i / 4];      // layer 2 of a run overwrites it
                uint32_t c = run_net(0x80000000u | (uint32_t)(l - l0 + 1));
                lost += (CIM_REG(CIM_NET_STATUS) & 0x4u) != 0;
                for (int i = 0; i < q->n_out; i += 4) {
                    union { uint32_t w; int8_t b[4]; } d;
                    d.w = CIM_REG(act(1 - (l & 1), i));
                    for (int j = 0; j < 4; j++) wrong += d.b[j] != AD_EXP[k][q->exp0 + i + j];
                    if (p < 2 && l == l1 - 1) ((uint32_t *)(void *)carry[k])[i / 4] = d.w;      // window k's old input is not needed any more
                }
                values += q->n_out;
                runs++;
                if (c < cmin) cmin = c;
                if (c > cmax) cmax = c;
            }
            if (cmin - pred < kmin) kmin = cmin - pred;
            if (cmax - pred > kmax) kmax = cmax - pred;
            say("run d%d..d%d: %u..%u cycles, predicted %u, K %d..%d; d%d %d wrong bytes\n", l0, l, (unsigned)cmin, (unsigned)cmax, (unsigned)pred,
                (int)(cmin - pred), (int)(cmax - pred), l, wrong - w0);
        }
        in = (const uint32_t *)(const void *)carry;
    }
    say("%d values compared, %d wrong; %d runs, %d lost results; cycles - prediction: %d..%d\n", values, wrong, runs, lost, (int)kmin, (int)kmax);
    say("HopCIM ad: %s\ndone\n", !wrong && !lost && kmin == kmax ? "-> PASS" : "-> FAIL");
    return wrong || lost || kmin != kmax ? EXIT_FAILURE : EXIT_SUCCESS;
}
