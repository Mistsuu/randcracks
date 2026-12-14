import time
from functools import cache

from sage.all import GF, Matrix, vector
from tqdm import trange

from .encodings import int2vec, vec2int
from .logger import LogLevel, log
from .mathobjs import M, T
from .mt19937 import MT19937


@cache 
def _M623():
    t = time.time()
    M623 = M**623
    log(LogLevel.INFO1, f'compute M^623 took {time.time() - t} seconds...')
    return M623


def crack_instance(
    outputs: list[int], 
    output2state_idx_map: list[int | None], 
    N: int,
    heuristic: float = 1.3
):
    assert 0 < N < 2**32

    bits = N.bit_length()
    M623 = _M623()
    S    = Matrix(GF(2), 0, 19938, sparse=False)
    TMP  = M623 * M

    cache_i = 623
    S_rank = 0
    for i in (bar := trange(len(outputs))):
        state_i = output2state_idx_map[i]
        if state_i is None:
            continue

        assert state_i >= 1
        while state_i > cache_i:
            TMP *= M623
            cache_i += 623

        mat_i = ((state_i-1) % 623)

        R = (T * TMP[
                    1 + mat_i*32 : 
                    1 + mat_i*32 + 32
                 ])[-bits:]

        S = S.stack(R.augment(int2vec(outputs[i], bits)))
        if S.dimensions()[0] >= 19937 * heuristic: # just a heuristic so that we don't echelonize too much near the end :-)
            S.echelonize(algorithm='m4ri')

            S_rank = S.rank()
            S      = S[:S_rank]
            if S_rank == 19937:
                bar.set_description_str('done')
                break

        bar.set_description_str(f'S.nrows == {S.dimensions()[0]}, {S_rank = }')
        bar.update()

    bar.close()

    assert S_rank == 19937, ValueError(f"solver has multiple or zero solutions: {S_rank = }")

    init_state = S[:, :19937].solve_right(vector(S[:, 19937:].T))

    # We don't need to recover full states[0],
    # because the update function only cares
    # about the 31-th bit
    seed_states = [int(init_state[0]) << 31]
    for i in range(1, 624):
        seed_states.append(vec2int(init_state[1 + i*32 - 32 : 1 + i*32]))

    rng = MT19937(seed_states)

    # Need to match with the newest RNG state
    window = []
    for _ in range(len(outputs)):
        window.append(rng.randbelow(N))

    # What's wrong with the size of the loop,
    # do you want it to run forever :P ?
    for i in range(len(outputs) * 2): 
        if window == outputs:
            break
        window.pop(0)
        window.append(rng.randbelow(N))

    assert window == outputs, ValueError("sorry this is an exact solver")

    return rng

