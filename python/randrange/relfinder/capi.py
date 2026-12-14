import contextlib
import ctypes
import fcntl
import hashlib
import json
import os
import subprocess
import sys
from os.path import dirname

from codegen.argtypes import valid_size

if dirname(dirname(__file__)) not in sys.path:
    sys.path.append(dirname(dirname(__file__)))

from core.logger import LogLevel, log
from core.relations import (
    get_contrib_offsets,
    get_supported_bits_range,
    max_contrib_offset,
)


@contextlib.contextmanager
def pushd(new_dir: str):
    cur_dir = os.getcwd()
    os.chdir(new_dir)
    try:
        yield
    finally:
        os.chdir(cur_dir)

@contextlib.contextmanager
def system_lock(path="/tmp/build-randrange-libs.lock"):
    with open(path, "w") as mutexfile:
        fcntl.flock(mutexfile, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(mutexfile, fcntl.LOCK_UN)


GEN_LIB_PATH = "./gens"
LIB_DIR_PATH = os.path.realpath(os.path.dirname(__file__))

class HeapOpaque(ctypes.Structure):
    _fields_ = [
       ("data", ctypes.c_void_p),
       ("size", ctypes.c_size_t),
       ("cap",  ctypes.c_size_t),
    ]

def assign_cpu_lib_funcs(lib: ctypes.CDLL) -> None:
    # void cleanup();
    lib.cleanup.argtypes = []
    lib.cleanup.restype = None

    # uint8_t init();
    lib.init.argtypes = []
    lib.init.restype = None

    # uint8_t init_global_state();
    lib.init_global_state.argtypes = []
    lib.init_global_state.restype = ctypes.c_uint8

    # void clear_global_state();
    lib.clear_global_state.argtypes = []
    lib.clear_global_state.restype = None

    # idx_list_compact* next_chain_idxs_batch(
    #   size_t* ptr_batch_size
    # );
    lib.next_chain_idxs_batch.argtypes = [ctypes.POINTER(ctypes.c_size_t)]
    lib.next_chain_idxs_batch.restype = ctypes.c_void_p # Opaque struct as it is consistent with the GPU library.

    # uint8_t bruteforce_from_known_result(
    #   const uint32_t* outputs,
    #   const size_t    output_size,
    #   idx_list*       chain_idxs,   // This parameter will get destroyed if found new one. Please backup first :)
    #   const size_t    max_search_dist
    # );
    lib.bruteforce_from_known_result.argtypes = [
        ctypes.POINTER(ctypes.c_uint32),
        ctypes.c_size_t,
        ctypes.c_void_p,
        ctypes.c_size_t,
    ]
    lib.bruteforce_from_known_result.restype = ctypes.c_uint8

def assign_gpu_lib_funcs(lib: ctypes.CDLL) -> None:
    # uint8_t init_global_memory(const size_t H_n_indices);
    lib.init_global_memory.argtypes = [ctypes.c_size_t]
    lib.init_global_memory.restype = ctypes.c_uint8

    # void cleanup_global_memory();
    lib.cleanup_global_memory.argtypes = []
    lib.cleanup_global_memory.restype = None

    # uint8_t cache_idx_list(
    #   const idx_list_compact* H_indices,
    #   const size_t            H_n_indices
    # );
    lib.cache_idx_list.argtypes = [
        ctypes.c_void_p,
        ctypes.c_size_t,
    ]
    lib.cache_idx_list.restype = ctypes.c_uint8

    # void dispatch_search(
    #   const size_t    i0,
    #   const uint32_t* H_outputs,
    #   const size_t    H_output_size
    # );
    lib.dispatch_search.argtypes = [
        ctypes.c_size_t,
        ctypes.POINTER(ctypes.c_uint32),
        ctypes.c_size_t,
    ]
    lib.dispatch_search.restype = None

    # uint8_t sync_get_chain(idx_list* H_result);
    lib.sync_get_chain.argtypes = [ctypes.c_void_p]
    lib.sync_get_chain.restype = ctypes.c_uint8

    # uint8_t bruteforce_from_known_result_xxx(     // Return value: true == run without errors, false == run has errors
    #   const uint32_t* outputs,
    #   const size_t    output_size,
    #   const idx_list* prev_result, 
    #
    #   idx_list*       results,                    // List of possible results that we allocated first.
    #   size_t*         n_results,                  // The original size of results: It will be overwritten.
    #
    #   const size_t    search_dist,
    #   const double    cover_percentage,
    #   const size_t    max_vram_use
    # )
    lib.bruteforce_from_known_result_fwd.argtypes = [
        ctypes.POINTER(ctypes.c_uint32),
        ctypes.c_size_t,
        ctypes.c_void_p,
        ctypes.c_void_p,
        ctypes.POINTER(ctypes.c_size_t),
        ctypes.c_size_t,
        ctypes.c_double,
        ctypes.c_size_t,
    ]
    lib.bruteforce_from_known_result_fwd.restype = ctypes.c_uint8

    lib.bruteforce_from_known_result_bck.argtypes = [
        ctypes.POINTER(ctypes.c_uint32),
        ctypes.c_size_t,
        ctypes.c_void_p,
        ctypes.c_void_p,
        ctypes.POINTER(ctypes.c_size_t),
        ctypes.c_size_t,
        ctypes.c_double,
        ctypes.c_size_t,
    ]
    lib.bruteforce_from_known_result_bck.restype = ctypes.c_uint8

class CRelationFinder:
    """
    CRelationFinder:
        Interface to C-functions that finds
        MT19937 relations. This includes automated
        code generators / builders for C-files.

        Requires gcc and nvcc for building files.

        When running program, set env DEBUG=1 for debug messages.
    """

    def __init__(self,    
        N: int,
        lvls: tuple[int, ...],
        cover_percentage: float,
        batch_size: int,
        max_ram_use: float | str,
        max_vram_use: float | str,
    ) -> None:
        self.N = N
        self.lvls = lvls
        self.cover_percentage = cover_percentage
        self.batch_size = batch_size
        self.max_ram_use = valid_size(str(max_ram_use))
        self.max_vram_use = valid_size(str(max_vram_use))

        # Cache this.
        self.chain_len = len(get_contrib_offsets(lvls)) + 1


    def ensure_build_dir_exists(self):
        with pushd(LIB_DIR_PATH):
            os.makedirs(GEN_LIB_PATH, exist_ok=True)

    def get_build_hash(self) -> str:
        h = hashlib.sha256()
        h.update(str(self.N).encode())
        h.update(str(self.lvls).encode())
        h.update(str(self.cover_percentage).encode())
        h.update(str(self.batch_size).encode())
        h.update(str(self.max_ram_use).encode())
        h.update(str(self.max_vram_use).encode())
        return h.hexdigest()[:16]

    def gpu_c_path(self) -> str:
        return os.path.join(GEN_LIB_PATH, self.get_build_hash() + ".cu")
    def cpu_c_path(self) -> str:
        return os.path.join(GEN_LIB_PATH, self.get_build_hash() + ".c")
    def cpu_so_path(self) -> str:
        return os.path.join(GEN_LIB_PATH, self.get_build_hash() + ".cpu.so")
    def gpu_so_path(self) -> str:
        return os.path.join(GEN_LIB_PATH, self.get_build_hash() + ".gpu.so")
    def chain_c_path(self) -> str:
        return os.path.join(GEN_LIB_PATH, "chain.h")
    def chain_cuda_path(self) -> str:
        return os.path.join(GEN_LIB_PATH, "chain.cuh")
    def chain_built_info_path(self) -> str:
        return os.path.join(GEN_LIB_PATH, "chain_built.json")

    def is_parameters_supported(self) -> bool:
        l, r = get_supported_bits_range(self.lvls)
        if l is None or r is None:
            return False
        return l <= self.N.bit_length() <= r

    def is_built(self) -> bool:
        log(LogLevel.DEBUG, f"checking build status of {self.gpu_so_path()}")
        return (
                os.path.exists(self.cpu_so_path())
            and os.path.exists(self.gpu_so_path())
        )

    def build(self) -> bool:
        with system_lock(), pushd(LIB_DIR_PATH):
            self.ensure_build_dir_exists()

            if not self.is_parameters_supported():
                return False

            if self.is_built():
                return True

            return self._build()

    def _gen_gpu_source(self) -> bool:
        # Generate source code for GPU library
        # tuned for a particular N
        with open(self.gpu_c_path(), "wb") as gpu_lib_file:
            try:
                subprocess.run(
                      ['python3', "codegen/gen_cuda_lib.py"]
                    + ['-N', str(self.N)]
                    + ['--lvls'] + list(map(str, self.lvls))
                    + ['--cover_percentage', str(self.cover_percentage)]
                    + ['--batch_size', str(self.batch_size)]
                    + ['--max_vram_use', str(self.max_vram_use)],
                    stdout=gpu_lib_file,
                    check=True
                )
                return True
            except FileNotFoundError as e:
                log(LogLevel.ERROR, f"python3 not found! error: {e}")
                return False
            except subprocess.CalledProcessError as e:
                log(LogLevel.ERROR, f"gen_cuda_lib failed to run! error: {e}")
                return False

    def _build_gpu_source(self):
        try:
            subprocess.run(
                  ["nvcc", "-O3"]
                + ["-arch=native"]
                + ["--ptxas-options", "-O3 -v --allow-expensive-optimizations true"]
                + ["-Xcompiler", "-fPIC -shared -O3 -march=native -std=c++20 -funroll-all-loops -Wall"] # g++ as nvcc's host compiler
                + ["-Xlinker", "-s"]
                + ["-o", self.gpu_so_path()]
                + [self.gpu_c_path()]
                + ["-diag-suppress", "177"],    # Some generated code has some variables unused, which raises warning.
                check=True
            )
            return True
        except FileNotFoundError as e:
            log(LogLevel.ERROR, f"nvcc not found! error: {e}")
            return False
        except subprocess.CalledProcessError as e:
            log(LogLevel.ERROR, f"build CUDA library failed. this is when you should open an issue to my github page. error: {e}")
            return False

    def _gen_cpu_source(self):
        with open(self.cpu_c_path(), "wb") as cpu_lib_file:
            try:
                subprocess.run(
                      ['python3', "codegen/gen_c_lib.py"]
                    + ['-N', str(self.N)]
                    + ['--lvls'] + list(map(str, self.lvls))
                    + ['--cover_percentage', str(self.cover_percentage)]
                    + ['--batch_size', str(self.batch_size)]
                    + ['--max_ram_use', str(self.max_ram_use)]
                    + ['--max_vram_use', str(self.max_vram_use)],
                    stdout=cpu_lib_file,
                    check=True
                )
                return True
            except FileNotFoundError as e:
                log(LogLevel.ERROR, f"python3 not found! error: {e}")
                return False
            except subprocess.CalledProcessError as e:
                log(LogLevel.ERROR, f"gen_c_lib failed to run! error: {e}")
                return False

    def _build_cpu_source(self):
        try:
            subprocess.run(
                  ["gcc", "-O3", "-march=native", "-s"]
                + ["-std=c23"]                                           # c23 supports typeof(var->field)
                + ["-msse2", "-msse4.1", "-msse4.2", "-mavx", "-mavx2"] # Sorry, this is me spamming flags
                + [self.cpu_c_path()]
                + ["-lpthread", "-fPIC", "-shared"]
                + ["-o", self.cpu_so_path()],
                check=True
            )
            return True
        except FileNotFoundError as e:
            log(LogLevel.ERROR, f"gcc not found! error: {e}")
            return False
        except subprocess.CalledProcessError as e:
            log(LogLevel.ERROR, f"build C library failed. this is when you should open an issue to my github page. error: {e}")
            return False


    def _are_chain_fns_built(self) -> bool:
        if not os.path.exists(self.chain_built_info_path()):
            return False

        with open(self.chain_built_info_path(), "r") as chain_built_info_file:
            return list(self.lvls) in json.load(chain_built_info_file).get("lvls", [])

    def _mark_chain_fns_as_built(self):
        info = {}
        if os.path.exists(self.chain_built_info_path()):
            info = json.load(open(self.chain_built_info_path(), "r"))  # noqa: SIM115
        info["lvls"] = info.get("lvls", [])
        info["lvls"].append(list(self.lvls))
        
        json.dump(info, open(self.chain_built_info_path(), "w"))  # noqa: SIM115

    def _gen_is_chain_fns(self) -> bool:
        if self._are_chain_fns_built():
            return True

        def build_fn(outfile, gen_args: list = []):  # noqa: B006
            try:
                subprocess.run(
                    ['python3', "codegen/gen_ischain_lib.py"] + gen_args,
                    stdout=outfile,
                    check=True
                )
                return True
            except FileNotFoundError as e:
                log(LogLevel.ERROR, f"python3 not found! error: {e}")
                return False
            except subprocess.CalledProcessError as e:
                log(LogLevel.ERROR, f"gen_ischain_lib failed to run with args: {gen_args}! error: {e}")
                return False

        # If this process is interrupted in the middle of the build,
        # it is very likely that compiling this will cause error.
        if not os.path.exists(self.chain_c_path()):
            with open(self.chain_c_path(), "w") as chain_c_file:
                if not build_fn(chain_c_file):
                    return False
        if not os.path.exists(self.chain_cuda_path()):
            with open(self.chain_cuda_path(), "w") as chain_cuda_file:
                if not build_fn(chain_cuda_file, ["--cuda"]):
                    return False

        with open(self.chain_c_path(), "a") as chain_c_file:
            if not build_fn(chain_c_file, ['--lvls'] + list(map(str, self.lvls))):
                return False
        with open(self.chain_cuda_path(), "a") as chain_cuda_file:
            if not build_fn(chain_cuda_file, ["--cuda"] + ['--lvls'] + list(map(str, self.lvls))):
                return False

        self._mark_chain_fns_as_built()
        return True


    def _build(self) -> bool:
        return (
                self._gen_is_chain_fns()
            and self._gen_gpu_source()
            and self._build_gpu_source()
            and self._gen_cpu_source()
            and self._build_cpu_source()
        )

    def _load_cpu_lib(self):
        try:
            return ctypes.CDLL(self.cpu_so_path())
        except OSError as e:
            log(LogLevel.ERROR, f'{self.cpu_so_path()} not found. what the hell? error: {e}')
        return None

    def _load_gpu_lib(self):
        try:
            return ctypes.CDLL(self.gpu_so_path())
        except OSError as e:
            log(LogLevel.ERROR, f'{self.gpu_so_path()} not found. what the hell? error: {e}')
        return None


    def load(self) -> bool:
        with pushd(LIB_DIR_PATH):
            cpu_lib = self._load_cpu_lib()
            if not cpu_lib:
                return False

            gpu_lib = self._load_gpu_lib()
            if not gpu_lib:
                return False

        assign_cpu_lib_funcs(cpu_lib)
        assign_gpu_lib_funcs(gpu_lib)
            
        self.cpu_lib = cpu_lib
        self.gpu_lib = gpu_lib
        return True

    def unload(self):
        pass


    def gpu_init_global_memory(self):
        if self.gpu_lib.init_global_memory(self.batch_size) == 0:
            log(LogLevel.ERROR, 'gpu lib: failed to init_global_memory')
            return False

        return True

    def gpu_cleanup_global_memory(self):
        """
        If GPU is too expensive, and you need to call bruteforce_from_known_result_v1(),
        you can call this to free currently used GPU and reallocate later
        by calling gpu_init_global_memory.
        """
        self.gpu_lib.cleanup_global_memory()

    def cpu_init_global_state(self):
        if self.cpu_lib.init_global_state() == 0:
            log(LogLevel.ERROR, 'cpu lib: failed to init_global_state')
            return False
        return True

    def cpu_clear_global_state(self):
        self.cpu_lib.clear_global_state()


    def init(self) -> bool:
        if self.cpu_lib.init() == 0: 
            log(LogLevel.ERROR, 'cpu lib: failed to init')
            return False

        if not self.cpu_init_global_state():
            self.cpu_lib.cleanup()
            return False

        if not self.gpu_init_global_memory():
            self.cpu_lib.cleanup()
            return False

        return True

    def cleanup(self):
        self.cpu_lib.cleanup()
        self.gpu_cleanup_global_memory()


    def dispatch_load_next_chain_idxs_batch(self):
        c_batch_size = ctypes.c_size_t(self.batch_size)
        c_indices = self.cpu_lib.next_chain_idxs_batch(
            ctypes.byref(c_batch_size)
        )

        # Nothing else to do, so don't cache to GPU
        if c_batch_size.value == 0:
            return None

        def commit_chain_idxs_to_gpu() -> bool:
            """
            Requires gpu_init_global_memory()
            """
            ret = self.gpu_lib.cache_idx_list(c_indices, c_batch_size)
            if ret == 0:
                log(LogLevel.ERROR, 'cache_idx_list failed')
            return ret != 0

        return commit_chain_idxs_to_gpu

    
    def dispatch_search_one_chain_(self, outputs: list[int], start_index: int = 0):
        output_size = len(outputs)
        c_outputs   = (ctypes.c_uint32 * output_size)(*outputs)
        self.gpu_lib.dispatch_search(
            start_index,
            c_outputs,
            output_size
        )

        c_chain_idxs = (ctypes.c_size_t * self.chain_len)(*([0] * self.chain_len))
        def obtain_result_chain() -> tuple[int, ...] | None:
            ret = self.gpu_lib.sync_get_chain(c_chain_idxs)
            return tuple(c_chain_idxs[:]) if ret != 0 else None

        return obtain_result_chain

    def dispatch_search_one_chain(self, outputs: list[int], start_index: int = 0):
        # Quick path: Even if it is impossible to find
        # more chains, we still have to use GPU to loop
        # through all the possible indices, so doing this
        # is much faster
        if (start_index < 0 
         or start_index >= len(outputs) 
         or start_index + max_contrib_offset(self.lvls) >= len(outputs)):
            return lambda: None

        return self.dispatch_search_one_chain_(outputs, start_index)


    """
    The bruteforce functions exists independently
    from other functions (i.e, they don't share
    any global state what-so-ever), so you can 
    free the global resources while using these functions.

    _v0 version use pure bruteforce, so no additional memory
    is used, while _v1 requires heap creation in the CPU with 
    a maximum GPU amount is reserved for caching indices.
    """
    def bruteforce_from_known_result_v0(
        self, outputs: list[int], 
        prev_chain_idxs: tuple[int, ...], 
        max_search_dist: int = 8            # Don't set this too high ( >= 8 )
    ) -> set[tuple[int, ...]] | None:
        assert len(prev_chain_idxs) == self.chain_len

        output_size  = len(outputs)
        c_outputs    = (ctypes.c_uint32 * output_size)(*outputs)
        c_chain_idxs = (ctypes.c_size_t * self.chain_len)(*prev_chain_idxs)

        ret = self.cpu_lib.bruteforce_from_known_result(
            c_outputs, 
            output_size, 
            c_chain_idxs,
            max_search_dist
        )
        if ret == 0:
            return None

        return { tuple(c_chain_idxs[:]) }


    def bruteforce_from_known_result_v1(
        self, outputs: list[int], 
        prev_chain_idxs: tuple[int, ...],
        min_search_dist: int = 1,  # This parameter may be set to the hundreds...
        max_search_dist: int = 16, # This parameter may be set to the hundreds...
        cover_percentage: float = 0.99,
        max_n_results_per_dist: int = 16,
        max_vram_use: int = 1<<30,
        forward: bool = True
    ) -> set[tuple[int, ...]] | None:
        assert len(prev_chain_idxs) == self.chain_len

        output_size       = len(outputs)
        c_outputs         = (ctypes.c_uint32 * output_size)(*outputs)
        c_prev_chain_idxs = (ctypes.c_size_t * self.chain_len)(*prev_chain_idxs)
        c_results         = (ctypes.c_size_t * (self.chain_len * max_n_results_per_dist))()

        results: set[tuple[int, ...]] = set()

        if forward:
            bruteforce_fn = self.gpu_lib.bruteforce_from_known_result_fwd
        else:
            bruteforce_fn = self.gpu_lib.bruteforce_from_known_result_bck

        for search_dist in range(min_search_dist, max_search_dist + 1):
            c_n_results = ctypes.c_size_t(max_n_results_per_dist)

            run_without_errors = bruteforce_fn(
                c_outputs, 
                output_size,
                c_prev_chain_idxs,

                c_results,
                ctypes.byref(c_n_results),

                search_dist,
                cover_percentage,
                max_vram_use
            )
            if run_without_errors == 0:
                log(LogLevel.ERROR, 'bruteforce_from_known_result error')
                return None

            for i in range(c_n_results.value):
                results.add(tuple(
                    c_results[i * self.chain_len : (i+1) * self.chain_len]
                ))

        return results

