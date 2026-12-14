from sage.all import GF, vector
from sage.structure.element import Vector as VectorType

GF2 = GF(2)

def int2vec(state: int, bits: int = 32):
    v = []
    for _ in range(bits):
        v.append(state & 0x1)
        state >>= 1
    return vector(GF2, v)

def vec2int(v: VectorType):
    return int(''.join(map(str, v))[::-1], 2)

