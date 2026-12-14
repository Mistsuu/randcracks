import os

from sage.all import GF, load, zero_matrix

from .encodings import int2vec

DIR = os.path.dirname(__file__)

# Temper matrix
T    = load(DIR + "/T.sobj")
Tinv = T**-1

# Special vector
a = int2vec(0x9908B0DF, 32)

# MT19937 LFSR matrix
M = zero_matrix(GF(2), 19937, 19937)
a = list(map(int,f'{0x9908B0DF:032b}'[::-1]))
for i in range(19937 - 32):
    M[i, i+32] = 1
for i in range(32):
    M[-32+i, 397*32-31+i] = 1
for i in range(32-2):
    M[-32+i, i+2] = 1
for i in range(32):
    M[-32+i, 1] = a[i]
M[-2, 0] = 1

