from bisect import bisect_left
from collections.abc import Iterable


def lis_outliers_idxs(items):
    seq_tails       = [-10000000] # seq_tails[l] == current tail of a sequence of length l
    seq_tails_idx   = [-1]
    prev_idx_in_seq = []

    for i, x in enumerate(items):
        j = bisect_left(seq_tails, x)

        if j == len(seq_tails):
            seq_tails.append(x)
            seq_tails_idx.append(i)
        else:
            seq_tails[j] = x
            seq_tails_idx[j] = i

        prev_idx_in_seq.append(seq_tails_idx[j-1])
    
    lis_idxs = set()

    p = seq_tails_idx[-1]
    while p != -1:
        lis_idxs.add(p)
        p = prev_idx_in_seq[p]

    return {i for i in range(len(items)) if i not in lis_idxs}


class LISRefiner:
    def __init__(self, 
        chains: Iterable[tuple[int, ...]],
    ) -> None:
        self.chains = sorted(chains)
        self.chain_size = len(self.chains[0])
        assert all(len(chain) == self.chain_size for chain in self.chains)

    def __detect_outliers(self):
        outliers_idxs = set()
        for ii in range(self.chain_size):
            outliers_idxs.update(
                lis_outliers_idxs([chain[ii] for chain in self.chains])
            )
        return outliers_idxs

    def refine(self):
        outliers_idxs = self.__detect_outliers()
        return [ chain 
            for i, chain in enumerate(self.chains) 
                if i not in outliers_idxs ]

