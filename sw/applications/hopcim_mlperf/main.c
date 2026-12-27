// Copyright 2026 HopCIM contributors. Licensed under the Apache License, Version 2.0.
//
// HopCIM under MLPerf Tiny's own benchmark runner (MLCommons tiny, benchmark/runner): keyword
// spotting, kws01, closed division. The runner talks to this firmware over the board's USB UART
// (115200 baud) with MLCommons' unchanged API code (internally_implemented.cpp); this file is the
// submitter's part (the th_ functions of api/submitter_implemented.h).
//
//   th_final_initialize  once: the 61 network tiles and the sequencer's parameters, as hopcim_seq
//   th_load_tensor       the runner's 490 int8 features (49 x 10) into a CPU array, packed in FEAT's
//                        word layout (the reference copies them into the model's input tensor)
//   th_infer             timed: write the 147 words into the CIM's FEAT memory (the rules do not allow
//                        input placed near the accelerator before the timed call), run the layer
//                        sequencer to its interrupt with the CPU asleep, read the 12 int8 logits, and
//                        compute the model's int8 softmax on the CPU exactly as TFLite Micro does
//                        (softmax_s8.c), so the output is the reference model's own
//   th_results           the softmax as the reference prints it ("0.ddd", truncated)
//   th_timestamp         microseconds from the endpoint's free-running cycle counter (wall time;
//                        mcycle stops while the CPU sleeps), extended to 64 bits in software
//
// Open division (built with -DHOPCIM_MLPERF_OPEN -DMAX_DB_INPUT_SIZE=32000): the input is the raw clip,
// 16,000 int16 samples (MLPerf Tiny KWS's td_samples option), and HopCIM's own integer MFCC replaces the
// reference features. th_load_tensor only checks the size (the samples stay in the API's db buffer, read in
// place: two 32-kB copies do not fit the data RAM); th_infer streams the clip through the hardware as
// hopcim_stream does, 50 hops of 320 samples from a reset: per hop the CPU writes the samples into the
// endpoint's audio ring, the front-end computes the new frame (hop h >= 1: frame h - 1), the sequencer's
// window path normalises by the window maximum, and at hop 49 the network runs on the whole clip; then
// the softmax as above. The features equal model/mfcc_int.py's cim_mfcc_int of the clip (WINDOW_PATH.md).
//
// An extra command, "hopcim%", prints this firmware's own counts (not used by the runner): inferences,
// sequencer errors, and the cycles of: the last sequencer go -> interrupt (closed: the network; open: the
// decision hop's window path and network), the whole th_infer, its CPU-active part, writing the input
// (closed: 147 FEAT words; open: 16,000 ring samples) and the softmax; "hopcim-reset%" clears them.
//
// Build: make app PROJECT=hopcim_mlperf TARGET=nexys-a7-100t COMPILER_FLAGS=-DREFERENCE_CLOCK_Hz=15360000
// (the S bitstream xheep_nexys_bscan_cim128ks.bit runs at 15.36 MHz; the microphone path in it is
// never started by this firmware). Open division: add -DHOPCIM_MLPERF_OPEN -DMAX_DB_INPUT_SIZE=32000
// -DBAUD=460800u (32 kB per input over the runner's 31-byte commands).

#include <stdarg.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "csr.h"
#include "rv_plic.h"
#include "core_v_mini_mcu.h"
#include "x-heep.h"
#include "mmio.h"
#include "uart.h"
#include "../../../hw/ip/hopcim/sw/cim.h"
#include "../../../hw/ip/hopcim/sw/dscnn_tables.h"
#ifdef HOPCIM_MLPERF_OPEN
#include "../../../hw/ip/hopcim/sw/mfcc_tables.h"
#endif
#include "api/internally_implemented.h"
#include "api/submitter_implemented.h"
#include "softmax_s8.h"
#include "softmax_params.h"

#define NFR 49
#define NCH 10
#define NCLS 12
#define HOP 320
#define NSAMP 16000
#ifndef BAUD
#define BAUD 115200u
#endif

// api_glue.cpp: C entry points to the C++ API code
void hop_ee_benchmark_initialize(void);
void hop_ee_serial_callback(char c);
void hop_ee_command(char *command);
size_t hop_ee_get_buffer(uint8_t *buffer, size_t max_len);

static inline uint32_t cyc(void) { uint32_t x; asm volatile("csrr %0, mcycle" : "=r"(x)); return x; }
static inline uint32_t wall(void) { return CIM_REG(CIM_CYCLES); }

// ---------------------------------------------------------------- the network (as hopcim_seq)
static int8_t tbuf[64][16] __attribute__((aligned(4)));

