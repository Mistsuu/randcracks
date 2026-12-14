from collections.abc import Iterable

import numpy as np


def compute_hampel_cutoffs(window, n_sigma=3.0, k=1.4826, width=0.1):
    med = np.median(window)
    mad = k * np.median(np.abs(window - med))
    if mad > 0:
        return (med - n_sigma * mad, med + n_sigma * mad)
    return (med-width, med+width)

class HampelRefiner:
    def __init__(self, 
        chains: Iterable[tuple[int, ...]],

        window_size: int = 10,
        n_sigma: float = 3.0,
        k: float = 1.4826,
        width: float = 0.1,
    ) -> None:
        self.chains = sorted(chains)
        self.chain_size = len(self.chains[0])
        assert all(len(chain) == self.chain_size for chain in self.chains)

        self.window_size = window_size
        self.hampel_args = {
            "n_sigma": n_sigma,
            "k": k,
            "width": width,
        }

    def __detect_statistical_outliers(self):
        gaps = [[] for _ in range(self.chain_size - 1)]
        for chain in self.chains:
            for ii in range(self.chain_size - 1):
                gaps[ii].append(chain[ii+1] - chain[ii])

        # Applying Hampel filter to every gap list,
        # if one of them falling out, we will mark
        # chain #i as an outlier.
        outliers_idxs = set()
        for gap_list in gaps:
            for i, gap in enumerate(gap_list):
                if i in outliers_idxs:
                    continue

                window = gap_list[
                      max(i - self.window_size, 0)
                    : min(i + self.window_size, len(gap_list))
                ]

                l, r = compute_hampel_cutoffs(window, **self.hampel_args)
                if not l <= gap <= r:
                    outliers_idxs.add(i)

        return outliers_idxs

    def refine(self):
        outliers_idxs = self.__detect_statistical_outliers()
        return [ chain 
            for i, chain in enumerate(self.chains) 
                if i not in outliers_idxs ]

