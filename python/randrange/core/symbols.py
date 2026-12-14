import re


def generate_state_varnames(i):
    return [f"S{i}_{b}" for b in range(32)]

def generate_output_varnames(i):
    return [f"O{i}_{b}" for b in range(32)]

def state_or_output_varname(var: str):
    return re.match('[OS]-?\\d+_\\d+', var) is not None

def offset_varname_index(var: str, d: int) -> str:
    match = re.match('([OS])(-?\\d+)(_\\d+)', var)
    assert match is not None
    return match.group(1) + str(int(match.group(2)) + d) + match.group(3)

