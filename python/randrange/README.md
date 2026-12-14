# Updates

- Change `chain_size` config into `lvls`. Allowing breathable objects :)
- Add function to sync GPU.
- Let update batch run parallel to GPU execution.
- Write a Python interface to C code.

# Codegen

## `is_chain` library
```
# Populate the .cuh file first
python3 codegen/gen_ischain_lib.py --cuda > chain.cuh

# Then add other configs later
python3 codegen/gen_ischain_lib.py --cuda --lvls 1 2 3 4 >> chain.cuh
python3 codegen/gen_ischain_lib.py --cuda --lvls 1 4 8 >> chain.cuh
python3 codegen/gen_ischain_lib.py --cuda --lvls 1 2 4 8 >> chain.cuh
python3 codegen/gen_ischain_lib.py --cuda --lvls 1 2 4 >> chain.cuh

# Do the same with .h file
python3 codegen/gen_ischain_lib.py > chain.h

# Then add other configs later
python3 codegen/gen_ischain_lib.py --lvls 1 2 3 4 >> chain.h
python3 codegen/gen_ischain_lib.py --lvls 1 4 8 >> chain.h
python3 codegen/gen_ischain_lib.py --lvls 1 2 4 8 >> chain.h
python3 codegen/gen_ischain_lib.py --lvls 1 2 4 >> chain.h
```

# Using the library
```python
N = <your-number>
outputs = [ random.randrange(N) for _ in range(<output_size>) ]

finder = MT19937RelationFinder(
    N,
    lvls=<relation levels>,             # lvls: tuple[int, ...]
    p_brute=<probability>,              # 0 < p_brute < 1
    brute_size=<gpu_items_reserved>,    # default: 100_000_000
)

offsets = finder.find(
    outputs,
    max_cpu_search_dist=<number>        # using CPU to find relations that's near the one we've found, this number tells the limit to search. if unsure, put 8.
)

print(offsets)
```

Add `DEBUG=1` to see background debug functions.