static void put_tile(unsigned t) { cim_load_tile(t, &tbuf[0][0]); }

static void load_net_tiles(void) {
    for (int j = 0; j < 4; j++) {                       // conv1: rows 4 fy + fx, column = channel 16 j + n
        for (int r = 0; r < 64; r++)
            for (int n = 0; n < 16; n++) tbuf[r][n] = r < 40 ? DS_W_CONV1[16 * j + n][r] : 0;
        put_tile(DS_T_CONV1 + j);
    }
    for (int l = 0; l < 4; l++) {
        for (int g = 0; g < 10; g++) {                  // depthwise: block diagonal, 7 channels per tile, tap-major
            for (int r = 0; r < 64; r++)
                for (int n = 0; n < 16; n++) tbuf[r][n] = 0;
            for (int n = 0; n < 7 && 7 * g + n < 64; n++)
                for (int k = 0; k < 9; k++) tbuf[7 * k + n][n] = DS_W_DW[l][7 * g + n][k];
            put_tile(DS_T_DW(l) + g);
        }
        for (int j = 0; j < 4; j++) {                   // pointwise: rows = input channel
            for (int r = 0; r < 64; r++)
                for (int n = 0; n < 16; n++) tbuf[r][n] = DS_W_PW[l][16 * j + n][r];
            put_tile(DS_T_PW(l) + j);
        }
    }
    for (int r = 0; r < 64; r++)                        // fully connected: rows = input, 12 columns
        for (int n = 0; n < 16; n++) tbuf[r][n] = n < 12 ? DS_W_FC[n][r] : 0;
    put_tile(DS_T_FC);
}

static int load_params(void) {
    for (int L = 0; L < 10; L++)
        for (int c = 0; c < 64; c++) {
            if (DS_SH[L][c] > 0) return -1;            // the sequencer implements right shifts only
            CIM_REG(CIM_PARAM(64 * L + c, 0)) = (uint32_t)DS_BIAS[L][c];
            CIM_REG(CIM_PARAM(64 * L + c, 1)) = (uint32_t)DS_QM[L][c];
            CIM_REG(CIM_PARAM(64 * L + c, 2)) = (uint32_t)(-DS_SH[L][c]);
        }
    CIM_REG(CIM_SEQ_ZP) = (uint32_t)(uint8_t)DS_ZIN0 | (uint32_t)(uint8_t)DS_ZACT << 8 | (uint32_t)(uint8_t)DS_ZFC << 16;
    return 0;
}

// ---------------------------------------------------------------- interrupt and sleep (as hopcim_seq)
static volatile int seq_irq;
static volatile uint32_t t_irq;                     // wall time at which the interrupt was taken

#ifndef HOPCIM_MLPERF_OPEN
static void cim_irq_handler(uint32_t id) {
    (void)id;
    t_irq = wall();
    CIM_REG(CIM_SEQ_STATUS) = CIM_SEQ_DONE;          // W1C: drop the level interrupt before complete
    seq_irq = 1;
}
#else
static volatile int fe_irq;

static void cim_irq_handler(uint32_t id) {           // as hopcim_stream: the front-end's and the sequencer's
    (void)id;
    if (CIM_REG(CIM_FE_STATUS) & CIM_FE_DONE) {      // W1C drops the level interrupt
        CIM_REG(CIM_FE_STATUS) = CIM_FE_DONE;
        fe_irq = 1;
    }
    if (CIM_REG(CIM_SEQ_STATUS) & CIM_SEQ_DONE) {
        t_irq = wall();
        CIM_REG(CIM_SEQ_STATUS) = CIM_SEQ_DONE;
        seq_irq = 1;
    }
}

static void sleep_until_fe_done(void) {
    CSR_CLEAR_BITS(CSR_REG_MSTATUS, 0x8);
    while (!fe_irq) {
        CSR_WRITE(CSR_REG_MCOUNTINHIBIT, 1);
        asm volatile("wfi");
        CSR_WRITE(CSR_REG_MCOUNTINHIBIT, 0);
        CSR_SET_BITS(CSR_REG_MSTATUS, 0x8);
        CSR_CLEAR_BITS(CSR_REG_MSTATUS, 0x8);
    }
    CSR_SET_BITS(CSR_REG_MSTATUS, 0x8);
}
#endif

