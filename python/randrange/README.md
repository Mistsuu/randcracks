# `python/randrange`
A collection of experiments used to solve Python's MT19937 internal states from `randrange(N)` calls with `N < 2^32`:
- `relfinder`: Finds tuples of indices `(a, b, c, ...)` in the `randrange` array that satisfy a certain relation.
- `rellinker`: Links said tuples to build a reliable equation to solve the internal state of `MT19937`.
- `relrefiner`: Finds error tuples using some heuristics.

The strategies and their refinements are based on the writeups of [unpredictable](https://sasdf.github.io/ctf/tasks/2019/BalsnCTF/crypto/unpredictable/) + some improvments of mine.

## Prerequisites
- `gcc`
- `nvcc` *- requires NVIDIA card*
- `sage`
- `python3` packages:
    + `tqdm` - display progress bar
    + `jinja2` - generate C/CUDA code
    + `z3` - solve the initial states
    + `deap` *(optional)* - find the best refiner.

## Limitations

Unfortunately, this solver cannot solve all `N` nor it can be applied for different `N` inputting into `randrange`. However, it improved on existing methods by pushing the bounds of `N` for lower values. Currently, the lowest `N` one can reach is `int(0.9 * 2^16)`, and there's no plans for further improvements.

## Pipeline
<p align="center">
  <img src="img/randrange-pipeline.png">
</p>

## Examples
This is just a collection of strategies, putting them together to actually solve `randrange` requires tuning some parameters based on guessing, which means that there's no general strategy that can binds all of them together. This is why I'm providing some general layout to solve it. 

```python
from core.solver import crack_instance
from relfinder.lib_v2 import MT19937RelationFinder2
from rellinker.lib import MT19937RelationLinker
from relrefiner.hampel import HampelRefiner             # optional
from relrefiner.lis import LISRefiner                   # optional

N = <your-number>
outputs = [ random.randrange(N) for _ in range(<output_size>) ]
lvls=(1, 2)                             # often just set it to (1,), (1,2) and (1,2,4,)

finder = MT19937RelationFinder2(
    N, lvls,
    cover_percentage=0.9,               # for most cases, set to 0.9, for cases that brute force too much, reduce it
    init_global_state=True,
    max_vram_use='2.5G'                 # your VRAM capacity
)

"""
finder provides:
    - greedy_search (works for n >= 29 bits)
    - mindful_search (works for smaller n, but slower)
"""
chains = sorted(finder.mindful_search(
    outputs,
    adj_max_vram_use=1<<30,             # number of bytes available left in your VRAM after subtract max_vram_use
    adj_max_search_dist=32,
    debug_fn=debug_fn
))

# ----------------------- <optional> ---------------------------

@dataclass
class HampelRefinerParameters:
    window_size: int
    n_sigma: float
    k: float = 1.4826
    width: float = 0.1

chains = LISRefiner(chains).refine()

filters = [
    HampelRefinerParameters(window_size=15, n_sigma=2.4300755106164167, k=1.4826, width=0.1), 
    HampelRefinerParameters(window_size=10, n_sigma=1.7041200811384887, k=1.4826, width=0.1), 
    HampelRefinerParameters(window_size=10, n_sigma=3.0192816414756543, k=1.4826, width=0.1)
]

for filter_params in filters:
    chains = HampelRefiner(chains, 
        filter_params.window_size,
        filter_params.n_sigma,
    ).refine()

# ----------------------- </optional> ---------------------------

# Links the relations
linker = MT19937RelationLinker(outputs, chains, lvls, assert_no_conflict=False)
linker.run()

# Solve internal state, should match with next
rng = crack_instance(outputs, linker.result_idxs, N)
print(rng.randbelow(N))
print(rng.randbelow(N))
print(rng.randbelow(N))
print(rng.randbelow(N))
```

Please refer to `tests/` for more examples and parameters choosings. Here's `tests/test-poc-16bits.py` for `N = int(0.9 * 2**16)`:
```
❯ python3 test-poc-16bits.py
search took: 73.55931758880615 seconds
[o] Shrinking - 0 changed - 4770 recovered: 9it [00:00, 118.28it/s]
linker took: 322.67620277404785 seconds
done:  50%|██████████████████████████                          | 2508/5000 [00:43<00:43, 57.75it/s]
178 178
2012 2012
51488 51488
23970 23970
```


## Tips
Add `DEBUG=<level-number>` to see background debug functions. `level-number` is a number, the bigger it is, more debug info is displayed.

