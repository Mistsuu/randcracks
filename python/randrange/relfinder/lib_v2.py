import sys
from collections.abc import Callable
from os.path import dirname

if dirname(__file__) not in sys.path:
    sys.path.append(dirname(__file__))

from lib import MT19937RelationFinder

from core.logger import LogLevel, log


class MT19937RelationFinder2(MT19937RelationFinder):
    """
    Add new search strategies based on V1 functions.
    """

    def greedy_search(self,
        outputs: list[int], 

        # These are to be forwarded to adjacent_search
        # Have no good names so let's put it here.
        adj_max_search_dist: int = 16,
        adj_cover_percentage: float = 0.99,
        adj_max_vram_use: int = 1<<30,

        debug_fn: Callable[[tuple[int,...]], None] = lambda *_, **__: None,
    ) -> set[tuple[int, ...]]:
        """
        Search the first one using wander search, then
        search the next ones using adjacent search, exhaust
        until we can't adjacent search, rinse and repeat.

        This search is very useful when the is_chain_xxx function
        returns with minimal false positives.
        """

        chains = set()
        wander_search_index = 0

        while True:
            # -----------------------------------------------------------------

            log(LogLevel.INFO1, f'start wander search i = {wander_search_index}')
            wander_chains = self.wander_search(
                outputs, 
                wander_search_index, 
                max_n_founds=1
            )
            wander_chains = wander_chains.difference(chains)
            if not wander_chains:
                log(LogLevel.INFO1, 'end wander search')
                break

            # assert len(wander_chains) == 1
            wander_chain_idxs = next(iter(wander_chains))
            chains.add(wander_chain_idxs)

            log(LogLevel.INFO1, 'wander search gives result:')
            debug_fn(wander_chain_idxs)


            # -----------------------------------------------------------------


            known_chain_idxs = wander_chain_idxs

            while True:
                log(LogLevel.INFO1, f'adjacent search on {" ".join(map(str,known_chain_idxs))}...')
                for search_dist in range(1, adj_max_search_dist+1):
                    adjacent_chains = self.adjacent_search(
                        outputs, known_chain_idxs,

                        min_search_dist=search_dist,
                        max_search_dist=search_dist,

                        cover_percentage=adj_cover_percentage,
                        max_n_results_per_dist=1,
                        max_vram_use=adj_max_vram_use
                    ).difference(chains)

                    if adjacent_chains:
                        break
                else:
                    log(LogLevel.INFO1, 'adjacent search failed...')
                    break

                chains.update(adjacent_chains)
                known_chain_idxs = max(adjacent_chains)

                for chain_idxs in sorted(adjacent_chains):
                    debug_fn(chain_idxs)

                
            # -----------------------------------------------------------------

            wander_search_index = max(chains)[0] + 1

        return chains


    def mindful_search(self,
        outputs: list[int], 

        # These are to be forwarded to adjacent_search
        # Have no good names so let's put it here.
        adj_max_search_dist: int = 16,
        adj_cover_percentage: float = 0.99,
        adj_max_vram_use: int = 1<<30,

        debug_fn: Callable[[tuple[int,...]], None] = lambda *_, **__: None,
    ) -> set[tuple[int, ...]]:
        """
        This method was built out of the observation that if a chain is valid,
        then applying the adjacent_search to it will yield a lot of chains.

        This gives me an idea to apply the wander_search + adjacent_search to
        find a chain that when using adjacent_search, yield a lot of children
        chains. Once such chain is found, we use this chain as a pivot to 
        adjacent_search backwards. It applies very well to the case where 
        N = 0.88 * 2**16.
        """

        chains = set()
        wander_records: dict[tuple[int, ...], set[tuple[int, ...]]] = {}
        wander_search_index = 0

        while True:
            # -----------------------------------------------------------------

            log(LogLevel.INFO1, f'start wander search i = {wander_search_index}')
            wander_chains = self.wander_search(
                outputs, 
                wander_search_index, 
                max_n_founds=1
            )
            wander_chains = wander_chains.difference(chains)
            if not wander_chains:
                log(LogLevel.INFO1, 'end wander search')
                break

            # assert len(wander_chains) == 1
            wander_chain_idxs = next(iter(wander_chains))
            chains.add(wander_chain_idxs)

            log(LogLevel.INFO1, 'wander search gives result:')
            debug_fn(wander_chain_idxs)


            # -----------------------------------------------------------------


            known_chain_idxs = wander_chain_idxs
            found_by_adjacents = set()

            while True:
                log(LogLevel.INFO1, f'adjacent search on {" ".join(map(str,known_chain_idxs))}...')
                for search_dist in range(1, adj_max_search_dist+1):
                    adjacent_chains = self.adjacent_search(
                        outputs, known_chain_idxs,

                        min_search_dist=search_dist,
                        max_search_dist=search_dist,

                        cover_percentage=adj_cover_percentage,
                        max_n_results_per_dist=1,
                        max_vram_use=adj_max_vram_use
                    ).difference(chains)

                    if adjacent_chains:
                        break
                else:
                    log(LogLevel.INFO1, 'adjacent search failed...')
                    break

                chains.update(adjacent_chains)
                found_by_adjacents.update(adjacent_chains)
                known_chain_idxs = max(adjacent_chains)

                for chain_idxs in sorted(adjacent_chains):
                    debug_fn(chain_idxs)

            wander_records[wander_chain_idxs] = found_by_adjacents

                
            # -----------------------------------------------------------------

            wander_search_index = max(chains)[0] + 1

        # Iterate over all wander_chains to look for
        # one with the most adjacent chains.
        nominated_wander_chain = None
        best_score = 20

        for wander_chain, adjacent_chains in wander_records.items():
            if len(adjacent_chains) > best_score:
                best_score = len(adjacent_chains)
                nominated_wander_chain = wander_chain

        if nominated_wander_chain is None:
            return chains

        # Now just go backwards
        reform_chains = wander_records[nominated_wander_chain]
        known_chain_idxs = nominated_wander_chain

        while True:
            log(LogLevel.INFO1, f'adjacent search backwards on {" ".join(map(str,known_chain_idxs))}...')
            for search_dist in range(1, adj_max_search_dist+1):
                adjacent_chains = self.adjacent_search(
                    outputs, known_chain_idxs,

                    min_search_dist=search_dist,
                    max_search_dist=search_dist,

                    cover_percentage=adj_cover_percentage,
                    max_n_results_per_dist=1,
                    max_vram_use=adj_max_vram_use,

                    forward=False
                ).difference(chains)

                if adjacent_chains:
                    break
            else:
                log(LogLevel.INFO1, 'adjacent search backwards failed...')
                break

            reform_chains.update(adjacent_chains)
            known_chain_idxs = min(adjacent_chains)

            for chain_idxs in sorted(adjacent_chains):
                debug_fn(chain_idxs)

        return reform_chains


    def mindful_search_v2(self,
        outputs: list[int], 

        # These are to be forwarded to adjacent_search
        # Have no good names so let's put it here.
        adj_max_search_dist: int = 16,
        adj_cover_percentage: float = 0.99,
        adj_max_vram_use: int = 1<<30,

        threshold_n_child_chains: int = 32,
        debug_fn: Callable[[tuple[int,...]], None] = lambda *_, **__: None,
    ) -> set[tuple[int, ...]]:
        """
        This method was built out of the observation that if a chain is valid,
        then applying the adjacent_search to it will yield a lot of chains.

        This gives me an idea to apply the wander_search + adjacent_search to
        find a chain that when using adjacent_search, yield a lot of children
        chains. Once such chain is found, we use this chain as a pivot to 
        adjacent_search backwards. It applies very well to the case where 
        N = 0.8 * 2**16.

        Similar to mindful_search, but instead of only looking at one chain, 
        we look to a collection of chains with more than a threshold amount of
        chains.
        """

        chains = set()
        wander_records: dict[tuple[int, ...], set[tuple[int, ...]]] = {}
        wander_search_index = 0

        while True:
            # -----------------------------------------------------------------

            log(LogLevel.INFO1, f'start wander search i = {wander_search_index}')
            wander_chains = self.wander_search(
                outputs, 
                wander_search_index, 
                max_n_founds=1
            )
            wander_chains = wander_chains.difference(chains)
            if not wander_chains:
                log(LogLevel.INFO1, 'end wander search')
                break

            # assert len(wander_chains) == 1
            wander_chain_idxs = next(iter(wander_chains))
            chains.add(wander_chain_idxs)

            log(LogLevel.INFO1, 'wander search gives result:')
            debug_fn(wander_chain_idxs)


            # -----------------------------------------------------------------


            known_chain_idxs = wander_chain_idxs
            found_by_adjacents = set()

            while True:
                log(LogLevel.INFO1, f'adjacent search on {" ".join(map(str,known_chain_idxs))}...')
                for search_dist in range(1, adj_max_search_dist+1):
                    adjacent_chains = self.adjacent_search(
                        outputs, known_chain_idxs,

                        min_search_dist=search_dist,
                        max_search_dist=search_dist,

                        cover_percentage=adj_cover_percentage,
                        max_n_results_per_dist=1,
                        max_vram_use=adj_max_vram_use
                    ).difference(chains)

                    if adjacent_chains:
                        break
                else:
                    log(LogLevel.INFO1, 'adjacent search failed...')
                    break

                chains.update(adjacent_chains)
                found_by_adjacents.update(adjacent_chains)
                known_chain_idxs = max(adjacent_chains)

                for chain_idxs in sorted(adjacent_chains):
                    debug_fn(chain_idxs)

            wander_records[wander_chain_idxs] = found_by_adjacents

                
            # -----------------------------------------------------------------

            wander_search_index = max(chains)[0] + 1

        # Iterate over all wander_chains to look for
        # ones with the appropriate amount of adjacent_chains.
        nominated_wander_chains = set()

        for wander_chain, adjacent_chains in wander_records.items():
            if len(adjacent_chains) > threshold_n_child_chains:
                nominated_wander_chains.add(wander_chain)

        if not nominated_wander_chains:
            return chains

        nominated_wander_chains = sorted(nominated_wander_chains)
        reform_chains = set()

        for nominated_wander_chain in nominated_wander_chains:
            log(LogLevel.INFO1, f'presenting to search backwards {" ".join(map(str,nominated_wander_chain))}...')

            reform_chains.update(wander_records[nominated_wander_chain])
            known_chain_idxs = nominated_wander_chain

            while True:
                log(LogLevel.INFO1, f'adjacent search backwards on {" ".join(map(str,known_chain_idxs))}...')
                for search_dist in range(1, adj_max_search_dist+1):
                    adjacent_chains = self.adjacent_search(
                        outputs, known_chain_idxs,

                        min_search_dist=search_dist,
                        max_search_dist=search_dist,

                        cover_percentage=adj_cover_percentage,
                        max_n_results_per_dist=1,
                        max_vram_use=adj_max_vram_use,

                        forward=False
                    ).difference(chains)

                    if adjacent_chains:
                        break
                else:
                    log(LogLevel.INFO1, 'adjacent search backwards failed...')
                    break

                reform_chains.update(adjacent_chains)
                known_chain_idxs = min(adjacent_chains)

                for chain_idxs in sorted(adjacent_chains):
                    debug_fn(chain_idxs)

        return reform_chains

