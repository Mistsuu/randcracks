import argparse  # noqa: I001
import sys
from os.path import dirname
from typing import Any

from jinja2 import Environment, FileSystemLoader, meta, select_autoescape

from argtypes import (
    valid_batch_size,
    valid_cover_percentage,
    valid_lvl,
    valid_N,
    valid_size,
)
from utils.code_formatter import line_continuation
from utils.contexts import pushd
from utils.math import round_2exp

if dirname(dirname(dirname(__file__))) not in sys.path:
    sys.path.append(dirname(dirname(dirname(__file__))))

from core.chain_stats import sorted_offset_stat
from core.logger import LogLevel, log
from core.relations import get_contrib_offsets, max_contrib_offset

# --------- arg parser ------------------------------------------------------------------

def get_args():
    parser = argparse.ArgumentParser(usage='%(prog)s [options]')
    parser.add_argument('-N',                     required=True,       type=valid_N)
    parser.add_argument('--lvls',                 required=True,       type=valid_lvl, nargs='+')
    parser.add_argument('--cover_percentage',     default=0.9,         type=valid_cover_percentage, 
                        help="Number of brute force cases we want to cover. Set this number to low value if the program uses too much RAM.")
    parser.add_argument('--batch_size',           default=1<<27,       type=valid_batch_size, 
                        help="Number of relations items allocated in GPU used to brute force.")
    parser.add_argument('--max_vram_use',         default=3.5*(1<<30), type=valid_size, 
                        help="Limit of VRAM usage. Currently set to 3G. (yeah that's my machine's)")
    return parser.parse_args()

args = get_args()

# --------- context ---------------------------------------------------------------------

ctx = {}
def update_ctx(data: dict[str, Any]):
    ctx.update(data)
def get_ctx(key: str):
    return ctx.get(key, None)

# --------- context ---------------------------------------------------------------------

N:                    int             = args.N
lvls:                 tuple[int, ...] = tuple(sorted(args.lvls))
cover_percentage:     float           = args.cover_percentage
batch_size:           int             = args.batch_size
max_vram_use:         float           = args.max_vram_use
update_ctx({ 
    "batch_size": batch_size,
    "is_chain_fn": f"is_chain_{N.bit_length()}_lvls_{'_'.join(map(str, sorted(lvls)))}",
    "gaps_list": f"lvls_{'_'.join(map(str, sorted(lvls)))}_offsets",
    "p": N / (2**N.bit_length()),
})


def define_chain_props():
    # chain_length: number of items in a chain
    global chain_length
    chain_length = len(get_contrib_offsets(lvls)) + 1
    update_ctx({ "chain_length": chain_length })
    update_ctx({ "chain_span": max_contrib_offset(lvls) })


def define_offsets_list():
    global offsets_stats
    offsets = get_contrib_offsets(lvls)
    offsets_stats = sorted_offset_stat(N, lvls, cover_percentage)
    update_ctx({
        "offsets_lists": [[idx for idx, _ in offsets_stats[offset]] for offset in offsets ],
    })


_SIZEOFS = {
    "uint8_t": 1,
    "uint16_t": 2,
    "uint32_t": 4,
    "uint64_t": 8,
}

def define_algo_structs_props():
    offsets = get_contrib_offsets(lvls)
    offsets_stats_sizes = [ len(offsets_stats[offset]) for offset in offsets ]

    # To hold index list
    idx_list_compact_type = None
    match max(offsets_stats_sizes):
        case l if l < 256:
            idx_list_compact_type = "uint8_t"
        case l if l < 65536:
            idx_list_compact_type = "uint16_t"
        case l:
            idx_list_compact_type = "uint32_t"

    global idx_list_item_size_compact
    idx_list_item_size_compact = _SIZEOFS[idx_list_compact_type] * (chain_length - 1)

    update_ctx({
        "idx_list_compact_type": idx_list_compact_type,
        "idx_list_item_size": idx_list_item_size_compact 
    })


def adjust_struct_alignments():
    idx_list_item_size_aligned = round_2exp(idx_list_item_size_compact)

    # Now we can pre-compute the prominent RAM usage
    # to warn the user with low-end compute like me :)
    estimated_minimal_vram_usage = idx_list_item_size_compact * batch_size

    if estimated_minimal_vram_usage > max_vram_use:
        raise ValueError( "Oh no, you have overshoot your VRAM budget... At least"
                         f" {estimated_minimal_vram_usage} bytes"
                         f" = {estimated_minimal_vram_usage/1024} KB"
                         f" = {estimated_minimal_vram_usage/1024/1024} MB"
                         f" = {estimated_minimal_vram_usage/1024/1024/1024} GB" 
                         f" of VRAM will be used :V")

    estimated_vram_usage = estimated_minimal_vram_usage

    # Try to rack up idx_list_compact first,
    # because they're used on VRAM
    if idx_list_item_size_aligned > idx_list_item_size_compact:
        diff_mem_usage = (idx_list_item_size_aligned - idx_list_item_size_compact) * batch_size
        if estimated_vram_usage + diff_mem_usage <= max_vram_use:
            update_ctx({ 
                "idx_list_item_size": idx_list_item_size_aligned,
                "idx_list_compact_type_align": idx_list_item_size_aligned 
            })
            estimated_vram_usage += diff_mem_usage


def render_final_code():
    with pushd(dirname(__file__)):
        codegen_env = Environment(
            loader=FileSystemLoader("./templates/"),
            autoescape=select_autoescape(),
            trim_blocks=True,
            lstrip_blocks=True,
        )
        assert codegen_env.loader is not None

        codegen_env.filters.update({
            "line_continuation": line_continuation
        })

        src, _, _ = codegen_env.loader.get_source(codegen_env, "lib.cu.j2")
        vars_to_declare = meta.find_undeclared_variables(codegen_env.parse(src))
        for key in vars_to_declare:
            if key not in ctx:
                log(LogLevel.WARNING, f'lib.cu.j2 template not declared variable \"{key}\"')

        print(codegen_env.get_template("lib.cu.j2").render(**ctx))

define_chain_props()
define_offsets_list()
define_algo_structs_props()
adjust_struct_alignments()
render_final_code()


