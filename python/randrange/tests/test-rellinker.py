import sys
from os.path import dirname

from testutils import generate_debug_instance, seed_random

if dirname(dirname(__file__)) not in sys.path:
    sys.path.append(dirname(dirname(__file__)))

from core.solver import crack_instance
from relfinder.lib_v2 import MT19937RelationFinder2
from rellinker.lib import MT19937RelationLinker

if __name__ == '__main__':
    N = int(0.8 * 2**16)
    lvls = (1,2,4,)

    outputs, get_chain, is_valid_chain = \
        generate_debug_instance(N, 
            n_outputs=5000, 
            seed=20000
        )

    finder = MT19937RelationFinder2(
        N, lvls, 
        cover_percentage=0.9, 
        init_global_state=True,
        max_vram_use='2.5G'
    )

    import time
    t = time.time()
    chains = sorted(finder.mindful_search_v2(
        outputs,
        adj_max_vram_use=1<<30,
        adj_max_search_dist=32,
    ))
    print(f'search took: {time.time() - t} seconds', file=sys.stderr)

    n_fails = 0
    for chain in chains:
        if not is_valid_chain(chain, lvls):
            n_fails += 1
    print(f'[i] Wrong chains: {n_fails}/{len(chains)}', file=sys.stderr)

    linker = MT19937RelationLinker(outputs, chains, lvls)
    linker.run()

    rng = crack_instance(outputs, linker.result_idxs, N)
    print(rng.randbelow(N))
    print(rng.randbelow(N))
    print(rng.randbelow(N))
    print(rng.randbelow(N))


