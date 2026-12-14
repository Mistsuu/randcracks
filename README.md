# `randcracks`: Tools to crack random functions.

# Introduction
This repository will provide tools to crack random algorithm. It is made **100%** for educational purposes only *(and fun **:>**)*. 

<p align="center">
  <img src="img/hello-world-using-random.png">
  <p align="center">
    <i>Hehe :'3 a seed cracker in Python~</i>
  </p>
</p>

# Branches
There should be two main branches, updated side-by-side: 
- `only-python` <- *(main branch)*
- `not-for-every-machine`
  
The `not-for-every-machine` branch is different. It contains code that may or may not:
- use Cython code to boost speed for some mathematical operations, making it x10 times faster than its Python counterpart on the former branch. 
- compile C/CUDA code on-the-fly, which also requires your machine to have an NVIDIA card.

But as the name suggests, the code in this branch may not be able to run on some machines. If your machine is in the right environment *(uh, should be Linux :3)*, simply running/loading the Python library will make the C/CUDA part it depends on be compiled in the background.

## Supported algorithms
1. `mt19937` from `Python`'s `random` module.
2. `xorshift128` used by `Node.js`'s `Math.random()`.
3. `rand()` used by `glibc` *(which is not fully supported)*.
4. *(only on `not-for-every-machine`)* `xorshift128+` used by `Node.js`'s newer version *(26.4+)*
5. *(only on `not-for-every-machine`)* `mt19937-randrange` used by `Python`'s `randrange`. *This only works with some inputs only :)*

