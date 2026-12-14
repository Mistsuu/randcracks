import random
import sys
from os.path import dirname

if dirname(dirname(__file__)) not in sys.path:
    sys.path.append(dirname(dirname(__file__)))

from core.solver import crack_instance
from relfinder.lib_v2 import MT19937RelationFinder2
from rellinker.lib import MT19937RelationLinker

if __name__ == '__main__':
    N = int(0.9 * 2**16)
    lvls = (1,2,4)

    outputs = [ random.randrange(N) for _ in range(5000) ]
    finder = MT19937RelationFinder2(
        N, 
        lvls, 
        cover_percentage=0.9, 
        init_global_state=True,
        max_vram_use='2.5G'
    )

    import time
    s = time.time()
    chains = sorted(finder.mindful_search(
        outputs,
        adj_max_vram_use=1<<30,
        adj_max_search_dist=32
    ))
    e = time.time(); print(f'search took: {e - s} seconds', file=sys.stderr)

    s = time.time()
    linker = MT19937RelationLinker(outputs, chains, lvls, assert_no_conflict=False)
    linker.run()
    e = time.time(); print(f'linker took: {e - s} seconds', file=sys.stderr)

    rng = crack_instance(outputs, linker.result_idxs, N)
    print(rng.randbelow(N), random.randrange(N))
    print(rng.randbelow(N), random.randrange(N))
    print(rng.randbelow(N), random.randrange(N))
    print(rng.randbelow(N), random.randrange(N))