// race-free: WFI wakes on a pending enabled interrupt even with mstatus.MIE = 0
static void sleep_until_seq_done(void) {
    CSR_CLEAR_BITS(CSR_REG_MSTATUS, 0x8);
    while (!seq_irq) {
        CSR_WRITE(CSR_REG_MCOUNTINHIBIT, 1);         // stop mcycle while asleep (CPU-active count)
        asm volatile("wfi");
        CSR_WRITE(CSR_REG_MCOUNTINHIBIT, 0);
        CSR_SET_BITS(CSR_REG_MSTATUS, 0x8);
        CSR_CLEAR_BITS(CSR_REG_MSTATUS, 0x8);
    }
    CSR_SET_BITS(CSR_REG_MSTATUS, 0x8);
}

// ---------------------------------------------------------------- benchmark state
static uart_t uart;
#ifndef HOPCIM_MLPERF_OPEN
static uint32_t feat_words[NFR][3];                 // the input in FEAT's layout: word w = features 4w..4w+3
#endif
static int8_t logits[NCLS], probs[NCLS];
static int setup_ok;

static uint32_t n_infer, n_seq_err, n_bad_input;
static uint32_t seq_min, seq_max, inf_min, inf_max, act_min, act_max, feat_min, feat_max, sm_min, sm_max;

static void stats_reset(void) {
    n_infer = n_seq_err = n_bad_input = 0;
    seq_min = inf_min = act_min = feat_min = sm_min = ~0u;
    seq_max = inf_max = act_max = feat_max = sm_max = 0;
}

static void minmax(uint32_t v, uint32_t *lo, uint32_t *hi) {
    if (v < *lo) *lo = v;
    if (v > *hi) *hi = v;
}

// ---------------------------------------------------------------- required core API
#ifdef HOPCIM_MLPERF_OPEN
extern uint8_t gp_buff[];                            // internally_implemented.cpp: the db buffer (C name)
static volatile uint32_t *const RING = &CIM_REG(CIM_SAMPLES(0));

void th_load_tensor(void) {                          // the samples stay in the db buffer; th_infer reads them
    size_t n = hop_ee_get_buffer(NULL, 2 * NSAMP);   // NULL: only the number of bytes loaded
    if (n != 2 * NSAMP) {
        th_printf("Input db has %d elemented, expected %d\n", (int)n, 2 * NSAMP);
        n_bad_input++;
    }
}

// the clip as 50 hops of a stream from a reset (hopcim_stream): the decision at hop 49 is the clip's
void th_infer(void) {
    const int16_t *x = (const int16_t *)gp_buff;      // little-endian int16, as MLPerf's td_samples files
    uint32_t w0 = wall(), c0 = cyc(), c_in = 0;
    for (int h = 0; h < NSAMP / HOP; h++) {
        uint32_t ci = cyc();
        for (int i = 0; i < HOP; i++) RING[(HOP * h + i) & (CIM_RING - 1)] = (uint16_t)x[HOP * h + i];
        c_in += cyc() - ci;
        if (h >= 1) {                                // the new frame starts at sample 320 (h - 1)
            fe_irq = 0;
            cim_fe_go((uint32_t)(HOP * (h - 1)) & (CIM_RING - 1));
            sleep_until_fe_done();
        }
        seq_irq = 0;
        uint32_t w_go = wall();
        cim_seq_hop((h < NFR ? CIM_SEQ_WP_ONLY : 0u) | (h >= 1 ? CIM_SEQ_WP_FRAME : 0u) | (h == 0 ? CIM_SEQ_RESET : 0u),
                    (unsigned)(h % NFR), DS_T_CONV1);
        sleep_until_seq_done();
        n_seq_err += (CIM_REG(CIM_SEQ_STATUS) & CIM_SEQ_ERR) != 0;
        if (h == NFR) minmax(t_irq - w_go, &seq_min, &seq_max);   // the decision hop: window path and network
    }
    for (int n = 0; n < NCLS; n++) logits[n] = (int8_t)CIM_REG(CIM_LOGIT(n));
    uint32_t c_sm = cyc();
    softmax_s8(logits, probs, NCLS, SM_INPUT_MULTIPLIER, SM_INPUT_LEFT_SHIFT, SM_DIFF_MIN);
    uint32_t c1 = cyc(), dw = wall() - w0;
    n_infer++;
    minmax(dw, &inf_min, &inf_max);
    minmax(c1 - c0, &act_min, &act_max);
    minmax(c_in, &feat_min, &feat_max);              // writing the 16,000 samples into the ring
    minmax(c1 - c_sm, &sm_min, &sm_max);
}
#else
void th_load_tensor(void) {
    int8_t in[NFR * NCH];
    size_t n = hop_ee_get_buffer((uint8_t *)in, sizeof in);
    if (n != sizeof in) {
        th_printf("Input db has %d elemented, expected %d\n", (int)n, (int)sizeof in);   // the reference's message
        n_bad_input++;
        return;
    }
    for (int r = 0; r < NFR; r++)
        for (int w = 0; w < 3; w++) {
            uint32_t v = 0;
            for (int b = 0; b < 4 && 4 * w + b < NCH; b++) v |= (uint32_t)(uint8_t)in[NCH * r + 4 * w + b] << (8 * b);
            feat_words[r][w] = v;
        }
}

