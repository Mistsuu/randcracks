/*
 * Robin Hood Open Hashing.
 * It's good enough :-)
*/

#ifndef HASHSET_H
#define HASHSET_H

#include <stdint.h>
#include "container_fns.h"

#define hashset_t(C) CAT_TYPE(C, hashset_t)
#define set_init(C) CAT_TYPE(C, set_init)
#define set_free(C) CAT_TYPE(C, set_free)
#define set_extend(C) CAT_TYPE(C, set_extend)
#define set_insert(C) CAT_TYPE(C, set_insert)
#define set_insert_(C) CAT_TYPE(C, set_insert_)
#define set_lookup(C) CAT_TYPE(C, set_lookup)
#define set_delete(C) CAT_TYPE(C, set_delete)
// internal uses
#define entry_t(C) CAT_TYPE(C, entry_t)
#define get_idx(C) CAT_TYPE(C, get_idx)

#define _87_5PERCENT(x) (((x) * 896) >> 10)

typedef enum {
  HASHSET_OP_OK = 0,
  HASHSET_NO_MEMORY = 1,
  HASHSET_TOO_MANY_COLLISIONS = 2,
  HASHSET_EXISTED = 3,
} hashset_op_status_t;

typedef uint8_t psl_t;
const psl_t PSL_EMPTY = -1;
const psl_t PSL_MAX = 128; 

