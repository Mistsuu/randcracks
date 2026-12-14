#ifndef HEAP_H
#define HEAP_H

/*
 * D-ary heap implementation. Among all D candidates, D=2 performs the best :)
 * Sorry C++ programmers in advanced, I never realized that I'm reinventing the wheel :(
*/

#include <stddef.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include "helpers.h"
#include "container_fns.h"

#define parent(i) (((i-1)/2))
#define left_child(i) ((2*i+1))
#define right_child(i) ((2*i+2))

typedef enum {
  HEAP_OP_OK = 0,
  HEAP_NO_MEMORY = 1,
  HEAP_EMPTY = 2,
} heap_enum_t;

#define max_heap_t(T) CAT_TYPE(T, max_heap_t)
#define heap_init(T) CAT_TYPE(T, heap_init)
#define heap_free(T) CAT_TYPE(T, heap_free)
#define heap_extend(T) CAT_TYPE(T, heap_extend)
#define heap_insert(T) CAT_TYPE(T, heap_insert)
#define heap_poptop(T) CAT_TYPE(T, heap_poptop)
#define heap_sort(T) CAT_TYPE(T, heap_sort)
#define heapify(T) CAT_TYPE(T, heapify)
// internal uses
#define sift_down(T) CAT_TYPE(T, sift_down)
#define sift_up(T) CAT_TYPE(T, sift_up)

