import os
import sys
from os.path import dirname

from testutils import generate_debug_instance

if dirname(dirname(__file__)) not in sys.path:
    sys.path.append(dirname(dirname(__file__)))

from core.solver import crack_instance
from relfinder.lib_v2 import MT19937RelationFinder2
from rellinker.lib import MT19937RelationLinker

if __name__ == '__main__':
    N = int(0.6 * 2**16)
    lvls = (1,2,4)

    outputs, get_chain, is_valid_chain = generate_debug_instance(N, n_outputs=30000, seed=os.urandom(8))

    def debug_fn(indices: tuple[int, ...], **locals):
        print(' '.join(map(str, indices)), end=' ', file=sys.stderr)

        if is_valid_chain(indices, lvls):
            print('-> ✅', file=sys.stderr)
        else:
            print('-> ❌', file=sys.stderr)

    from tqdm import tqdm
    bar = tqdm(total=len(outputs))
    bar.total = len(outputs)
    last_i = 0
    def debug_fn_v2(indices: tuple[int, ...], **locals):
        global last_i
        
        # I can't jump backwards yet :)
        i = indices[0]
        if i <= last_i:
            return

        shifted = i - last_i
        bar.update(n = shifted)
        last_i = i

    finder = MT19937RelationFinder2(
        N, lvls, 
        cover_percentage=0.01, 
        init_global_state=True,
        max_vram_use='2.5G'
    )

    import time
    s = time.time()
    chains = sorted(finder.greedy_search(
        outputs,
        adj_max_vram_use=1<<30,
        adj_max_search_dist=8,
        debug_fn=debug_fn
    ))
    e = time.time(); print(f'search took: {e - s} seconds', file=sys.stderr)
    bar.close()

    from collections import defaultdict
    import matplotlib.pyplot as plt

    kv = defaultdict(lambda: 0)
    for chain in chains:
        kv[chain[1] - chain[0]] += 1
        
    plt.bar(list(kv.keys()), list(kv.values()))
    plt.show()
