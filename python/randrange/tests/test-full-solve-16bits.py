import sys
from os.path import dirname

from testutils import generate_debug_instance

if dirname(dirname(__file__)) not in sys.path:
    sys.path.append(dirname(dirname(__file__)))

from core.solver import crack_instance
from relfinder.lib_v2 import MT19937RelationFinder2
from rellinker.lib import MT19937RelationLinker

if __name__ == '__main__':
    N = int(0.9 * 2**16)
    lvls = (1,2,4)

    outputs, get_chain, is_valid_chain = generate_debug_instance(N, n_outputs=5000)

    def debug_fn(indices: tuple[int, ...], **locals):
        print(' '.join(map(str, indices)), end=' ', file=sys.stderr)

        if is_valid_chain(indices, lvls):
            print('-> ✅', file=sys.stderr)
        else:
            print('-> ❌', file=sys.stderr)

            actual_chain = get_chain(indices[0], lvls)
            if actual_chain is not None:
                print(' '.join(map(str, actual_chain)), '<- (actual one)', file=sys.stderr)
    
    finder = MT19937RelationFinder2(
        N, lvls, 
        cover_percentage=0.9, 
        init_global_state=True,
        max_vram_use='2.5G'
    )

    import time
    s = time.time()
    chains = sorted(finder.mindful_search(
        outputs,
        adj_max_vram_use=1<<30,
        adj_max_search_dist=32,
        debug_fn=debug_fn
    ))
    e = time.time(); print(f'search took: {e - s} seconds', file=sys.stderr)

    total_corrects = 0
    for chain in chains:
        if is_valid_chain(chain, lvls):
            total_corrects += 1

    print(f'P(correct) = {total_corrects / len(chains) * 100}%')

    linker = MT19937RelationLinker(outputs, chains, lvls, assert_no_conflict=False)
    linker.run()

    rng = crack_instance(outputs, linker.result_idxs, N)
    print(rng.randbelow(N))
    print(rng.randbelow(N))
    print(rng.randbelow(N))
    print(rng.randbelow(N))

