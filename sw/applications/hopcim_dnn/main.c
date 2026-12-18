// HopCIM: the fourth network, ARM ML-Zoo's DNN-S keyword spotting network (dnn_s_quantized.tflite, four fully connected layers
// 250 -> 144 -> 144 -> 144 -> 12, unchanged), on the CIM with cim_gseq's dense mode and the program the flow wrote (model/hopcim_flow.py --emit;
// docs/NET4_GATES.md, gate N7). The flow's four files (weight tiles, parameter entries, layer records, network table) are in net4vec.h word for
// word and are written to the endpoint as they are. The weights cannot be read back, so every tile is then run once with all inputs at 1 and its
// 16 column sums are compared.
// Each of the 20 inputs is run with 1, 2, 3 and 4 layers: the last layer's bytes are compared, and the cycles go -> interrupt (the endpoint's
// CYCLES counter) are printed next to the flow's prediction from net.hex, which counts go -> done. The same program runs in the system
// simulation (sim/run_dnn_soc.sh), which fixes the offset K, and on the board (board/board_dnn.sh); only net4_cfg.baud differs, set in the
// simulator's memory image.
// Needs a bitstream with use_cim_net2 and use_cim_dense (the anomaly detection bitstream). Data: model/gen_net4_board.py.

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
#include "net4vec.h"

volatile struct { uint32_t baud; } net4_cfg = {9600u};                // the simulator's memory image changes this word only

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

// the only place a run is started: cycles from the go write to the interrupt handler
__attribute__((noipa)) static uint32_t run_net(uint32_t ctrl) {
    net_irq = 0;
    uint32_t w_go = wall();
    CIM_REG(CIM_NET_CTRL) = ctrl;
    sleep_until_done();
    return t_irq - w_go;
}

// layer l reads ACT bank l % 2 and writes the other one; the input is in bank 0
static inline uint32_t act(int bank, int byte) { return CIM_BASE + 0x10000u + (uint32_t)bank * 0x4000u + (uint32_t)byte; }

// the flow's files into the endpoint, as written; returns the number of wrong column sums
static int load(void) {
    for (int t = 0; t < N4_NTILE; t++)
        for (int i = 0; i < 256; i++) (&CIM_REG(CIM_W(t, 0, 0)))[i] = N4_TILES[t * 256 + i];
    for (int e = 0; e < N4_NENT; e++) {
        CIM_REG(CIM_NET_BANK) = (uint32_t)e >> 9;
        for (int k = 0; k < 3; k++) CIM_REG(CIM_NET_PARAM(e & 511, k)) = N4_PARAM[e * 3 + k];
    }
    CIM_REG(CIM_NET_BANK) = 0;
    for (int o = 0; o < N4_NOPS; o++)
        for (int w = 0; w < 8; w++) CIM_REG(CIM_NET_DESC(o, w)) = N4_DESC[o * 8 + w];
    int bad = 0;
    for (int r = 0; r < CIM_ROWS; r++) CIM_REG(CIM_X(r)) = 1u;
    for (int t = 0; t < N4_NTILE; t++) {
        cim_go((unsigned)t, 2, 0);
        cim_sync();
        for (int c = 0; c < CIM_COLS; c++) bad += cim_result((unsigned)c) != N4_SUM[t][c];
    }
    return bad;
}

int main(void) {
    uart.base_addr = mmio_region_from_addr((uintptr_t)UART_START_ADDRESS);
    uart.baudrate = net4_cfg.baud;
    uart.clk_freq_hz = REFERENCE_CLOCK_Hz;
    uart.nco = (uint32_t)((((uint64_t)net4_cfg.baud * 16u) << 16) / REFERENCE_CLOCK_Hz);
    if (uart_init(&uart) != kErrorOk) return EXIT_FAILURE;
    const uint32_t nops = N4_NET[0], n_in = N4_NET[3];
    say("\nHopCIM dnn: ARM DNN-S, %d inputs, %u layers, %u inputs per window, %d tiles\n", N4_NIN, (unsigned)nops, (unsigned)n_in, N4_NTILE);
    say("program: the flow's files, %s\n", N4_SHA);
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

    int bad = load();
    say("loaded %d tiles, %d parameter entries, %u records; %d wrong column sums\n", N4_NTILE, N4_NENT, (unsigned)nops, bad);
    if (bad || nops != N4_NOPS) {
        say("HopCIM dnn: LOADING FAULT, not a result\ndone\n");
        return EXIT_FAILURE;
    }

    uint32_t pred = 0;
    int32_t kmin = INT32_MAX, kmax = INT32_MIN;      // cycles - prediction, signed
    int wrong = 0, lost = 0, runs = 0, values = 0;
    for (uint32_t l = 0; l < nops; l++) {             // a run of layers d0 .. dl
        const int n_out = (int)N4_NET[4 + 2 * l];
        uint32_t cmin = ~0u, cmax = 0;
        int w0 = wrong;
        pred += N4_NET[5 + 2 * l];
        for (int k = 0; k < N4_NIN; k++) {
            const uint32_t *in = (const uint32_t *)(const void *)N4_WIN[k];
            for (int i = 0; i < N4_IW; i++) CIM_REG(act(0, 4 * i)) = in[i];                // every run: layer d1 overwrites bank 0
            uint32_t c = run_net(0x80000000u | (l + 1u));
            lost += (CIM_REG(CIM_NET_STATUS) & 0x4u) != 0;
            for (int i = 0; i < n_out; i += 4) {
                union { uint32_t w; int8_t b[4]; } d;
                d.w = CIM_REG(act(1 - (int)(l & 1u), i));
                for (int j = 0; j < 4 && i + j < n_out; j++) wrong += d.b[j] != N4_EXP[k][l][i + j];
            }
            values += n_out;
            runs++;
            if (c < cmin) cmin = c;
            if (c > cmax) cmax = c;
        }
        if ((int32_t)(cmin - pred) < kmin) kmin = (int32_t)(cmin - pred);
        if ((int32_t)(cmax - pred) > kmax) kmax = (int32_t)(cmax - pred);
        say("run d0..d%u: %u..%u cycles, predicted %u, K %d..%d; d%u %d wrong bytes\n", (unsigned)l, (unsigned)cmin, (unsigned)cmax, (unsigned)pred,
            (int)(int32_t)(cmin - pred), (int)(int32_t)(cmax - pred), (unsigned)l, wrong - w0);
    }
    say("%d values compared, %d wrong; %d runs, %d lost results; cycles - prediction: %d..%d\n", values, wrong, runs, lost, (int)kmin, (int)kmax);
    say("HopCIM dnn: %s\ndone\n", !wrong && !lost && kmin == kmax ? "-> PASS" : "-> FAIL");
    return wrong || lost || kmin != kmax ? EXIT_FAILURE : EXIT_SUCCESS;
}
