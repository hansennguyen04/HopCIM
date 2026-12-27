// Copyright 2026 HopCIM contributors. Licensed under the Apache License, Version 2.0.
#ifndef HOPCIM_SOFTMAX_S8_H_
#define HOPCIM_SOFTMAX_S8_H_
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
// TFLite's reference int8 -> int8 softmax (the kernel TFLite Micro runs), for n values of one row.
void softmax_s8(const int8_t *in, int8_t *out, int n, int32_t input_multiplier, int input_left_shift, int32_t diff_min);
#ifdef __cplusplus
}
#endif
#endif