void th_infer(void) {
    uint32_t w0 = wall(), c0 = cyc();
    for (int r = 0; r < NFR; r++)
        for (int w = 0; w < 3; w++) CIM_REG(CIM_FEAT(r, w)) = feat_words[r][w];
    seq_irq = 0;
    uint32_t w_go = wall();
    cim_seq_go(0, 0, DS_T_CONV1);                    // the whole network, frame 0 in FEAT row 0
    sleep_until_seq_done();
    uint32_t st = CIM_REG(CIM_SEQ_STATUS);
    for (int n = 0; n < NCLS; n++) logits[n] = (int8_t)CIM_REG(CIM_LOGIT(n));
    uint32_t c_sm = cyc();
    softmax_s8(logits, probs, NCLS, SM_INPUT_MULTIPLIER, SM_INPUT_LEFT_SHIFT, SM_DIFF_MIN);
    uint32_t c1 = cyc(), dw = wall() - w0;
    n_infer++;
    n_seq_err += (st & CIM_SEQ_ERR) != 0;
    minmax(t_irq - w_go, &seq_min, &seq_max);
    minmax(dw, &inf_min, &inf_max);
    minmax(c1 - c0, &act_min, &act_max);
    minmax(w_go - w0, &feat_min, &feat_max);         // the 147 FEAT words (the CPU is busy: wall = CPU cycles)
    minmax(c1 - c_sm, &sm_min, &sm_max);
}
#endif

// the reference's format: "0.ddd", the dequantised value (q + 128) / 256 truncated to three decimals
void th_results(void) {
    th_printf("m-results-[");
    for (int i = 0; i < NCLS; i++) {
        uint32_t k = (uint32_t)((int32_t)probs[i] - SM_OUT_ZP);
        th_printf("0.%u%u%u", (unsigned)(k * 10u / 256u), (unsigned)(k * 100u / 256u % 10u), (unsigned)(k * 1000u / 256u % 10u));
        if (i < NCLS - 1) th_printf(",");
    }
    th_printf("]\r\n");
}

// microseconds since th_timestamp_initialize, from the endpoint's 32-bit cycle counter; it wraps every
// 2^32 / f (280 s at 15.36 MHz), which a call at least that often keeps track of (a timed window is ~12 s)
static uint32_t ts_last, ts_hi;
static uint64_t ts_epoch;

static uint64_t wall64(void) {
    uint32_t now = wall();
    if (now < ts_last) ts_hi++;
    ts_last = now;
    return ((uint64_t)ts_hi << 32) | now;
}

void th_timestamp(void) {
    unsigned long us = (unsigned long)((wall64() - ts_epoch) * 1000000ull / REFERENCE_CLOCK_Hz);
    th_printf(EE_MSG_TIMESTAMP, us);
}

int th_vprintf(const char *format, va_list ap) {
    static char buf[192];
    int n = vsnprintf(buf, sizeof buf, format, ap);
    if (n > (int)sizeof buf - 1) n = (int)sizeof buf - 1;
    if (n > 0) uart_write(&uart, (const uint8_t *)buf, (size_t)n);
    return n;
}

void th_printf(const char *p_fmt, ...) {
    va_list args;
    va_start(args, p_fmt);
    (void)th_vprintf(p_fmt, args);
    va_end(args);
}

char th_getchar(void) {
    uint8_t c;
    uart_getchar(&uart, &c);
    return (char)c;
}

// ---------------------------------------------------------------- optional API
// X-HEEP's printf re-initialises the UART at 9600 baud on every call, so this firmware never uses it
void th_serialport_initialize(void) {
    uart.base_addr = mmio_region_from_addr((uintptr_t)UART_START_ADDRESS);
    uart.baudrate = BAUD;
    uart.clk_freq_hz = REFERENCE_CLOCK_Hz;
    uart.nco = (((uint64_t)BAUD * 16u) << 16) / REFERENCE_CLOCK_Hz;
    (void)uart_init(&uart);
}

void th_timestamp_initialize(void) {
    ts_last = wall();
    ts_hi = 0;
    ts_epoch = ts_last;
    th_printf(EE_MSG_TIMESTAMP_MODE);               // "This message must NOT be changed."
    th_timestamp();
}

