import argparse  # noqa: I001
import math
import itertools
import sys

from jinja2 import (
    Environment, 
    select_autoescape, 
    FileSystemLoader, 
    meta
)
from typing import Any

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

from os.path import dirname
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
    parser.add_argument('--max_ram_use',          default=27<<30,      type=valid_size, 
                        help="Limit of RAM usage. Currently set to 27G. (yeah that's my machine's)")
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
max_ram_use:          float           = args.max_ram_use
max_vram_use:         float           = args.max_vram_use
update_ctx({ 
    "batch_size": batch_size,
    "is_chain_fn": f"is_chain_{N.bit_length()}_lvls_{'_'.join(map(str, sorted(lvls)))}"
})


def define_chain_props():
    # brute_force_length: idk how to name it
    global brute_force_length
    brute_force_length = len(get_contrib_offsets(lvls))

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
        "offsets_lists":         [ [idx     for idx,       _ in offsets_stats[offset]] for offset in offsets ],
        "log_proboffsets_lists": [ [logprob for   _, logprob in offsets_stats[offset]] for offset in offsets ],
    })


def balance_two_halves_idxs_list():
    global offsets_stats_sizes
    offsets = get_contrib_offsets(lvls)
    offsets_stats_sizes = [ len(offsets_stats[offset]) for offset in offsets ]
    total_cover_size = math.prod(offsets_stats_sizes) 

    best_subset_idxs = []
    best_heuristic = total_cover_size * 1000 

    for k in range(1, brute_force_length//2+1):
        for list_idxs in itertools.combinations(range(brute_force_length), k):
            curr_subsets_lens = [ offsets_stats_sizes[i] for i in list_idxs ]
            prod_subsets_lens = math.prod(curr_subsets_lens)
            if prod_subsets_lens > math.sqrt(total_cover_size):
                continue

            curr_heuristic = abs(math.sqrt(total_cover_size) - prod_subsets_lens)
            if best_heuristic > curr_heuristic:
                best_heuristic = curr_heuristic
                best_subset_idxs = list_idxs

    global lhalf_idxs
    global rhalf_idxs
    lhalf_idxs = best_subset_idxs
    rhalf_idxs = [ i for i in range(brute_force_length) if i not in lhalf_idxs ]
    update_ctx({ 
        "lhalf_idxs": lhalf_idxs, 
        "rhalf_idxs": rhalf_idxs 
    })


_SIZEOFS = {
    "uint8_t": 1,
    "uint16_t": 2,
    "uint32_t": 4,
    "uint64_t": 8,
}

def define_algo_structs_props():
    # Thanks to the way we partitions the sorted sum arrays, the number of items
    # in the two half sum heap always equals to the smaller half.
    global estimate_lhalf_sum_items
    global estimate_rhalf_sum_items
    estimate_lhalf_sum_items = math.prod(offsets_stats_sizes[idx] for idx in lhalf_idxs)
    estimate_rhalf_sum_items = math.prod(offsets_stats_sizes[idx] for idx in rhalf_idxs)
    assert estimate_lhalf_sum_items <= estimate_rhalf_sum_items
    update_ctx({
        "estimate_lhalf_sum_items": estimate_lhalf_sum_items,
        "estimate_rhalf_sum_items": estimate_rhalf_sum_items,
        "estimate_two_half_sum_items": estimate_lhalf_sum_items,
    })

    # These values are simple to fill, so we fill first
    global lhalf_sum_type
    global rhalf_sum_type
    lhalf_sum_type = f"sum_{len(lhalf_idxs)}"
    if len(lhalf_idxs) == len(rhalf_idxs):
        rhalf_sum_type = lhalf_sum_type
        two_half_sum_type = f"two_sum_{len(lhalf_idxs)}"
    else:
        rhalf_sum_type = f"sum_{len(rhalf_idxs)}"
        two_half_sum_type = f"sum_{len(lhalf_idxs)}_{len(rhalf_idxs)}"

    update_ctx({
        "lhalf_sum_type": lhalf_sum_type,
        "rhalf_sum_type": rhalf_sum_type,
        "two_half_sum_type": two_half_sum_type,
        "lhalf_sum_container_type": "float",
        "rhalf_sum_container_type": "float",
        "two_half_sum_container_type": "float",
    })


    # For other values, we need to try align the fields before assigning the types.
    # To be honest I don't know if it works, but I'm paranoid so...
    lhalf_max_stats_sizes = max(offsets_stats_sizes[idx] for idx in lhalf_idxs)
    rhalf_max_stats_sizes = max(offsets_stats_sizes[idx] for idx in rhalf_idxs)
    if lhalf_sum_type == rhalf_sum_type:
        lhalf_max_stats_sizes = max(lhalf_max_stats_sizes, rhalf_max_stats_sizes)
   
    lhalf_sum_idx_list_type = None
    lhalf_sum_idx_list_size = len(lhalf_idxs) 
    match lhalf_max_stats_sizes.bit_length():
        case l if 0 < l <= 8:
            lhalf_sum_idx_list_type = "uint8_t"
        case l if l <= 16:
            lhalf_sum_idx_list_type = "uint16_t"
        case l:
            raise ValueError(f"you shouldn't do this: one of the indices on the lhalf-sum uses {l} bits")

    global lhalf_sum_item_size_compact
    lhalf_sum_item_size_compact = 4 + _SIZEOFS[lhalf_sum_idx_list_type] * lhalf_sum_idx_list_size

    update_ctx({
        "lhalf_sum_idx_list_type": lhalf_sum_idx_list_type,
        "lhalf_sum_item_size": lhalf_sum_item_size_compact
    })


    # Only used when lhalf_sum_type != rhalf_sum_type
    rhalf_sum_idx_list_type = None
    rhalf_sum_idx_list_size = len(rhalf_idxs) 
    match rhalf_max_stats_sizes.bit_length():
        case l if 0 < l <= 8:
            rhalf_sum_idx_list_type = "uint8_t"
        case l if l <= 16:
            rhalf_sum_idx_list_type = "uint16_t"
        case _:
            raise ValueError(f"you shouldn't do this: one of the indices on the rhalf-sum uses {l} bits")

    global rhalf_sum_item_size_compact
    rhalf_sum_item_size_compact = 4 + _SIZEOFS[rhalf_sum_idx_list_type] * rhalf_sum_idx_list_size

    update_ctx({ 
        "rhalf_sum_idx_list_type": rhalf_sum_idx_list_type,
        "rhalf_sum_item_size": rhalf_sum_item_size_compact,
    })


    # Two halves sum type: merging lhalf & rhalf sums
    two_half_sum_idx_list_type = None
    match estimate_lhalf_sum_items.bit_length():
        case l if 0 < l <= 8:
            two_half_sum_idx_list_type = "uint8_t"
        case l if l <= 16: 
            two_half_sum_idx_list_type = "uint16_t"
        case l if l <= 32:
            two_half_sum_idx_list_type = "uint32_t"
        case l if l <= 64:
            two_half_sum_idx_list_type = "uint64_t"
        case l:
            raise ValueError(f"you shouldn't do this: one of the indices on the two-half-sum uses {l} bits")

    global two_half_sum_item_size_compact
    two_half_sum_item_size_compact = 4 + _SIZEOFS[two_half_sum_idx_list_type] * 2

    update_ctx({ 
        "two_half_sum_idx_list_type": two_half_sum_idx_list_type,
        "two_half_sum_item_size": two_half_sum_item_size_compact
    })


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
    lhalf_sum_item_size_aligned = round_2exp(lhalf_sum_item_size_compact)
    rhalf_sum_item_size_aligned = round_2exp(rhalf_sum_item_size_compact)
    two_half_sum_item_size_aligned = round_2exp(two_half_sum_item_size_compact)
    idx_list_item_size_aligned = round_2exp(idx_list_item_size_compact)

    # Now we can pre-compute the prominent RAM usage
    # to warn the user with low-end compute like me :)
    estimated_minimal_vram_usage = idx_list_item_size_compact * batch_size

    if lhalf_sum_type == rhalf_sum_type: # happens 99% of the time
        estimated_minimal_ram_usage = (
            lhalf_sum_item_size_compact * (estimate_lhalf_sum_items + estimate_rhalf_sum_items)
          + two_half_sum_item_size_compact * estimate_lhalf_sum_items
          + idx_list_item_size_compact * batch_size
        )
    else:
        estimated_minimal_ram_usage = (
            lhalf_sum_item_size_compact * estimate_lhalf_sum_items
          + rhalf_sum_item_size_compact * estimate_rhalf_sum_items
          + two_half_sum_item_size_compact * estimate_lhalf_sum_items
          + idx_list_item_size_compact * batch_size
        )

    if estimated_minimal_ram_usage > max_ram_use:
        raise ValueError( "yo you gotta bring to SSD :) because at least"
                         f" {estimated_minimal_ram_usage} bytes"
                         f" = {estimated_minimal_ram_usage/1024} KB"
                         f" = {estimated_minimal_ram_usage/1024/1024} MB"
                         f" = {estimated_minimal_ram_usage/1024/1024/1024} GB" 
                         f" of RAM will be used :V")

    if estimated_minimal_vram_usage > max_vram_use:
        raise ValueError( "Oh no, you have overshoot your VRAM budget... At least"
                         f" {estimated_minimal_vram_usage} bytes"
                         f" = {estimated_minimal_vram_usage/1024} KB"
                         f" = {estimated_minimal_vram_usage/1024/1024} MB"
                         f" = {estimated_minimal_vram_usage/1024/1024/1024} GB" 
                         f" of VRAM will be used :V")

    estimated_ram_usage = estimated_minimal_ram_usage
    estimated_vram_usage = estimated_minimal_vram_usage

    # Try to rack up idx_list_compact first,
    # because they're used on VRAM
    if idx_list_item_size_aligned > idx_list_item_size_compact:
        diff_mem_usage = (idx_list_item_size_aligned - idx_list_item_size_compact) * batch_size
        if (  estimated_vram_usage + diff_mem_usage <= max_vram_use 
          and estimated_ram_usage  + diff_mem_usage <= max_ram_use ):
            update_ctx({ 
                "idx_list_item_size": idx_list_item_size_aligned,
                "idx_list_compact_type_align": idx_list_item_size_aligned 
            })
            estimated_vram_usage += diff_mem_usage
            estimated_ram_usage += diff_mem_usage

    # I believe these are the 2nd most needed of
    # caching, because the heap_push and heap_pop
    # might read this structure sequentially,
    # but I have no proof, so I might be wrong?
    if lhalf_sum_item_size_aligned > lhalf_sum_item_size_compact:
        if lhalf_sum_type != rhalf_sum_type:
            diff_mem_usage = (lhalf_sum_item_size_aligned - lhalf_sum_item_size_compact) * estimate_lhalf_sum_items
        else:
            diff_mem_usage = (lhalf_sum_item_size_aligned - lhalf_sum_item_size_compact) * (estimate_lhalf_sum_items + estimate_rhalf_sum_items)
        if estimated_ram_usage + diff_mem_usage <= max_ram_use:
            update_ctx({ 
                "lhalf_sum_type_align": lhalf_sum_item_size_aligned,
                "lhalf_sum_item_size": lhalf_sum_item_size_aligned
            })
            estimated_ram_usage += diff_mem_usage

    if lhalf_sum_type != rhalf_sum_type and rhalf_sum_item_size_aligned > rhalf_sum_item_size_compact:
        diff_mem_usage = (rhalf_sum_item_size_aligned - rhalf_sum_item_size_compact) * estimate_rhalf_sum_items
        if estimated_ram_usage + diff_mem_usage <= max_ram_use:
            update_ctx({ 
                "rhalf_sum_type_align": rhalf_sum_item_size_aligned,
                "rhalf_sum_item_size": rhalf_sum_item_size_aligned
            })
            estimated_ram_usage += diff_mem_usage

    # I believe this is the last of importance
    # despite being the most of usage. This is because
    # heap_push and heap_pop doesn't give a shit about
    # caching. But again, I have no proof.
    if two_half_sum_item_size_aligned > two_half_sum_item_size_compact:
        diff_mem_usage = (two_half_sum_item_size_aligned - two_half_sum_item_size_compact) * estimate_lhalf_sum_items
        if estimated_ram_usage + diff_mem_usage <= max_ram_use:
            update_ctx({ 
                "two_half_sum_type_align": two_half_sum_item_size_aligned,
                "two_half_sum_item_size": two_half_sum_item_size_aligned
            })
            estimated_ram_usage += diff_mem_usage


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

        src, _, _ = codegen_env.loader.get_source(codegen_env, "lib.c.j2")
        vars_to_declare = meta.find_undeclared_variables(codegen_env.parse(src))
        for key in vars_to_declare:
            if key not in ctx:
                log(LogLevel.WARNING, f'lib.c.j2 template not declared variable \"{key}\"')

        print(codegen_env.get_template("lib.c.j2").render(**ctx))

define_chain_props()
define_offsets_list()
balance_two_halves_idxs_list()
define_algo_structs_props()
adjust_struct_alignments()
render_final_code()


