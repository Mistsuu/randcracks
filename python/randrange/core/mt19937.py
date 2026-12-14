
w, n, m, r = 32, 624, 397, 31
a = 0x9908B0DF
f = 1812433253

u, d = 11, 0xFFFFFFFF
s, b =  7, 0x9D2C5680
t, c = 15, 0xEFC60000
l    = 18

class MT19937:
    def __init__(self, state: list[int]) -> None:
        assert len(state) == 624
        self.state = state

    def advance(self) -> None:
        s = (self.state[0] & 0x80000000) | (self.state[1] & 0x7fffffff)
        sA = s >> 1
        if s & 0x1 == 0x1:
            sA ^= a

        sn = self.state[m] ^ sA
        self.state = self.state[1:] + [sn]

    def getrandbits32(self) -> int:
        y = self.state[0]
        y = y ^ ((y >> u) & d)
        y = y ^ ((y << s) & b)
        y = y ^ ((y << t) & c)
        y = y ^  (y >> l)
        self.advance()

        return y

    def getrandbits(self, nbits: int) -> int:
        shift = 0
        value = 0
        for remaining_bits in range(nbits, 0, -32):
            random32 = self.getrandbits32()
            if remaining_bits < 32:
                random32 >>= 32 - remaining_bits
            value |= random32 << shift
            shift += 32
        return value

    def randbytes(self, nbytes: int) -> bytes:
        return self.getrandbits(nbytes * 8).to_bytes(nbytes, 'little')

    def random(self) -> float:
        a = self.getrandbits32() >> 5
        b = self.getrandbits32() >> 6
        return ((a<<26) + b) / (2**53)

    def randbelow(self, n: int) -> int:
        # I just copied from the source
        if not n:
            return 0
        
        k = n.bit_length()       # don't use (n-1) here because n can be 1
        r = self.getrandbits(k)  # 0 <= r < 2**k
        while r >= n:
            r = self.getrandbits(k)
        return r
    
    def randrange(self, start: int, stop: int) -> int:
        return self.randbelow(stop - start) + start

