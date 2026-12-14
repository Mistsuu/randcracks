"""
Message to the future me:
        >>> # NOTE: change here if change eval mechanism <<<
    Search for this string and modify code there if evaluation mechanism has changed.

"""

import argparse
import sys
from os.path import dirname

from sage.all import GF, Matrix

if dirname(dirname(dirname(__file__))) not in sys.path:
    sys.path.append(dirname(dirname(dirname(__file__))))

from core.encodings import vec2int
from core.relations import (
    get_contrib_indices,
    get_contrib_offsets,
    get_supported_bits_range,
    get_zero_relation,
)

# ---------------------------------------------------------------------------------------

def join_define_lines(define_string: str) -> str:
    lines = define_string.rstrip('\n ').split('\n')

    start_iline = 0
    for i, line in enumerate(lines):
        if line.strip().startswith("#define "):
            start_iline = i
            break

    lines = lines[start_iline:]
    if len(lines) == 1:
        return define_string

    max_line_width = max(len(x) for x in lines)
    prettified_lines = [ line.ljust(max_line_width + 2) + "\\" for line in lines[:-1] ]

    return "\n".join(prettified_lines + [lines[-1]])

# --------- parse args ------------------------------------------------------------------

def get_valid_lvl(lvl) -> int:
    lvl = int(lvl, 0)
    if lvl <= 0:
        raise argparse.ArgumentTypeError(f"not supported {lvl = } < 0")
    return lvl

def get_args():
    parser = argparse.ArgumentParser(usage='%(prog)s [options]')
    parser.add_argument('--lvls', default=[],    nargs='+',            type=get_valid_lvl)
    parser.add_argument('--cuda', default=False, action='store_const', const=True)
    return parser.parse_args()

args = get_args()

# --------- context ---------------------------------------------------------------------

lvls:        tuple[int, ...] = tuple(sorted(args.lvls))
FOR_CUDA:    bool            = args.cuda
HEADER_ONLY: bool            = (len(args.lvls) == 0)

def encode_lvls(lvls: tuple[int, ...]):
    return f'lvls_{"_".join(map(str, lvls))}'

# --------- utils ---------------------------------------------------------------------------

GF2 = GF(2)

def all_equal(iterator):
    iterator = iter(iterator)
    try:
        first = next(iterator)
    except StopIteration:
        return True
    return all(first == x for x in iterator)

def get_matrices_in_relation(lvls: tuple[int, ...], bits: int):
    expr = get_zero_relation(1, bits, lvls)
    
    # Special level 0: For o1
    matrices = {}
    matrices[0] = Matrix(GF2, [expr[f'O1_{b}'] for b in range(32-bits, 32)])

    for lvl in lvls:
        indices = get_contrib_indices((lvl,))[1:]

        M = []
        for b in range(32-bits, 32):
            # For this trick to work
            assert all_equal(expr[f'O{i}_{b}'] for i in indices)

            M.append(expr[f'O{indices[0]}_{b}'])

        matrices[lvl] = Matrix(GF2, M)

    return matrices

def encode_matrix(M: Matrix) -> list[int]:
    return [vec2int(row) for row in M]


# --------- cdefs -----------------------------------------------------------------------

def cdef_includes():
    print("""
#include <stddef.h>
#include <stdint.h>
    """.strip())
    print()


def cdef_uint64_t_arr(arr: list[int], varname: str):
    assert all(0 <= x < 2**64 for x in arr), "arr cannot fit in uint64_t array"

    if FOR_CUDA:
        print(f'__device__ constexpr uint64_t {varname}[{len(arr)}] = {{')
    else:
        print(f'static const uint64_t {varname}[{len(arr)}] = {{')

    for i in range(0, len(arr), 4):
        if i != 0:
            print(',')
        line = ' '*4 + ", ".join(f'0x{x:x}ULL' for x in arr[i:i+4])
        print(line, end='')
    print('\n};')
    print()


def cdef_mul():
    if FOR_CUDA:
        shift_logic = ("""
      uint64_t mask = -(uint64_t)(lv_copy & 0x1);
      rv ^= mask & M[_i_];
        """.strip(' ').strip('\n'))
    else:
        shift_logic = ("""
      if (lv_copy & 0x1)
        rv ^= M[_i_];
        """.strip(' ').strip('\n'))

    print(join_define_lines(f"""
// rv = lv * M
#define mul(rv, lv, M) 
  do {{
    uint64_t lv_copy = lv;
    rv = 0;
    {"_Pragma(\"GCC unroll 128\")" if not FOR_CUDA else ""}
    for (size_t _i_ = 0; _i_ < sizeof(M) / sizeof(uint64_t); ++_i_) {{
{shift_logic}
      lv_copy >>= 1;
    }}
  }} while(0);
    """).strip())
    print()


