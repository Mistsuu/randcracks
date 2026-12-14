"""
Message to the future me:
        >>> # NOTE: change here if change eval mechanism <<<
    Search for this string and modify code there if evaluation mechanism has changed.

Notations:
    - oi: "o"utput corresponds to state index "i".
    - Moi: matrix "M" * oi, which is represented as a vector :)
    - X: the matrix that transforms o[i] before adding with o[i+396] & o[i+623]
    - Y: the matrix that hosts the vector to check linear dependancies with o[i+396], o[i+623] and o[i]
    - lvl: level, a concept dedicated to my notation of distance from o[i].

    o[i+1188]   o[i+1415]   o[i+1642]   o[i+1869]          <- level 3
       \\__________//           \\_________//
              |                        |
           o[i+792]   o[i+1019]    o[i+1246]               <- level 2
              \\________//\\___________//
                    |            |
                 o[i+396]     o[i+623]                     <- level 1
                    \\__________//
                           |
                          o[i]                             <- level 0
"""

from sage.all import matrix
from functools import cache

from .encodings import GF2
from .VectorExpr import VectorExpr
from .symbols import offset_varname_index
from .symexprs import oi
from .symmaps import (
    temper_map,
    merge_396_623_map,
    untemper_map
)

@cache
def get_relation(state_index: int, bits: int, lvl: int) -> tuple[VectorExpr, VectorExpr]:
    """
    Get relation at level lvl such that:
        lhs = rhs
    """
    assert bits > 0
    if lvl <= 1:
        lhs = rhs = (
              oi(state_index + 396)[-bits:]
            + oi(state_index + 623)[-bits:]
        )
    else:
        lhs0, rhs0 = get_relation(state_index + 396, bits, lvl-1)
        lhs1, rhs1 = get_relation(state_index + 623, bits, lvl-1)

        lhs = lhs0 + lhs1
        rhs = rhs0 + rhs1

    lhs = lhs(temper_map(state_index + 396))(temper_map(state_index + 623))
    lhs = lhs(merge_396_623_map(state_index))
    lhs = lhs(merge_396_623_map(state_index - 1))
    lhs = lhs(untemper_map(state_index))

    return lhs, rhs


@cache
def get_relation_optimized(state_index: int, bits: int, lvl: int) -> tuple[VectorExpr, VectorExpr]:
    """
    Get relation at level lvl such that:
        lhs = rhs
    """
    assert bits > 0
    if lvl <= 1:
        lhs = rhs = (
              oi(1 + 396)[-bits:]
            + oi(1 + 623)[-bits:]
        )
    else:
        lhs0, rhs0 = get_relation_optimized(1 + 396, bits, lvl-1)
        lhs1, rhs1 = get_relation_optimized(1 + 623, bits, lvl-1)

        lhs = lhs0 + lhs1
        rhs = rhs0 + rhs1

    lhs = lhs(temper_map(1 + 396))(temper_map(1 + 623))
    lhs = lhs(merge_396_623_map(1))
    lhs = lhs(merge_396_623_map(0))
    lhs = lhs(untemper_map(1))

    # Much faster because we use the cached results
    # of get_relation_optimized(1, ...) to derive this
    lhs = VectorExpr({
        offset_varname_index(var, state_index - 1): lhs[var] for var in lhs.vars
    })
    rhs = VectorExpr({
        offset_varname_index(var, state_index - 1): rhs[var] for var in rhs.vars
    })

    return lhs, rhs

@cache
def concatenate_relations(state_index: int, bits: int, lvls: tuple[int, ...]) -> tuple[VectorExpr, VectorExpr]:
    lhs, rhs = VectorExpr(), VectorExpr()

    for lvl in lvls:
        lhs_, rhs_ = get_relation_optimized(state_index, bits, lvl)
        lhs |= lhs_
        rhs |= rhs_

    return lhs, rhs

def get_var_contrib(varnames: list[str]) -> set[str]:
    s = set()
    for v in varnames:
        if v.startswith('O'):
            s.add(v.split('_')[0])
    return s

@cache
def get_zero_relation(state_index: int, bits: int, lvls: tuple[int, ...] = (1,)) -> VectorExpr:
    """
    Returns the concatenated relations at levels lvls,
    turns it into one that only involves the known output
    bits that equals 0
    """
    # lhs == rhs
    lhs, rhs = concatenate_relations(state_index, bits, lvls)

    # expr == 0
    expr = lhs + rhs

    known_vars = set() 
    for var in expr.vars:
        if not var.startswith('O'):
            continue
        if any(var.endswith(f'_{b}') for b in range(32-bits, 32)):
            known_vars.add(var)

    # Multiplying with ker(C) helps
    # removes the unknown variables
    C = []
    for var in expr.vars:
        if var not in known_vars:
            C.append(expr[var])
    C = matrix(GF2, C)

    return C.right_kernel_matrix() * expr

# -------------------------------------------------------------------------------------------

@cache
def get_contrib_indices(lvls: tuple[int, ...]):
    if not lvls:
        raise ValueError("empty lvls")
    
    # NOTE: change here if change eval mechanism
    eval_expr = get_zero_relation(1, 32, lvls)

    return sorted([int(v[1:]) for v in get_var_contrib(eval_expr.vars)])

@cache
def get_contrib_offsets(lvls: tuple[int, ...]):
    indices = sorted(get_contrib_indices(lvls))
    offsets = [ indices[ii+1] - indices[ii] for ii, _ in enumerate(indices[:-1]) ]
    return offsets

@cache
def max_contrib_offset(lvls: tuple[int, ...]):
    # NOTE: change here if change eval mechanism
    return sum(get_contrib_offsets(lvls))

# -------------------------------------------------------------------------------------------

def get_supported_bits_range(lvls: tuple[int, ...]):
    try:
        left = None 
        for bits in range(2, 33):
            if get_zero_relation(1, bits, lvls) != 0:
                left = bits
                break

        right = None
        for bits in range(32, 1, -1):
            if 0 < get_zero_relation(1, bits, lvls).dim <= 64:
                right = bits
                break

        return left, right

    except ValueError:
        pass 

    return None, None


