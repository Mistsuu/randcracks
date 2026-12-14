import sys
from dataclasses import dataclass
from os.path import dirname

from testutils import generate_debug_instance

if dirname(dirname(__file__)) not in sys.path:
    sys.path.append(dirname(dirname(__file__)))

from core.solver import crack_instance
from relfinder.lib_v2 import MT19937RelationFinder2
from rellinker.lib import MT19937RelationLinker
from relplotter.lib import ChainPlotter
from relrefiner.hampel import HampelRefiner
from relrefiner.lis import LISRefiner

if __name__ == '__main__':
    N = int(0.6 * 2**23)
    lvls = (1,)

    outputs, get_chain, is_valid_chain = generate_debug_instance(N, n_outputs=20000)

    finder = MT19937RelationFinder2(
        N, lvls, 
        cover_percentage=0.9, 
        init_global_state=True,
        max_vram_use='2.5G'
    )

    def display_chain_stat(chains, graph=False):
        wrong_chains = []
        for chain in chains:
            if not is_valid_chain(chain, lvls):
                wrong_chains.append(chain)

        n_fails = len(wrong_chains)
        print(f'[i] wrong chains: {n_fails}/{len(chains)} ({n_fails/len(chains)*100:.2f}%)', 
              file=sys.stderr)

        if not graph:
            return

        pl = ChainPlotter(lvls,
            display_lines={0},
            display_found_lines=True
        )
        pl.add_chains(chains)
        pl.specify_wrong_chains(wrong_chains)
        pl.show()

    import time
    t = time.time()
    chains = sorted(finder.mindful_search_v2(
        outputs,
        adj_max_vram_use=1<<30,
        adj_max_search_dist=32,
        threshold_n_child_chains = 12,
    ))
    print(f'search took: {time.time() - t} seconds', file=sys.stderr)

    @dataclass
    class HampelRefinerParameters:
        window_size: int
        n_sigma: float
        k: float = 1.4826
        width: float = 0.1

    display_chain_stat(chains)

    refined = LISRefiner(chains).refine()
    display_chain_stat(refined)

    filters = [
        HampelRefinerParameters(window_size=15, n_sigma=2.4300755106164167, k=1.4826, width=0.1), 
        HampelRefinerParameters(window_size=10, n_sigma=1.7041200811384887, k=1.4826, width=0.1), 
        HampelRefinerParameters(window_size=10, n_sigma=3.0192816414756543, k=1.4826, width=0.1)
    ]

    for filter_params in filters:
        refined = HampelRefiner(refined, 
            filter_params.window_size,
            filter_params.n_sigma,
        ).refine()
        display_chain_stat(refined)

    display_chain_stat(refined, graph=True)

    linker = MT19937RelationLinker(outputs, refined, lvls)
    linker.run()

    rng = crack_instance(outputs, linker.result_idxs, N)
    print(rng.randbelow(N))
    print(rng.randbelow(N))
    print(rng.randbelow(N))
    print(rng.randbelow(N))

