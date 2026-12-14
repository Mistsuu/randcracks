import sys
import threading
from os.path import dirname

if dirname(__file__) not in sys.path:
    sys.path.append(dirname(__file__))

from capi import CRelationFinder

from core.logger import LogLevel, log


class MT19937RelationFinder:
    def __init__(self,
        N: int,
        lvls: tuple[int, ...],
        cover_percentage: float = 0.9,
        batch_size: int = 100_000_000,
        max_ram_use: float | str = '27G',
        max_vram_use: float | str = '3.5G',
        init_global_state: bool = True              # If only run adjacent search 
    ) -> None:
        lib = CRelationFinder(N, lvls, cover_percentage, batch_size, max_ram_use, max_vram_use)
        if not lib.build():
            raise ImportError("cannot build library")
        if not lib.load():
            raise ImportError("cannot load library")
        if init_global_state and not lib.init():
            raise ImportError("cannot init library")

        self.lib = lib

    def __del__(self):
        if hasattr(self, "lib"):
            self.lib.cleanup()
            self.lib.unload()

    def wander_search(self, 
        outputs: list[int], 
        start_index: int = 0, 
        end_index: int | None = None,
        max_n_founds: int = 1,
        reset_state_when_finish: bool = True,
    ) -> set[tuple[int, ...]]:
        """
        In order to both doing GPU search &
        CPU load next index batch, you should
        use v2 function.
        """

        start_index = min(start_index, len(outputs) - 1)
        start_index = max(start_index, 0)

        if end_index is None:
            end_index = len(outputs) - 1

        end_index = min(end_index, len(outputs) - 1)
        end_index = max(end_index, 0)
        if end_index < start_index:
            return set()

        chains: set[tuple[int, ...]] = set() 
        n_founds = 0

        while n_founds < max_n_founds:
            commit_new_batch_to_gpu_fn = self.lib.dispatch_load_next_chain_idxs_batch()
            if commit_new_batch_to_gpu_fn is None:
                break

            # Erronous case, but let's just return an empty list.
            if not commit_new_batch_to_gpu_fn():
                return chains

            for i in range(start_index, end_index + 1):
                get_result_fn = self.lib.dispatch_search_one_chain(outputs, i)

                chain_idxs = get_result_fn()
                if chain_idxs is None:
                    continue
                chains.add(chain_idxs)

                n_founds += 1
                if n_founds >= max_n_founds:
                    break

        # To reuse later for different start_index
        if reset_state_when_finish:
            self.lib.cpu_clear_global_state()
            self.lib.cpu_init_global_state()

        return chains

    def wander_search_v2(self, 
        outputs: list[int], 
        start_index: int = 0, 
        end_index: int | None = None,
        max_n_founds: int = 1,
        reset_state_when_finish: bool = True,
    ) -> set[tuple[int, ...]]:
        """
        This function uses multithreading. But it fails
        to compete with _v1 function, simply because most
        searches finished at the first iteration
        """

        start_index = min(start_index, len(outputs) - 1)
        start_index = max(start_index, 0)

        if end_index is None:
            end_index = len(outputs) - 1

        end_index = min(end_index, len(outputs) - 1)
        end_index = max(end_index, 0)
        if end_index < start_index:
            return set()

        commit_new_batch_to_gpu_fn = self.lib.dispatch_load_next_chain_idxs_batch()
        if commit_new_batch_to_gpu_fn is None:
            return set()
        if not commit_new_batch_to_gpu_fn():
            return set()

        chains: set[tuple[int, ...]] = set() 
        n_founds = 0

        threads = []
        results = [(set(), 0), None]

        def get_result_loop():
            loop_chains: set[tuple[int, ...]] = set()
            loop_n_founds = 0

            for i in range(start_index, end_index + 1):
                get_result_fn = self.lib.dispatch_search_one_chain(outputs, i)

                chain_idxs = get_result_fn()
                if chain_idxs is None:
                    continue
                loop_chains.add(chain_idxs)

                loop_n_founds += 1
                if loop_n_founds + n_founds >= max_n_founds:
                    break

            results[0] = (loop_chains, loop_n_founds)

        def load_next_gpu_batch_fn():
            results[1] = self.lib.dispatch_load_next_chain_idxs_batch()

        while n_founds < max_n_founds:
            t = threading.Thread(target=get_result_loop)
            threads.append(t)

            t = threading.Thread(target=load_next_gpu_batch_fn)
            threads.append(t)

            for t in threads:
                t.start()

            for t in threads:
                t.join()

            chains.update(results[0][0])
            n_founds += results[0][1]
            if n_founds >= max_n_founds:
                break

            commit_new_batch_to_gpu_fn = results[1]
            if commit_new_batch_to_gpu_fn is None:
                break
            if not commit_new_batch_to_gpu_fn():
                break


        # To reuse later for different start_index
        if reset_state_when_finish:
            self.lib.cpu_clear_global_state()
            self.lib.cpu_init_global_state()

        return chains

    def adjacent_search(self,
        outputs: list[int], 
        prev_chain_idxs: tuple[int, ...],
        min_search_dist: int = 1,  # This parameter may be set to the hundreds...
        max_search_dist: int = 16, # This parameter may be set to the hundreds...
        cover_percentage: float = 0.99,
        max_n_results_per_dist: int = 16,
        max_vram_use: int = 1<<30,
        forward: bool = True,
    ) -> set[tuple[int, ...]]:
        """
        This function does not depend on the libraries' global memory.
        So if you want to solely use this function, initialize the class
        with init_global_state = False to save up memory.
        """
        if max_vram_use == 0:
            if not forward:
                raise NotImplementedError("v0 function doesn't support backward search")
            if min_search_dist != 1:
                raise NotImplementedError("v0 function doesn't support min_search_dist != 1")

            chains = self.lib.bruteforce_from_known_result_v0(
                outputs, prev_chain_idxs, max_search_dist
            )
        else:
            chains = self.lib.bruteforce_from_known_result_v1(
                outputs, prev_chain_idxs, 
                min_search_dist, max_search_dist,
                cover_percentage, max_n_results_per_dist,
                max_vram_use, 
                forward
            )
        
        # Erronous case, but let's just return for now.
        if chains is None:
            log(LogLevel.ERROR, 'adjacent_search failed for unknown reason.')
            return set() 

        return chains


