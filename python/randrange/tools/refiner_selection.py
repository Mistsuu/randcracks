import multiprocessing as mp
import os
import random
import sys
import time
from copy import deepcopy
from dataclasses import dataclass
from functools import cache
from os.path import dirname

import numpy as np
from __utils__ import generate_random_instance
from deap import algorithms, base, creator, tools
from tqdm import trange

if dirname(dirname(__file__)) not in sys.path:
    sys.path.append(dirname(dirname(__file__)))

from relfinder.lib_v2 import MT19937RelationFinder2
from relrefiner.hampel import HampelRefiner
from relrefiner.lis import LISRefiner

SRNG = random.SystemRandom()
# CORES = max(1, (os.cpu_count() or 1) - 1)
CORES = 1

@dataclass
class HampelRefinerParameters:
    window_size: int
    n_sigma: float
    k: float = 1.4826
    width: float = 0.1

def random_filter_params():
    return HampelRefinerParameters(
        random.choice(range(10, 60, 5)),
        random.random() * 1.6 + 1.5,
        width = 0.1,
    )


@cache
def find_chain_solver(
    N: int, 
    lvls: tuple[int, ...],
):
    return MT19937RelationFinder2(
        N, lvls, 
        cover_percentage=0.9, 
        init_global_state=True,
        max_ram_use=f'{20/CORES}G',
        max_vram_use=f'{2.5/CORES}G'
    )

def find_chains(
    N: int, 
    lvls: tuple[int, ...],
    outputs: list[int],
):
    finder = find_chain_solver(N, lvls)
    return finder.mindful_search_v2(
        outputs,
        adj_max_vram_use=(1<<30)//CORES,
        adj_max_search_dist=64,
        threshold_n_child_chains = 12,
    )

@dataclass
class SolveCase:
    chains: set[tuple[int, ...]]
    wrong_chains: set[tuple[int, ...]]

class RefinerOptimizer:

    def __init__(self, 
        N: int, 
        lvls: tuple[int, ...], 
        n_randrange_items: int
    ) -> None:
        self.N = N
        self.lvls = lvls
        self.n_randrange_items = n_randrange_items

        self.cases: list[SolveCase] = []
        for i in trange(20):
            outputs, _, is_valid_chain = \
                generate_random_instance(
                    self.N, self.n_randrange_items, 
                    seed=i
                )

            chains = find_chains(N, lvls, outputs)
            wrong_chains = set()
            for chain in sorted(chains):
                if not is_valid_chain(chain, lvls):
                    wrong_chains.add(chain)

            self.cases.append(SolveCase(
                chains       = chains,
                wrong_chains = wrong_chains
            ))


    @staticmethod
    def mutate( 
        ind: list[HampelRefinerParameters],
        min_runs=2, max_runs=10,
        MUT_PROB=0.2, ADD_PROB=0.1, REMOVE_PROB=0.7 
    ) -> tuple[list[HampelRefinerParameters], ...]:
        rngfloat = SRNG.random
        rngint = SRNG.randint

        ind = deepcopy(ind)

        for i, params in enumerate(ind):
            if rngfloat() > MUT_PROB:
                continue

            if rngfloat() < 0.5:
                params.window_size = min(60, params.window_size + 5)
            else:
                params.window_size = max(10, params.window_size - 5)

            if rngfloat() < 0.5:
                params.n_sigma = min(5,   params.n_sigma + rngfloat() * 0.2)
            else:
                params.n_sigma = max(0.5, params.n_sigma - rngfloat() * 0.2)

            ind[i] = params

        # add a run (copy + nudge a randomly existing one)
        if rngfloat() < ADD_PROB and len(ind) < max_runs:
            ind.insert(rngint(0, len(ind)), random_filter_params())

        # remove a run
        if rngfloat() < REMOVE_PROB and len(ind) > min_runs:
            ind.pop(rngint(0, len(ind) - 1))

        return (ind,)


    def evaluate( self,
        ind: list[HampelRefinerParameters]
    ) -> tuple[float, ...]:

        errors_p = []
        lefts_p = []

        for case in self.cases:
            refined_chains = LISRefiner(case.chains).refine()

            for params in ind:
                refined_chains = HampelRefiner(refined_chains,
                    params.window_size,
                    params.n_sigma,
                    params.k,
                    params.width
                ).refine()

            n_err_items = 0
            for chain in refined_chains:
                if chain in case.wrong_chains:
                    n_err_items += 1

            errors_p.append(n_err_items / len(refined_chains))
            lefts_p.append(len(refined_chains) / len(case.chains))

        # compute score of refined_chains:
        # - mean probability of error chains  (minimalize this)
        # - variance probability of error chains  (minimalize this)
        # - mean portion of items in the chains left (maximalize this :3)
        # - variance portion of items in the chains left (minimalize this :3)
        # - number of filters (too much filters will filter away good stuffs too...)
        return (
            np.mean(errors_p), 
            np.mean(lefts_p), 
            len(ind) * 1.0,
            np.var(errors_p),
            np.var(lefts_p), 
        )


    @staticmethod
    def crossover(
        ind1: list[HampelRefinerParameters],
        ind2: list[HampelRefinerParameters]
    ) -> tuple[list[HampelRefinerParameters], list[HampelRefinerParameters]]:
        ind1 = deepcopy(ind1)
        ind2 = deepcopy(ind2)

        if len(ind1) == 1 and len(ind2) == 1:
            return ind1, ind2

        if len(ind1) == 1 and len(ind2) > 1:
            ind2[:] = [ind1[0]] + ind2[:-1]

        if len(ind1) > 1 and len(ind2) == 1:
            ind1[:] = [ind2[0]] + ind1[:-1]

        cut1 = random.randint(1, len(ind1))
        cut2 = random.randint(1, len(ind2))
        ind1[:], ind2[:] = ind1[:cut1] + ind2[cut2:], ind2[:cut2] + ind1[cut1:]
        return ind1, ind2


