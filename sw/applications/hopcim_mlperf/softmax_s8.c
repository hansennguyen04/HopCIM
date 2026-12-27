// Copyright 2026 HopCIM contributors. Licensed under the Apache License, Version 2.0.
//
// TFLite's reference int8 -> int8 softmax, ported line by line to C so that the firmware gives the
// model's own output: tensorflow/lite/kernels/internal/reference/softmax.h, template Softmax<int8_t,
// int8_t>, which TFLite Micro's SOFTMAX kernel calls, with gemmlowp's fixed-point helpers
// (fixedpoint.h: SaturatingRoundingDoublingHighMul, RoundingDivideByPOT,
// SaturatingRoundingMultiplyByPOT, exp_on_negative_values, one_over_one_plus_x_for_x_in_0_1) and
// tflite::GetReciprocal. Fixed-point formats: the scaled input difference is Q5.26, exp() is Q0.31,
// the sum of exps is Q12.19. Every arithmetic step is the reference's; the comments name it.
// Checked bit for bit against the TFLite Micro interpreter on the 1,000 MLPerf Tiny KWS inputs
// (mlperf/reference.py).
#include "softmax_s8.h"

#define I32_MAX ((int32_t)0x7fffffff)
#define I32_MIN ((int32_t)(-0x7fffffff - 1))

// gemmlowp SaturatingRoundingDoublingHighMul (int32): the integer division truncates toward zero
static int32_t srdhm(int32_t a, int32_t b) {
    if (a == b && a == I32_MIN) return I32_MAX;
    int64_t ab = (int64_t)a * (int64_t)b;
    int32_t nudge = ab >= 0 ? (1 << 30) : (1 - (1 << 30));
    return (int32_t)((ab + nudge) / ((int64_t)1 << 31));
}

// gemmlowp RoundingDivideByPOT (round half away from zero), 0 <= e <= 31
static int32_t rdbp(int32_t x, int e) {
    const int32_t mask = (int32_t)(((int64_t)1 << e) - 1);
    const int32_t rem = x & mask;
    const int32_t thr = (mask >> 1) + (x < 0 ? 1 : 0);
    return (x >> e) + (rem > thr ? 1 : 0);
}

// gemmlowp SaturatingRoundingMultiplyByPOT<e> for e > 0: a left shift that saturates
static int32_t sat_shl(int32_t x, int e) {
    const int32_t thr = (int32_t)((1u << (31 - e)) - 1u);
    if (x > thr) return I32_MAX;
    if (x < -thr) return I32_MIN;
    return (int32_t)((uint32_t)x << e);
}

// gemmlowp exp_on_interval_between_negative_one_quarter_and_0_excl (Q0.31 in and out)
static int32_t exp_quarter(int32_t a) {
    const int32_t constant_term = 1895147668;       // exp(-1/8)
    const int32_t constant_1_over_3 = 715827883;
    int32_t x = a + (1 << 28);                      // a + 1/8
    int32_t x2 = srdhm(x, x);
    int32_t x3 = srdhm(x2, x);
    int32_t x4 = srdhm(x2, x2);
    int32_t x4_over_4 = rdbp(x4, 2);                // SaturatingRoundingMultiplyByPOT<-2>
    int32_t poly = rdbp(srdhm(x4_over_4 + x3, constant_1_over_3) + x2, 1);   // <-1>
    return constant_term + srdhm(constant_term, x + poly);
}

// gemmlowp exp_on_negative_values for Q5.26 input (a <= 0), Q0.31 result
static int32_t exp_neg_q5_26(int32_t a) {
    const int32_t one_quarter = 1 << 24;            // ConstantPOT<-2> in Q5.26
    const int32_t mask = one_quarter - 1;
    int32_t a_mod_quarter_minus_one_quarter = (a & mask) - one_quarter;
    int32_t result = exp_quarter(sat_shl(a_mod_quarter_minus_one_quarter, 5));   // Rescale<0> from 5 integer bits
    int32_t remainder = a_mod_quarter_minus_one_quarter - a;
    // GEMMLOWP_EXP_BARREL_SHIFTER for exponents -2 .. +4: bit 26 + exponent of the remainder
    static const int32_t mult[7] = {1672461947, 1302514674, 790015084, 290630308, 39332535, 720401, 242};
    for (int k = 0; k < 7; k++)
        if (remainder & (int32_t)(1u << (24 + k))) result = srdhm(result, mult[k]);
    // kIntegerBits = 5: no clamp below -32
    if (a == 0) result = I32_MAX;                   // ResultF::One()
    return result;
}

