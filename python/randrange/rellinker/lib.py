"""
Copied from
https://github.com/sasdf/ctf/blob/master/tasks/2019/BalsnCTF/crypto/unpredictable/_files/solution/solve.py
"""

import sys
import time
from collections import defaultdict
from collections.abc import Iterable
from os.path import dirname

from tqdm import tqdm
from z3 import And, Bool, Implies, Int, Optimize, Solver, sat

if dirname(__file__) not in sys.path:
    sys.path.append(dirname(__file__))

from pos_range import PosRange

if dirname(dirname(__file__)) not in sys.path:
    sys.path.append(dirname(dirname(__file__)))

from core.logger import LogLevel, log
from core.relations import get_contrib_indices


class MT19937RelationLinker:
    def __init__(self,
        outputs: list[int],
        chains: list[tuple[int, ...]],
        lvls: tuple[int, ...],
        assert_no_conflict: bool = False, # Set this option to True if there is no conflict in chains. Skips the Z3 step.
    ) -> None:
        self.outputs = outputs
        self.chains = chains
        self.lvls = lvls
        self.assert_no_conflict = assert_no_conflict

        # Cache
        self.contrib_indices = get_contrib_indices(lvls)
        self.chain_size = len(self.contrib_indices)
        self.result_idxs: list[int | None] = [None] * len(outputs)
        self.__debug_variables = {}


    @staticmethod
    def fmt_networks_lens(lengths: list[int]) -> str:
        """
        A debug method. Not sure if this is the right place.
        """
        lengths = sorted(lengths, reverse=True)

        disp = []
        count = 1
        for i, l in enumerate(lengths):
            if i == 0:
                continue

            if l != lengths[i-1]:
                disp.append(f'{lengths[i-1]}x{count}')
                count = 1
                continue

            count += 1

        disp.append(f'{lengths[-1]}x{count}')
        return "[ " + ", ".join(disp) + " ]"

    def __build_chains_networks(self, 
        conflict_free_chains: Iterable[tuple[int, ...]]
    ):
        """
        Note: The chains must be conflict-free.
        """

        log(LogLevel.INFO1, "Link chains into networks...")
        assert all(len(chain) == len(self.contrib_indices) for chain in conflict_free_chains)

        edges = defaultdict(list)
        for chain in conflict_free_chains:
            for ii, chain_ii in enumerate(chain):
                for jj, chain_jj in enumerate(chain):
                    if jj == ii:
                        continue
                    edges[chain_ii].append((chain_jj, self.contrib_indices[jj] - self.contrib_indices[ii]))

        visited = {}
        def dfs(e, pos):
            nonlocal visited
            nonlocal edges

            network = []
            dfs_stack = [(e, pos)]
            
            while dfs_stack:
                e, pos = dfs_stack.pop() 
                i, p = visited.get(e, (None, None))

                if i is not None:
                    pos = pos & p
                    visited[e] = (i, pos)
                    network[i] = (e, pos)
                    continue

                visited[e] = (len(network), pos)
                network.append((e, pos))
                    
                for n, d in edges[e]:
                    dfs_stack.append((n, pos + d))

            return network
        
        max_i = max(conflict_free_chains)[-1]
        networks = []
        for i in range(max_i + 1):
            if i not in visited:
                network = dfs(i, PosRange(0))
                network = tuple(sorted(network, key=lambda x: x[0]))
                networks.append(network)

        networks = sorted(networks, key=lambda x: len(x), reverse=True)
        log(LogLevel.INFO1, "networks lengths:", self.fmt_networks_lens([len(n) for n in networks]))
        return networks


    @staticmethod
    def __propagate_network(alignments, network):
        alter = False

        # Find most strict position range
        # of the first element in the network
        # based on the next elements
        pos0 = alignments[network[0][0]].copy()
        for e, p in network[1:]:
            align = alignments[e]
            pos0 = pos0 & PosRange(align.start - p.stop + 1, align.stop - p.start)

        # Propagate the range from the first one
        # to other network's elements
        for e, p in network:
            old = alignments[e].copy()
            alignments[e] &= PosRange(pos0.start + p.start, pos0.stop + p.stop - 1)
            if alignments[e] < old:
                alter = True

        return alter


    @staticmethod
    def __propagate_neighbors(alignments):
        alter = 0

        # Forward propagation of left side
        for i in range(1, len(alignments)):
            start = alignments[i-1].start + 1
            if alignments[i].start < start:
                alter += 1
                alignments[i].start = start

        # Backward propagation of right side
        for i in range(len(alignments)-1):
            stop = alignments[i+1].stop - 1
            if alignments[i].stop > stop:
                alter += 1
                alignments[i].stop = stop

        return alter


    def __compute_alignments(self, networks):
        # len(alignments) <-> len(outputs)
        alignments = [PosRange(-1000000000 + i, 1000000000 - i) for i in range(len(self.outputs))]
        alignments[networks[0][0][0]] = PosRange(0)
        alter = 1
        
        try:
            bar = tqdm()
            while alter:
                alter = 0
                for network in networks:
                    alter += self.__propagate_network(alignments, network)
                alter += self.__propagate_neighbors(alignments)
                bar.desc = f'[o] Shrinking - {alter} changed - {len([a for a in alignments if a.det])} recovered'
                bar.update()
        finally:
            bar.close()

        return alignments


    def __remove_conflict_chains(self):
        """
        Using Z3 to prune out conflict chains. This will take
        a while. Estimate 4mins30 per Solver() instance for 5000 outputs.

        Some valid chains will be pruned, but it doesn't matter.
        The objective is to prune ones that cause conflict so we can input
        to the Balsn Solver so that it can run without any errors.

        A non-valid chain will not be referenced many times, so it would be
        very unlikely for its location to be determined, which excludes it
        from the final matrix construction step.
        """

        z3_idxs_map        = [Int(f'i{i}')  for i in range(len(self.outputs))]
        z3_chain_base_idxs = [Int(f'b{i}')  for i in range(len(self.chains))]
        z3_assumptions     = [Bool(f'a{i}') for i in range(len(self.chains))]
        z3_assindexs       = { f'a{i}': i for i in range(len(z3_assumptions)) }
        
        hard_stmts = []
        for i in range(len(self.outputs) - 1):
            hard_stmts.append(z3_idxs_map[i] < z3_idxs_map[i+1])

        soft_stmts = []
        for i, chain in enumerate(self.chains):
            sub_stmts = []
            for ii, chain_ii in enumerate(chain):
                sub_stmts.append(
                    z3_idxs_map[chain_ii] - z3_chain_base_idxs[i] == self.contrib_indices[ii] - 1
                )
            soft_stmts.append(And(*sub_stmts))

        """
        Repeatedly using Solver() to prune bad cases. This method
        experimentally, prunes really good, when there's little
        error cases. Tested:
            - 1/3???
            - 82/3080
        """
        log(LogLevel.INFO1, "Using SAT solver to find small groups of chains having conflicts...")
        s = Solver()
        s.set("core.minimize", True)

        for stmt in hard_stmts:
            s.add(stmt)

        # We need a seperate variable for assumptions
        # so we can reuse it during s.check(*z3_assumptions)
        #
        # Z3 has incremental solver, so we should try
        # solve the instance first before we reuse the
        # expensive computations later
        for i in range(len(self.chains)):
            s.add(Implies(z3_assumptions[i], soft_stmts[i]))

        active = set(range(len(z3_assumptions)))
        dropped = set()

        while True:
            t = time.time()
            r = s.check(*[z3_assumptions[i] for i in active])
            log(LogLevel.INFO1, f"SAT solver took {time.time() - t} seconds")
            if r == sat:
                break

            for p in s.unsat_core():
                i = z3_assindexs[str(p)]
                active.discard(i)
                dropped.add(i)

        log(LogLevel.INFO1, f'dropped {len(dropped)}/{len(self.chains)} chains during analysis')

        """
        Using Optimizer() to get the minimal number of chains
        need to be dropped for reliable network building...
        """
        log(LogLevel.INFO1, "Using MaxSAT solver to optimize the number of conflicted chains...")
        o = Optimize()
        for stmt in hard_stmts:
            o.add(stmt)

        for i in active:
            o.add(soft_stmts[i])

        for i in dropped:
            o.add_soft(soft_stmts[i])

        t = time.time()
        assert o.check() == sat, ValueError("RIP")
        log(LogLevel.INFO1, f"MaxSAT solver took {time.time() - t} seconds")

        conflict_free_chains = []

        m = o.model()
        for i, chain in enumerate(self.chains):
            if i in dropped and str(m.eval(soft_stmts[i], True)) == 'False':
                continue

            conflict_free_chains.append(chain)

        return conflict_free_chains


    def __compute_result_idxs(self, alignments):
        assert len(alignments) == len(self.outputs) == len(self.result_idxs)

        min_pos = 10000000000
        for i, pos in enumerate(alignments):
            if not pos.det:
                continue
            self.result_idxs[i] = pos.start
            min_pos = min(min_pos, pos.start)

        # normalize
        for i, idx in enumerate(self.result_idxs):
            if idx is not None:
                self.result_idxs[i] = idx + 1 - min_pos


    def run(self):
        if not self.assert_no_conflict:
            conflict_free_chains = self.__remove_conflict_chains()
        else:
            conflict_free_chains = self.chains

        networks   = self.__build_chains_networks(conflict_free_chains)
        alignments = self.__compute_alignments(networks)
        
        self.__debug_variables.update({
            "conflict_free_chains": conflict_free_chains,
            "networks":             networks,
            "alignments":           alignments,
        })

        self.__compute_result_idxs(alignments)