#define DEFINE_SET_TYPE(C)                                                            \
                                                                                      \
  typedef struct {                                                                    \
    C       val;                                                                      \
    psl_t   psl;                                                                      \
  } entry_t(C);                                                                       \
                                                                                      \
  typedef struct {                                                                    \
    entry_t(C)* entries;                                                              \
    size_t size;                                                                      \
    size_t cap;                                                                       \
    size_t _log_cap;                                                                  \
  } hashset_t(C);                                                                     \
                                                                                      \
  static inline size_t                                                                \
  get_idx(C)(const hashset_t(C)* h, const C* p_item)                                  \
  {                                                                                   \
    return hash_fn(C)(p_item) >> (64 - h->_log_cap);                                  \
  }                                                                                   \
                                                                                      \
  const entry_t(C) EMPTY_ENTRY = {                                                    \
    .psl = PSL_EMPTY                                                                  \
  };                                                                                  \
                                                                                      \
  static inline hashset_op_status_t                                                   \
  set_init(C)(hashset_t(C)* h, const size_t min_capacity)                             \
  {                                                                                   \
    const size_t capacity = max(2, (                                                  \
      sizeof(size_t) == 8                                                             \
      ? u64_2exp_align(min_capacity)                                                  \
      : u32_2exp_align(min_capacity)                                                  \
    ));                                                                               \
                                                                                      \
    entry_t(C)* data_ptr = (entry_t(C)*)malloc(sizeof(entry_t(C)) * capacity);        \
    if (__glibc_unlikely(!data_ptr))                                                  \
      return HASHSET_NO_MEMORY;                                                       \
                                                                                      \
    memrepeat(                                                                        \
      data_ptr, sizeof(entry_t(C)) * capacity,                                        \
      &EMPTY_ENTRY, sizeof(EMPTY_ENTRY)                                               \
    );                                                                                \
                                                                                      \
    h->entries = data_ptr;                                                            \
    h->size = 0;                                                                      \
    h->cap = capacity;                                                                \
    h->_log_cap = (                                                                   \
      sizeof(size_t) == 8                                                             \
      ? u64_bit_length(capacity) - 1                                                  \
      : u32_bit_length(capacity) - 1                                                  \
    );                                                                                \
                                                                                      \
    return HASHSET_OP_OK;                                                             \
  }                                                                                   \
                                                                                      \
  static inline void                                                                  \
  set_free(C)(hashset_t(C)* h)                                                        \
  {                                                                                   \
    if (__glibc_likely(h->entries != NULL)) {                                         \
      free(h->entries);                                                               \
      h->entries = NULL;                                                              \
    }                                                                                 \
    h->size = 0;                                                                      \
    h->cap = 0;                                                                       \
    h->_log_cap = 0;                                                                  \
  }                                                                                   \
                                                                                      \
  static inline hashset_op_status_t                                                   \
  set_insert_(C)(hashset_t(C)* h, const C* p_item)                                    \
  {                                                                                   \
    C     rb_val = *p_item;                                                           \
    psl_t rb_psl = 0;                                                                 \
                                                                                      \
    entry_t(C)* entries   = h->entries;                                               \
    entry_t(C)* entry_ptr = &entries[get_idx(C)(h, p_item)];                          \
    entry_t(C)* entry_end = &entries[h->cap];                                         \
                                                                                      \
    while (1) {                                                                       \
      C*     entry_val = &entry_ptr->val;                                             \
      size_t entry_psl =  entry_ptr->psl;                                             \
                                                                                      \
      if (entry_psl == PSL_EMPTY) {                                                   \
        entry_ptr->val = rb_val;                                                      \
        entry_ptr->psl = rb_psl;                                                      \
        break;                                                                        \
      }                                                                               \
                                                                                      \
      if (eq_fn(C)(&rb_val, entry_val))                                               \
        return HASHSET_EXISTED;                                                       \
                                                                                      \
      if (rb_psl > entry_psl) {                                                       \
        swap_fn(C)(&rb_val, entry_val);                                               \
        entry_ptr->psl = rb_psl;                                                      \
        rb_psl         = entry_psl;                                                   \
      }                                                                               \
                                                                                      \
      if (__glibc_unlikely(rb_psl++ == PSL_MAX))                                      \
        return HASHSET_TOO_MANY_COLLISIONS;                                           \
                                                                                      \
      if (__glibc_unlikely(++entry_ptr == entry_end))                                 \
        entry_ptr = entries;                                                          \
    }                                                                                 \
                                                                                      \
    h->size++;                                                                        \
    return HASHSET_OP_OK;                                                             \
  }                                                                                   \
                                                                                      \
  static inline hashset_op_status_t                                                   \
  set_extend(C)(hashset_t(C)* h)                                                      \
  {                                                                                   \
    const size_t h_cap = h->cap;                                                      \
    entry_t(C)* h_entries = h->entries;                                               \
                                                                                      \
    const size_t curr_size_in_bytes = h_cap * sizeof(entry_t(C));                     \
    const size_t new_size_in_bytes  = h_cap * sizeof(entry_t(C)) * 2;                 \
                                                                                      \
    entry_t(C)* migrate_ptr = (entry_t(C)*)malloc(curr_size_in_bytes);                \
    if (__glibc_unlikely(!migrate_ptr))                                               \
      return HASHSET_NO_MEMORY;                                                       \
                                                                                      \
    memcpy(migrate_ptr, h_entries, curr_size_in_bytes);                               \
                                                                                      \
    entry_t(C)* new_entries_ptr = (entry_t(C)*)realloc(h_entries, new_size_in_bytes); \
    if (__glibc_unlikely(!new_entries_ptr)) {                                         \
      free(migrate_ptr);                                                              \
      return HASHSET_NO_MEMORY;                                                       \
    }                                                                                 \
                                                                                      \
    memrepeat(                                                                        \
      new_entries_ptr, new_size_in_bytes,                                             \
      &EMPTY_ENTRY, sizeof(EMPTY_ENTRY)                                               \
    );                                                                                \
                                                                                      \
    h->entries = new_entries_ptr;                                                     \
    h->size = 0;                                                                      \
    h->cap *= 2;                                                                      \
    h->_log_cap++;                                                                    \
                                                                                      \
    const entry_t(C)* curr_migrate_ptr = migrate_ptr;                                 \
    for (size_t i = 0; i < h_cap; ++i, ++curr_migrate_ptr)                            \
      if (__glibc_likely(                                                             \
        curr_migrate_ptr->psl != PSL_EMPTY                                            \
      )) set_insert_(C)(h, &curr_migrate_ptr->val);                                   \
                                                                                      \
    free(migrate_ptr);                                                                \
    return HASHSET_OP_OK;                                                             \
  }                                                                                   \
                                                                                      \
  static inline hashset_op_status_t                                                   \
  set_insert(C)(hashset_t(C)* h, const C* p_item)                                     \
  {                                                                                   \
    if (__glibc_unlikely(h->size >= _87_5PERCENT(h->cap))) {                          \
      hashset_op_status_t status = set_extend(C)(h);                                  \
      if (status != HASHSET_OP_OK)                                                    \
        return status;                                                                \
    }                                                                                 \
                                                                                      \
    return set_insert_(C)(h, p_item);                                                 \
  }                                                                                   \
                                                                                      \
  static inline uint8_t                                                               \
  set_lookup(C)(const hashset_t(C)* h, const C* p_item)                               \
  {                                                                                   \
    const entry_t(C)* entries   = h->entries;                                         \
    const entry_t(C)* entry_ptr = &entries[get_idx(C)(h, p_item)];                    \
    const entry_t(C)* entry_end = &entries[h->cap];                                   \
                                                                                      \
    for (psl_t i = 0; i < PSL_MAX; ++i) {                                             \
      psl_t entry_psl = entry_ptr->psl;                                               \
      if (entry_psl == PSL_EMPTY || i > entry_psl)                                    \
        break;                                                                        \
                                                                                      \
      if (eq_fn(C)(p_item, &entry_ptr->val))                                          \
        return 1;                                                                     \
                                                                                      \
      if (__glibc_unlikely(++entry_ptr == entry_end))                                 \
        entry_ptr = entries;                                                          \
    }                                                                                 \
                                                                                      \
    return 0;                                                                         \
  }                                                                                   \
                                                                                      \
  static inline hashset_op_status_t                                                   \
  set_delete(C)(hashset_t(C)* h, const C* p_item)                                     \
  {                                                                                   \
    return HASHSET_OP_OK;                                                             \
  }                                                                                   \

#endif