#define DEFINE_HEAP_TYPE(T)                                                                    \
                                                                                               \
  typedef struct {                                                                             \
    T*     data;                                                                               \
    size_t size;                                                                               \
    size_t cap;                                                                                \
  } max_heap_t(T);                                                                             \
                                                                                               \
  static void sift_down(T)(const max_heap_t(T)* heap, size_t i) {                              \
    const size_t heap_size = heap->size;                                                       \
    T*           heap_data = heap->data;                                                       \
                                                                                               \
    size_t m = left_child(i);                                                                  \
    size_t r = right_child(i);                                                                 \
                                                                                               \
    T* data_i = &heap_data[i];                                                                 \
                                                                                               \
    while (__glibc_likely(m < heap_size)) {                                                    \
      T* data_r = &heap_data[r];                                                               \
      T* data_m = &heap_data[m];                                                               \
                                                                                               \
      if (r < heap_size && cmp_fn(T)(data_r, data_m) > 0)                                      \
        data_m = data_r, m = r;                                                                \
                                                                                               \
      if (cmp_fn(T)(data_i, data_m) >= 0)                                                      \
        break;                                                                                 \
                                                                                               \
      swap_fn(T)(data_i, data_m), data_i = data_m, i = m;                                      \
                                                                                               \
      m = left_child(i);                                                                       \
      r = right_child(i);                                                                      \
    }                                                                                          \
  }                                                                                            \
                                                                                               \
  static void sift_up(T)(const max_heap_t(T)* heap, size_t i) {                                \
    const size_t heap_size = heap->size;                                                       \
    T*           heap_data = heap->data;                                                       \
                                                                                               \
    size_t p = parent(i);                                                                      \
                                                                                               \
    T* data_i = &heap_data[i];                                                                 \
    T* data_p = &heap_data[p];                                                                 \
                                                                                               \
    while (i > 0 && cmp_fn(T)(data_i, data_p) > 0) {                                           \
      swap_fn(T)(data_i, data_p);                                                              \
                                                                                               \
      i = p;                                                                                   \
      p = parent(i);                                                                           \
                                                                                               \
      data_i = data_p;                                                                         \
      data_p = &heap_data[p];                                                                  \
    }                                                                                          \
  }                                                                                            \
                                                                                               \
  static inline heap_enum_t heap_init(T)(max_heap_t(T)* heap, const size_t initial_capacity) { \
    heap->data = (T*)malloc(sizeof(T) * initial_capacity);                                     \
                                                                                               \
    if (__glibc_unlikely(!heap->data))                                                         \
      return HEAP_NO_MEMORY;                                                                   \
                                                                                               \
    heap->size = 0;                                                                            \
    heap->cap = initial_capacity;                                                              \
    return HEAP_OP_OK;                                                                         \
  }                                                                                            \
                                                                                               \
  static inline void heap_free(T)(max_heap_t(T)* heap) {                                       \
    if (heap->data) {                                                                          \
      free(heap->data);                                                                        \
      heap->data = NULL;                                                                       \
    }                                                                                          \
    heap->size = 0;                                                                            \
    heap->cap = 0;                                                                             \
  }                                                                                            \
                                                                                               \
  static inline heap_enum_t heap_extend(T)(max_heap_t(T)* heap, const size_t added_capacity) { \
    T* new_data_ptr = (T*)realloc(heap->data, sizeof(T) * (heap->cap + added_capacity));       \
                                                                                               \
    if (__glibc_unlikely(!new_data_ptr))                                                       \
      return HEAP_NO_MEMORY;                                                                   \
                                                                                               \
    heap->data = new_data_ptr;                                                                 \
    heap->cap += added_capacity;                                                               \
    return HEAP_OP_OK;                                                                         \
  }                                                                                            \
                                                                                               \
  static inline heap_enum_t heap_insert(T)(max_heap_t(T)* heap, const T* p_item) {             \
    if (__glibc_unlikely(heap->size >= heap->cap)) {                                           \
      heap_enum_t result = heap_extend(T)(                                                     \
                              heap,                                                            \
                              max(max(heap->size-heap->cap, heap->cap), 1)                     \
                            );                                                                 \
      if (result != HEAP_OP_OK)                                                                \
        return result;                                                                         \
    }                                                                                          \
                                                                                               \
    const size_t insert_index = heap->size++;                                                  \
    memcpy(&heap->data[insert_index], p_item, sizeof(T));                                      \
    sift_up(T)(heap, insert_index);                                                            \
                                                                                               \
    return HEAP_OP_OK;                                                                         \
  }                                                                                            \
                                                                                               \
  static inline heap_enum_t heap_poptop(T)(max_heap_t(T)* heap, T* result) {                   \
    if (__glibc_unlikely(!heap->size))                                                         \
      return HEAP_EMPTY;                                                                       \
                                                                                               \
    T* heap_data = heap->data;                                                                 \
    memcpy(result,        &heap_data[0],            sizeof(T));                                \
    memcpy(&heap_data[0], &heap_data[--heap->size], sizeof(T));                                \
    sift_down(T)(heap, 0);                                                                     \
                                                                                               \
    return HEAP_OP_OK;                                                                         \
  }                                                                                            \
                                                                                               \
  static inline void heapify(T)(max_heap_t(T)* heap) {                                         \
    const size_t heap_size = heap->size;                                                       \
    T*           heap_data = heap->data;                                                       \
    if (__glibc_unlikely(heap_size <= 1))                                                      \
      return;                                                                                  \
                                                                                               \
    for (size_t i = heap_size/2 - 1; i > 0; --i)                                               \
      sift_down(T)(heap, i);                                                                   \
    sift_down(T)(heap, 0);                                                                     \
  }                                                                                            \
                                                                                               \
  static inline void heap_sort(T)(max_heap_t(T)* heap) {                                       \
    heapify(T)(heap);                                                                          \
                                                                                               \
    const size_t heap_size = heap->size;                                                       \
    T*           heap_data = heap->data;                                                       \
                                                                                               \
    if (__glibc_unlikely(heap_size <= 1))                                                      \
      return;                                                                                  \
                                                                                               \
    T* first = &heap_data[0];                                                                  \
    T* last  = &heap_data[heap_size - 1];                                                      \
                                                                                               \
    for (; first != last; last--) {                                                            \
      T tmp;                                                                                   \
                                                                                               \
      memcpy( &tmp, first, sizeof(T));                                                         \
      memcpy(first,  last, sizeof(T));                                                         \
      memcpy( last,  &tmp, sizeof(T));                                                         \
                                                                                               \
      heap->size--;                                                                            \
      sift_down(T)(heap, 0);                                                                   \
    }                                                                                          \
                                                                                               \
    heap->size = heap_size;                                                                    \
  }                                                                                            \


#endif