void th_final_initialize(void) {
    stats_reset();
    cim_init();
#ifdef HOPCIM_MLPERF_OPEN
    for (int t = 0; t < MFCC_NTILES; t++) cim_load_tile(t, &MFCC_TILES[t][0][0]);   // front-end and DCT tiles
#endif
    load_net_tiles();
    if (load_params()) {
        th_printf("e-[HopCIM: a layer needs a left shift]\r\n");
        return;
    }
    CSR_SET_BITS(CSR_REG_MSTATUS, 0x8);              // machine interrupts on
    CSR_SET_BITS(CSR_REG_MIE, 1u << 11);             // machine external interrupt (PLIC)
    if (plic_Init() || plic_irq_set_priority(EXT_INTR_3, 1) || plic_irq_set_enabled(EXT_INTR_3, kPlicToggleEnabled)) {
        th_printf("e-[HopCIM: PLIC setup failed]\r\n");
        return;
    }
    plic_assign_external_irq_handler(EXT_INTR_3, &cim_irq_handler);
#ifdef HOPCIM_MLPERF_OPEN
    CIM_REG(CIM_IRQ_EN) = CIM_IRQ_FE | CIM_IRQ_SEQ;  // the front-end's and the sequencer's interrupts
#else
    CIM_REG(CIM_IRQ_EN) = CIM_IRQ_SEQ;               // interrupt when the sequencer is done
#endif
    setup_ok = 1;
}

void th_pre(void) {}
void th_post(void) {}

void th_command_ready(char volatile *p_command) {
    char *cmd = (char *)p_command;
    if (strcmp(cmd, "hopcim") == 0) {
        th_printf("m-hopcim-clock-%lu-Hz\r\n", (unsigned long)REFERENCE_CLOCK_Hz);
        th_printf("m-hopcim-setup-%s\r\n", setup_ok ? "ok" : "FAILED");
        th_printf("m-hopcim-infer-%lu-seq-errors-%lu-bad-inputs-%lu\r\n", (unsigned long)n_infer,
                  (unsigned long)n_seq_err, (unsigned long)n_bad_input);
        if (n_infer) {
#ifdef HOPCIM_MLPERF_OPEN
            th_printf("m-hopcim-decision-hop-go-to-interrupt-%lu-%lu-cycles\r\n", (unsigned long)seq_min, (unsigned long)seq_max);
#else
            th_printf("m-hopcim-sequencer-go-to-interrupt-%lu-%lu-cycles\r\n", (unsigned long)seq_min, (unsigned long)seq_max);
#endif
            th_printf("m-hopcim-th_infer-wall-%lu-%lu-cycles\r\n", (unsigned long)inf_min, (unsigned long)inf_max);
            th_printf("m-hopcim-th_infer-cpu-active-%lu-%lu-cycles\r\n", (unsigned long)act_min, (unsigned long)act_max);
#ifdef HOPCIM_MLPERF_OPEN
            th_printf("m-hopcim-sample-write-%lu-%lu-cycles\r\n", (unsigned long)feat_min, (unsigned long)feat_max);
#else
            th_printf("m-hopcim-feat-write-%lu-%lu-cycles\r\n", (unsigned long)feat_min, (unsigned long)feat_max);
#endif
            th_printf("m-hopcim-softmax-%lu-%lu-cycles\r\n", (unsigned long)sm_min, (unsigned long)sm_max);
        }
        th_printf(EE_MSG_READY);
        return;
    }
    if (strcmp(cmd, "hopcim-reset") == 0) {
        stats_reset();
        th_printf(EE_MSG_READY);
        return;
    }
    hop_ee_command(cmd);
}

// ---------------------------------------------------------------- libc hooks (as the reference)
int th_strncmp(const char *str1, const char *str2, size_t n) { return strncmp(str1, str2, n); }
char *th_strncpy(char *dest, const char *src, size_t n) { return strncpy(dest, src, n); }
size_t th_strnlen(const char *str, size_t maxlen) { return strnlen(str, maxlen); }
char *th_strcat(char *dest, const char *src) { return strcat(dest, src); }
char *th_strtok(char *str1, const char *sep) { return strtok(str1, sep); }
int th_atoi(const char *str) { return atoi(str); }
void *th_memset(void *b, int c, size_t len) { return memset(b, c, len); }
void *th_memcpy(void *dst, const void *src, size_t n) { return memcpy(dst, src, n); }

int main(void) {
    hop_ee_benchmark_initialize();                   // serial port, timestamp, the network; m-init-done, m-ready
    for (;;) hop_ee_serial_callback(th_getchar());
    return 0;
}
