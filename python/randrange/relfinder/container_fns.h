/*
 * A common set of definitions that is required for a container
 * to have.
*/

#ifndef CONTAINER_FNS_H
#define CONTAINER_FNS_H

#define CAT_TYPE_(subtype, type) __##subtype##__##type
#define CAT_TYPE(subtype, type) CAT_TYPE_(subtype, type)

#define cmp_fn(T)  CAT_TYPE(T, cmp)
#define hash_fn(T) CAT_TYPE(T, hash)
#define swap_fn(T) CAT_TYPE(T, swap)
#define eq_fn(T)   CAT_TYPE(T, eq)

#define cmp_decl(T, x, y)  static inline int           cmp_fn (T)(const T* x, const T* y)
#define hash_decl(T, p)    static inline size_t        hash_fn(T)(const T* p)
#define eq_decl(T, x, y)   static inline unsigned char eq_fn  (T)(const T* x, const T* y)
#define swap_decl(T, x, y) static inline void          swap_fn(T)(      T* x,       T* y)

#endif

