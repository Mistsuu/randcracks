import bisect
import hashlib
import random
import sys
from os.path import dirname

if dirname(dirname(__file__)) not in sys.path:
    sys.path.append(dirname(dirname(__file__)))

from core.relations import get_contrib_indices


def binsearch(arr: list, val):
    i = bisect.bisect_left(arr, val)
    if i == len(arr) or arr[i] != val:
        return None
    return i


def seed_random(seed: int|bytes):
    random.seed(hashlib.sha256(str(seed).encode()).digest())
    for _ in range(random.randint(10000, 20000)):
        random.randint(10000, 20000)


def generate_random_instance(N: int, n_outputs: int, seed: int|bytes = 20000):
    seed_random(seed)
    outputs = [ random.randrange(N) for _ in range(n_outputs) ]

    seed_random(seed)
    out2state_index_map = []

    j = 0 
    for i in range(len(outputs)):
        while random.getrandbits(N.bit_length()) != outputs[i]:
            j += 1

        out2state_index_map.append(j)
        j += 1

    out2state_index_map = [o - out2state_index_map[0] for o in out2state_index_map]

    def get_chain(start_idx: int, lvls: tuple[int, ...]):
        actual_chain = []
        for i in range(len(get_contrib_indices(lvls))):
            actual_state_idx = out2state_index_map[start_idx] + get_contrib_indices(lvls)[i] - 1
            output_idx = binsearch(out2state_index_map, actual_state_idx)
            if output_idx is None:
                return None
            actual_chain.append(output_idx)
        return tuple(actual_chain)

    def is_valid_chain(chain: tuple[int, ...], lvls: tuple[int, ...]):
        return get_chain(chain[0], lvls) == chain

    return outputs, get_chain, is_valid_chain