if __name__ == "__main__":
    # mp.freeze_support()

    def get_N():
        try:
            N = int(os.getenv('N', None))  # pyright: ignore[reportArgumentType]
            if not 0 < N < 2**32:
                raise ValueError(f"unsupported {N = }")
            return N
        except TypeError:
            raise TypeError("invalid N")

    def get_lvls():
        lvls = os.getenv('LVLS', None)
        if lvls is None:
            raise ValueError("requires env LVLS")

        lvls = lvls.strip().split(' ')
        try:
            lvls = list(map(int, lvls))
        except TypeError:
            raise TypeError(f'invalid {lvls = }')

        for lvl in lvls:
            if lvl < 1:
                raise ValueError(f'invalid lvl {lvl} in list: {lvls = }')

        return tuple(sorted(lvls))

    def get_n_randrange_items():
        try:
            n_outputs = int(os.getenv('N_OUTPUTS', '30000'))  # pyright: ignore[reportArgumentType]
            if n_outputs <= 0:
                raise ValueError(f"unsupported {n_outputs = }")
            return n_outputs
        except TypeError:
            raise TypeError("invalid N_OUTPUTS")

    N = get_N()
    L = N.bit_length()

    lvls = get_lvls()
    n_randrange_items = get_n_randrange_items()
    print(f'{N = }', file=sys.stderr)
    print(f'{L = }', file=sys.stderr)
    print(f'p = {N / 2**L * 100:.2f}%', file=sys.stderr)

    # prepare for natural selection :)
    creator.create("FitnessMin", base.Fitness, weights=(-1.0, 1.0, -1.0, -1.0, -1.0))
    creator.create("Individual", list, fitness=creator.FitnessMin)  # pyright: ignore[reportAttributeAccessIssue]
    def make_individual(min_runs=1, max_runs=5):
        n = random.randint(min_runs, max_runs)
        return creator.Individual(  # pyright: ignore[reportAttributeAccessIssue]
            [random_filter_params() for _ in range(n)]
        )

    optimizer = RefinerOptimizer(N, lvls, n_randrange_items)

    # pool = mp.Pool(CORES)

    toolbox = base.Toolbox()
    toolbox.register("individual", make_individual)
    toolbox.register("population", tools.initRepeat, list, toolbox.individual)  # pyright: ignore[reportAttributeAccessIssue]
    toolbox.register("evaluate", optimizer.evaluate)
    toolbox.register("mate", optimizer.crossover)
    toolbox.register("mutate", optimizer.mutate)
    toolbox.register("select", tools.selTournament, tournsize=3)
    # toolbox.register("map", pool.map)

    statcfg = tools.Statistics(lambda ind: ind.fitness.values)
    # statcfg.register("avg", np.mean, axis=0)
    statcfg.register("min", np.min, axis=0)
    statcfg.register("max", np.max, axis=0)

    pop = toolbox.population(n=40)  # pyright: ignore[reportAttributeAccessIssue]

    for i, seed_ind in enumerate([
        [
            HampelRefinerParameters(5, 2.5),
            HampelRefinerParameters(5, 3),
            HampelRefinerParameters(5, 3.5),
        ],
        [
            HampelRefinerParameters(10, 2.5),
        ],
        [
            HampelRefinerParameters(15, 2),
        ],
        [
            HampelRefinerParameters(20, 3),
        ],
        [
            HampelRefinerParameters(25, 3),
        ],
    ]):
        pop[i] = creator.Individual(seed_ind)  # pyright: ignore[reportAttributeAccessIssue]

    # cxpb = prob a pair gets mate :3
    # mutpb = prob a guy gets radiation
    # ngen = number of generations -- number of this stuffs getting repeated
    best_params = tools.HallOfFame(20)
    try:
        algorithms.eaSimple(pop, toolbox, 
            cxpb=0.5, mutpb=0.6, ngen=200, 
            verbose=True, 
            stats=statcfg, 
            halloffame=best_params
        )
    except KeyboardInterrupt:
        pass

    report_name = f"{N}_{int(time.time())}.txt"
    with open(dirname(__file__) + f"/filters/{report_name}", "w") as f:
        f.writelines([
            f"{N = }\n",
            "best_params = [\n",
            ",\n".join([
                f"    {best_params[i]}\n" for i in range(len(best_params))
            ]),
            "\n]\n"
        ])

