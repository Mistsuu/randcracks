import contextlib
import os


@contextlib.contextmanager
def pushd(new_dir: str):
    cur_dir = os.getcwd()
    os.chdir(new_dir)
    try:
        yield
    finally:
        os.chdir(cur_dir)
