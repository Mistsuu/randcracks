import argparse
import re


def valid_lvl(lvl) -> int:
    lvl = int(lvl, 0)
    if lvl <= 0:
        raise argparse.ArgumentTypeError(f"not supported {lvl = } < 0")
    return lvl

def valid_N(N):
    N = int(N, 0)
    if N <= 0 or N >= 2**32:
        raise argparse.ArgumentTypeError(f"{N = } isn't in (0, 2^32)")
    return N

def valid_cover_percentage(cover_percentage):
    cover_percentage = float(cover_percentage)
    if cover_percentage < 0 or cover_percentage > 1:
        raise argparse.ArgumentTypeError(f"{cover_percentage = } invalid. Must be between 0 and 1.")
    return cover_percentage

def valid_batch_size(batch_size):
    batch_size = int(batch_size, 0)
    if batch_size < 0:
        raise argparse.ArgumentTypeError(f"{batch_size = }, whatcha gotta brute eh?")
    return batch_size

_SIZES = {
    "B": 1<<10,
    "K": 1<<10,
    "M": 1<<20,
    "G": 1<<30,
    "T": 1<<40, # wow, are you rich or something?
}
def valid_size(size: str):
    try:
        parsed_size = float(size)
        if parsed_size < 0:
            raise argparse.ArgumentTypeError(f"size = {parsed_size} is not allowed to be < 0")
        return parsed_size
    except ValueError:
        pass

    units = ''.join(_SIZES.keys())
    if not (match := re.match(f"([0-9]+(?:\\.[0-9]+)?)([{units}])", size)):
        raise argparse.ArgumentTypeError(f"invalid size format: {size = } must be floats ending with {'/'.join(units)}")

    return float(match.group(1)) * _SIZES[match.group(2)]

