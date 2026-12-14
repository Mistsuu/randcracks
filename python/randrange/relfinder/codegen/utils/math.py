
def round_2exp(x: int):
    """
    Round x to 2^e > x
    """
    if x == 0:
        return 0

    if x & (x-1) != 0:
        return 1<<(x.bit_length())

    return x

def align(x: int, n: int) -> int:
    return (x + (n-1)) // n * n

if __name__ == '__main__':
    print(round_2exp(5))
    print(align(5, 4))


