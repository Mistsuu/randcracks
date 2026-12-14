#ifndef HELPERS_H
#define HELPERS_H

#include <math.h>
#include <stddef.h>
#include <string.h>

#define u32_bit_length(x) ((x) == 0 ? 0 : 32 - __builtin_clz((x)))
#define u32_2exp_align(x) ((((x&(x-1))) ? (1<<u32_bit_length(x)) : x))
#define u64_bit_length(x) ((x) == 0 ? 0 : 64 - __builtin_clzll((x)))
#define u64_2exp_align(x) ((((x&(x-1))) ? (1<<u64_bit_length(x)) : x))

#define byte(ptr) (*((uint8_t*)(ptr)))
#define ptroff(ptr, d) ((void*)((char*)(ptr) + (d)))

#define min(x, y) ((x) < (y) ? (x) : (y))
#define max(x, y) ((x) > (y) ? (x) : (y))

#define ceildiv(x, y) (((x)+((y)-1))/(y))

static inline void 
memrepeat(
  void* out, const size_t n, 
  const void* pattern, const size_t len_pattern
)
{
  if (len_pattern == 0 || n == 0)
    return;

  const size_t init = len_pattern < n ? len_pattern : n;
  memcpy(out, pattern, init);

  size_t copied = init;
  for (; copied < n - copied; copied *= 2)
    memcpy(ptroff(out, copied), out, copied);
   
  if (n > copied)
    memcpy(ptroff(out, copied), out, n - copied);
}

static inline double 
nth_root(double x, size_t n)
{
  return pow(x, 1.0f / n);
}

static inline 
size_t gray_code(const size_t n) {
  return n ^ (n >> 1);
}

static inline
size_t count_bits(size_t n) {
  size_t res = 0;
  for (; n; n >>= 1)
    res += n & 1;
  return res;
}

#endif

