#ifndef LOGGER_H
#define LOGGER_H

#include <string.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>

typedef enum {
  NONE    = 0,
  ERROR   = 1,
  WARNING = 2,
  INFO    = 3,
  INFO1   = 4, // I'm bullshitting names...
  SIZE    = 5,
  DEBUG   = 6,
} log_level_t;


inline int should_log(const log_level_t level) {
  const char* DEBUG = getenv("DEBUG");
  if (!DEBUG)
    return level == ERROR; // Error is automatically logged

  const int current_log_level = atoi(DEBUG);
  if (current_log_level == 0)
    return 0;

  return current_log_level >= (int)level;
}

static void debug_logf(const log_level_t level, const char* fmt, ...) {
  if (!should_log(level))
    return;

  va_list ap;
  va_start(ap, fmt);
  vfprintf(stderr, fmt, ap);
  va_end(ap);
}

#define log_vram_malloc_size(size)                                             \
  do {                                                                         \
    debug_logf(SIZE, "allocating in VRAM %zu bytes = %f KB = %f MB = %f GB\n", \
              (size),                                                          \
              (size) * 1.0f / 1024,                                            \
              (size) * 1.0f / 1024 / 1024,                                     \
              (size) * 1.0f / 1024 / 1024 / 1024);                             \
  } while(0)

#define log_ram_malloc_size(size)                                             \
  do {                                                                        \
    debug_logf(SIZE, "allocating in RAM %zu bytes = %f KB = %f MB = %f GB\n", \
              (size),                                                         \
              (size) * 1.0f / 1024,                                           \
              (size) * 1.0f / 1024 / 1024,                                    \
              (size) * 1.0f / 1024 / 1024 / 1024);                            \
 } while(0)


#endif
