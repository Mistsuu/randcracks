#ifndef STATS_H
#define STATS_H

#include <math.h>
#include <stddef.h>
#include <stdint.h>

// log(C(n, k)) via lgamma to avoid overflow
static inline double 
log_binom_coeff(const size_t n, const size_t k) {
  return lgamma(n + 1) - lgamma(k + 1) - lgamma(n - k + 1);
}

// log(P(X = k)) for X ~ Binomial(n, p) -- used to optimize code
static inline double 
log_binom_pmf(const size_t n, const size_t k, const double p) {
  if (k > n) return -INFINITY;
  if (p <= 0.0) return k == 0 ? 0.0 : -INFINITY;
  if (p >= 1.0) return k == n ? 0.0 : -INFINITY;
  return log_binom_coeff(n, k) + k * log(p) + (n - k) * log1p(-p);
}

// finds q = P(X <= k)
static inline size_t 
binom_ppf(const size_t n, const double p, const double q) {
  double acc = 0.0;
  for (size_t i = 0; i < n; i++) {
    acc += exp(log_binom_pmf(n, i, p));
    if (acc >= q)
      return i;
  }
  return n;
}

// log(P(Y = y)) for Y ~ Hypergeometry(population N, successes r, draws n, successes within n-draw y)
static inline double
log_hypergeom_pmf(const size_t N, const size_t r, const size_t n, const size_t y) {
  if (r < y) return -INFINITY;
  if (N < r) return -INFINITY;
  if (n < y) return -INFINITY;
  if (N < n) return -INFINITY;
  if (N - r < n - y) return -INFINITY;
  return log_binom_coeff(r, y) + log_binom_coeff(N - r, n - y) - log_binom_coeff(N, n);
}

// finds q = P(Y <= y)
static inline size_t
hypergeom_ppf(const size_t N, const size_t r, const size_t n, const double q) {
  double acc = 0.0;
  for (size_t i = 0; i < n; i++) {
    acc += exp(log_hypergeom_pmf(N, r, n, i));
    if (acc >= q)
      return i;
  }
  return n;
}

#endif