class MatrixMulOptimizer:
    """
    I don't have much idea on this. I just
    decided to replace all of the places where
    the shifts can be.

    Assuming there's a primitive mul(); that
    multiplies vector * Matrix.

    Vector is placed within an uint64_t type,
    but can be {nbits} bits long.
    """
    def __init__(self, nbits: int, r_var: str, l_var: str, M_var: str, M_def: Matrix) -> None:
        self.nbits = nbits
        self.r_var = r_var
        self.l_var = l_var
        self.M_var = M_var
        self.M = M_def

        # Harboring the steps to run this matrix multiplication
        self.code_steps = []

        self.optimize()

    def optimize(self) -> None:
        MUL_MASK = 2**self.nbits - 1
        hexwidth = (self.nbits + 3) // 4

        # remove the bits where we multiply with 0 :)
        # (probably the compiler is smart enough)
        for r_start, row in enumerate(self.M):
            if row == 0:
                MUL_MASK &= ~(1<<r_start)

        # identify the parts in multiplication
        # we can shift, and replace vector multiplication
        # with & and << (or >>)
        visited_rows = set()
            
        for r_start, row in enumerate(self.M):
            if r_start in visited_rows:
                continue
            if row.hamming_weight() != 1:
                continue
            
            current_rampage = [r_start]

            c_start = row.list().index(1)
            for r_search in range(r_start+1, self.M.dimensions()[0]):
                if c_start + r_search - r_start >= self.M.dimensions()[1]:
                    break
                if self.M[r_search].hamming_weight() != 1:
                    continue
                if self.M[r_search][c_start + r_search - r_start] == 0:
                    continue
                current_rampage.append(r_search)
            
            LSHIFT = c_start - r_start
            SHIFT_MASK = 0
            for r in current_rampage:
                SHIFT_MASK |= (1<<r)

            if SHIFT_MASK == 2**self.nbits - 1:
                code = f"{self.l_var}"
            else:
                code = f"{self.l_var} & 0x{SHIFT_MASK:0{hexwidth}x}ULL"
            if LSHIFT > 0:
                code = f'({code}) << {LSHIFT}'
            elif LSHIFT < 0:
                code = f'({code}) >> {-LSHIFT}'
            code = f'{self.r_var} ^= {code};'

            self.code_steps.append(code)
            visited_rows.update(current_rampage)
            MUL_MASK &= ~SHIFT_MASK

        if MUL_MASK == 2**self.nbits - 1:
            self.code_steps.insert(0, f"mul({self.r_var}, {self.l_var}, {self.M_var});")
        elif MUL_MASK != 0:
            self.code_steps.insert(0, f"mul({self.r_var}, {self.l_var} & 0x{MUL_MASK:0{hexwidth}x}ULL, {self.M_var});")


    def cdef_matrices(self) -> None:
        cdef_uint64_t_arr(
            encode_matrix(self.M), self.M_var
        )


def cdef_is_chain(lvls: tuple[int, ...], bits: int):
    matrices = get_matrices_in_relation(lvls, bits)

    mul_ops = {}
    for lvl in (0,) + lvls:
        r_var = f"v{lvl}"
        l_var = f"g{lvl}"
        M_var = f'M{lvl}_{bits}_{encode_lvls(lvls)}'
        mul_ops[lvl] = MatrixMulOptimizer(
            bits,
            r_var, l_var, M_var, matrices[lvl]
        )

    # ===============================================================================

    for lvl in (0,) + lvls:
        mul_ops[lvl].cdef_matrices()

    # ===============================================================================

    if FOR_CUDA:
        print("__device__ __forceinline__")
    else:
        print("__attribute__((visibility(\"default\")))")

    print(f"""
uint8_t is_chain_{bits}_{encode_lvls(lvls)}(
  {",\n  ".join([f"const uint64_t o{i}" for i in get_contrib_indices(lvls)])}
) {{
    """.strip(' ').strip('\n'))

    for lvl in (0,) + lvls:
        if lvl == 0:
            loop_indices = (1,)
        else:
            loop_indices = get_contrib_indices((lvl,))[1:]

        print(f"""
  const uint64_t g{lvl} = ({"^".join(f'o{i}' for i in loop_indices)});
  uint64_t       v{lvl} = 0;
        """.strip(' ').strip('\n'))

        for step in mul_ops[lvl].code_steps:
            print("  ", end='')
            print(step)

    print(f"""
  return ({"^".join(f'v{lvl}' for lvl in (0,) + lvls)}) == 0;
}}
    """.strip(' ').strip('\n'))
    print()


def cdef_offsets(lvls: tuple[int, ...]):
    indices = get_contrib_indices(lvls)
    offsets = get_contrib_offsets(lvls)
    
    print(f"const size_t {encode_lvls(lvls)}_offsets[{len(offsets)}] = {{ ", end='')
    print(", ".join(map(str, offsets)), end='')
    print(" };")
    print(f"const size_t {encode_lvls(lvls)}_max_offset = {indices[-1] - indices[0]};")
    print()


# --------- main ------------------------------------------------------------------------

if HEADER_ONLY:
    cdef_includes()
    cdef_mul()
    sys.exit(0)

lbits_range, rbits_range = get_supported_bits_range(lvls)
if not lbits_range or not rbits_range:
    sys.exit(0)

for bits in range(lbits_range, rbits_range+1):
    cdef_is_chain(lvls, bits)

cdef_offsets(lvls)

