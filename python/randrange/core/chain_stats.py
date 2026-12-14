import numpy as np

from functools import cache
from sage.all import RR, log
from scipy import stats

from .relations import get_contrib_offsets

def get_offset_prob(N, p=0.5, eps=1e-10):
    assert 0.5 <= p < 1
    assert 0 <= eps <= 1 

    eps = eps / 2
    left, right = stats.binom.ppf([eps, 1-eps], N, p=p)
    x = np.arange(int(left)+1, int(right)+1)
    y = stats.binom.pmf(x, N, p=p)

    assert len(x) == len(y)
    return x.tolist(), y

@cache
def prepare_offset_stat(N: int, lvls: tuple[int, ...], cover_percentage: float = 0.9):
    """
    Notations:
        - N: randrange(N)
        - lvls: levels participating
        - cover_percentage: percentage of cases covered

    Example (not provided from real code, but just for mere visualization):
    lvls = [1, 2] returns offsets [19, 36]

    stats = [
        [(19, 0.04), (20, 0.05), (21, 0.03)], # possible offsets of 19 after rejection and their probabilities
        [(36, 0.07), (37, 0.08)]              # possible offsets of 36 after rejection and their probabilities
    ]
    """
    
    contrib_offsets = get_contrib_offsets(lvls)

    bits = N.bit_length()
    p = N / (2**bits)
    eps = 1 - (RR(cover_percentage) ** (1/len(contrib_offsets)))
    
    stats = {} 
    for offset in contrib_offsets:
        offset_stat = []
        for idx, prob in zip(*get_offset_prob(offset, p, eps)):
            offset_stat.append((idx, prob))
        stats[offset] = offset_stat
    
    return stats

@cache
def sorted_offset_stat(N: int, lvls: tuple[int, ...], cover_percentage: float):
    """
    NOTE: This function returns the probability in logarithmetic form
    in order to optimize the sum heap.
    """
    stats = prepare_offset_stat(N, lvls, cover_percentage)

    for offset, stat in stats.items():
        stat = sorted(stat, key=lambda idx_and_prob: -idx_and_prob[1])
        stat = [(idx, log(prob)) for idx, prob in stat]
        stats[offset] = stat
    
    return stats