// gemmlowp RoundingHalfSum (int32)
static int32_t rounding_half_sum(int32_t a, int32_t b) {
    int64_t s = (int64_t)a + (int64_t)b;
    int64_t sign = s >= 0 ? 1 : -1;
    return (int32_t)((s + sign) / 2);
}

// gemmlowp one_over_one_plus_x_for_x_in_0_1 (Q0.31 in and out; Newton-Raphson in Q2.29)
static int32_t one_over_one_plus_x(int32_t a) {
    int32_t half_denominator = rounding_half_sum(a, I32_MAX);         // F0
    const int32_t constant_48_over_17 = 1515870810;                   // F2
    const int32_t constant_neg_32_over_17 = -1010580540;              // F2
    int32_t x = constant_48_over_17 + srdhm(half_denominator, constant_neg_32_over_17);   // F0 * F2 -> F2
    for (int i = 0; i < 3; i++) {
        int32_t half_denominator_times_x = srdhm(half_denominator, x);                   // F2
        int32_t one_minus_half_denominator_times_x = (1 << 29) - half_denominator_times_x;   // F2::One() - ...
        x = x + sat_shl(srdhm(x, one_minus_half_denominator_times_x), 2);               // F4 -> Rescale<2>
    }
    return sat_shl(x, 1);                           // ExactMulByPot<-1> (F1, same raw), Rescale<0>
}

// tflite::GetReciprocal
static int32_t get_reciprocal(int32_t x, int x_integer_digits, int *num_bits_over_unit) {
    int headroom_plus_one = x ? __builtin_clz((uint32_t)x) : 32;     // CountLeadingZeros
    *num_bits_over_unit = x_integer_digits - headroom_plus_one;
    int32_t shifted_sum_minus_one = (int32_t)(((uint32_t)x << headroom_plus_one) - (1u << 31));
    return one_over_one_plus_x(shifted_sum_minus_one);
}

// tflite::MultiplyByQuantizedMultiplierGreaterThanOne (double rounding)
static int32_t mbqm_gt1(int32_t x, int32_t q, int left_shift) {
    return srdhm((int32_t)((int64_t)x * ((int64_t)1 << left_shift)), q);
}

void softmax_s8(const int8_t *in, int8_t *out, int n, int32_t input_multiplier, int input_left_shift, int32_t diff_min) {
    enum { kAccumulationIntegerBits = 12 };
    int32_t max_in_row = -128;
    for (int c = 0; c < n; c++)
        if (in[c] > max_in_row) max_in_row = in[c];

    int32_t sum_of_exps = 0;                        // Q12.19
    for (int c = 0; c < n; c++) {
        int32_t input_diff = (int32_t)in[c] - max_in_row;
        if (input_diff >= diff_min) {
            int32_t scaled_diff = mbqm_gt1(input_diff, input_multiplier, input_left_shift);    // Q5.26
            sum_of_exps += rdbp(exp_neg_q5_26(scaled_diff), kAccumulationIntegerBits);  // Rescale<12>: Q0.31 -> Q12.19
        }
    }

    int num_bits_over_unit;
    int32_t shifted_scale = get_reciprocal(sum_of_exps, kAccumulationIntegerBits, &num_bits_over_unit);

    for (int c = 0; c < n; c++) {
        int32_t input_diff = (int32_t)in[c] - max_in_row;
        if (input_diff >= diff_min) {
            int32_t scaled_diff = mbqm_gt1(input_diff, input_multiplier, input_left_shift);
            int32_t exp_in_0 = exp_neg_q5_26(scaled_diff);
            int32_t unsat_output = rdbp(srdhm(shifted_scale, exp_in_0), num_bits_over_unit + 31 - 8);
            int32_t shifted_output = unsat_output - 128;
            if (shifted_output > 127) shifted_output = 127;
            if (shifted_output < -128) shifted_output = -128;
            out[c] = (int8_t)shifted_output;
        } else {
            out[c] = -128;
        }
    }
}
