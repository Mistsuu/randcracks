#ifndef HEAP_CUH
#define HEAP_CUH

/*
 * I should have used C++ from the start...
 */

#include <stddef.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include "helpers.h"

#define parent(i) (((i-1)/2))
#define left_child(i) ((2*i+1))
#define right_child(i) ((2*i+2))

// This is enough for most
// applications
#define MAX_TMP_BUF 1024

#define swap(x, y, size)                      \
  do {                                        \
    char tmp_stack[MAX_TMP_BUF];              \
                                              \
    void* tmp = &tmp_stack[0];                \
    if (__glibc_likely((size) > MAX_TMP_BUF)) \
      tmp = malloc(size);                     \
                                              \
    memcpy(tmp, (x), size);                   \
    memcpy((x), (y), size);                   \
    memcpy((y), tmp, size);                   \
                                              \
    if ((size) > MAX_TMP_BUF)                 \
      free(tmp);                              \
                                              \
  } while(0)

typedef enum {
  HEAP_OP_OK = 0,
  HEAP_NO_MEMORY = 1,
  HEAP_EMPTY = 2,
} heap_enum_t;

template <typename T> 
struct max_heap_t{
  T*     data;
  size_t size;
  size_t cap;
  size_t item_size;    // for dynamic structure
};

template <typename T> 
static inline void sift_down(const max_heap_t<T>* heap, size_t i) {
  const size_t item_size = heap->item_size;
  const size_t heap_size = heap->size;
  void* const  heap_data = heap->data;

  size_t m = left_child(i);
  size_t r = right_child(i);

  T* data_i = (T*)ptroff(heap_data, i * item_size);

  while (__glibc_likely(m < heap_size)) {
    T* data_r = (T*)ptroff(heap_data, r * item_size);
    T* data_m = (T*)ptroff(heap_data, m * item_size);

    if (r < heap_size && *data_r > *data_m)
      data_m = data_r, m = r;

    if (*data_i >= *data_m)
      break;

    swap(data_i, data_m, item_size); data_i = data_m; i = m;

    m = left_child(i);
    r = right_child(i);
  }
}

template <typename T> 
static inline void sift_up(const max_heap_t<T>* heap, size_t i) {
  const size_t item_size = heap->item_size;
  const size_t heap_size = heap->size;
  void* const  heap_data = heap->data;

  size_t p = parent(i);

  T* data_i = (T*)ptroff(heap_data, i * item_size);
  T* data_p = (T*)ptroff(heap_data, p * item_size);

  while (i > 0 && *data_i > *data_p) {
    swap(data_i, data_p, item_size);

    i = p;
    p = parent(i);

    data_i = data_p;
    data_p = (T*)ptroff(heap_data, p * item_size);
  }
}

template <typename T> 
static inline heap_enum_t heap_init(max_heap_t<T>* heap, const size_t initial_capacity, const size_t item_size) {
  heap->data = (T*)malloc(item_size * initial_capacity);
  if (__glibc_unlikely(!heap->data))
    return HEAP_NO_MEMORY;

  heap->size = 0;
  heap->cap = initial_capacity;
  heap->item_size = item_size;

  return HEAP_OP_OK;
}

template <typename T> 
static inline heap_enum_t heap_init(max_heap_t<T>* heap, const size_t initial_capacity) {
  return heap_init(heap, initial_capacity, sizeof(T));
}

template <typename T> 
static inline void heap_free(max_heap_t<T>* heap) {
  if (heap->data) {
    free(heap->data);
    heap->data = NULL;
  }
  heap->size = 0;
  heap->cap = 0;
  heap->item_size = 0;
}

template <typename T> 
static inline heap_enum_t heap_extend(max_heap_t<T>* heap, const size_t added_capacity) {
  T* new_data_ptr = (T*)realloc(heap->data, heap->item_size * (heap->cap + added_capacity));
  if (__glibc_unlikely(!new_data_ptr))
    return HEAP_NO_MEMORY;

  heap->data = new_data_ptr;
  heap->cap += added_capacity;
  return HEAP_OP_OK;
}

template <typename T> 
static inline heap_enum_t heap_insert(max_heap_t<T>* heap, const T* p_item) {
  if (__glibc_unlikely(heap->size >= heap->cap)) {
    const heap_enum_t result = \
      heap_extend(
        heap,
        max(max(heap->size-heap->cap, heap->cap), 1)
      );
    if (result != HEAP_OP_OK)
      return result;
  }

  const size_t item_size = heap->item_size;
  const size_t insert_index = heap->size++;
  memcpy(ptroff(heap->data, insert_index * item_size), p_item, item_size);
  sift_up(heap, insert_index);

  return HEAP_OP_OK;
}

template <typename T> 
static inline heap_enum_t heap_poptop(max_heap_t<T>* heap, T* result) {
  if (__glibc_unlikely(!heap->size))
    return HEAP_EMPTY;

  void* const  heap_data = heap->data;
  const size_t item_size = heap->item_size;
  memcpy(result,    heap_data,                                     item_size);
  memcpy(heap_data, ptroff(heap_data, (--heap->size) * item_size), item_size);
  sift_down(heap, 0);

  return HEAP_OP_OK;
}

template <typename T> 
static inline void heapify(max_heap_t<T>* heap) {
  const size_t heap_size = heap->size;
  if (__glibc_unlikely(heap_size <= 1))
    return;

  for (size_t i = heap_size/2 - 1; i > 0; --i)
    sift_down(heap, i);
  sift_down(heap, 0);
}

template <typename T> 
static inline void heap_sort(max_heap_t<T>* heap) {
  heapify(heap);

  const size_t item_size = heap->item_size;
  const size_t heap_size = heap->size;
  void* const  heap_data = heap->data;

  if (__glibc_unlikely(heap_size <= 1))
    return;

  void* first = heap_data;
  void* last  = ptroff(heap_data, item_size * (heap_size - 1));

  for (; first != last; last = ptroff(last, -item_size)) {
    swap(first, last, item_size);
    heap->size--;
    sift_down(heap, 0);
  }

  heap->size = heap_size;
}

#endif

