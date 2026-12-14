# Table of Best Parameters
Found by experiments. The measurements are done using the following setup:
```python
import random
random.seed(hashlib.sha256(str(20000).encode()).digest())

_ = [random.randrange(N) for _ in range(random.randint(10000, 20000))]
outputs = [ random.randrange(N) for _ in range(5000) ]
```

| N                      | method used    | params                                                                                                 | RAM used                                                                            | false positives %  | Note                                                                                                                                                                      |
| ---------------------- | -------------- | ------------------------------------------------------------------------------------------------------ | ----------------------------------------------------------------------------------- | ------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 0.88 \* 2<sup>16</sup> | greedy_search  | `lvls`: 1, 2, 4<br>`cover_percentage`: 90%<br>`adj_max_search_dist`: 32<br>`adj_cover_percentage`: 99% | ~562 KB max_heap + *\<reserved for indexing\>* + *\<reserved for adjacent_search\>* | 0.161%             | Fail because the first set of the wander_search chains are wrong. Only after the correct wander_search chain are found, the adjacent search on it are 99.9% correct ones. |
| 0.88 * 2<sup>16</sup>  | mindful_search | `lvls`: 1, 2, 4<br>`cover_percentage`: 90%<br>`adj_max_search_dist`: 32<br>`adj_cover_percentage`: 99% |                                                                                     | 0.077% *(1 chain)* | This method finds an error chain that's really hard to detect. It arises during the repeated adjacent_chain method, so it is hard to filter based on statistics alone.    |
| 0.88 \* 2<sup>23</sup> | greedy_search  | `lvls`: 1, 2<br>`cover_percentage`: 90%<br>`adj_max_search_dist`: 32<br>`adj_cover_percentage`: 99%    | ~14KB max_heap + *\<reserved for indexing\>* + *\<reserved for adjacent_search\>*   | 0%                 |                                                                                                                                                                           |
| 0.6 \* 2<sup>23</sup>  | greedy_search  | `lvls`: 1, 2<br>`cover_percentage`: 90%<br>`adj_max_search_dist`: 32<br>`adj_cover_percentage`: 99%    | ~31KB max_heap + *\<reserved for indexing\>* + *\<reserved for adjacent_search\>*   | 0%                 |                                                                                                                                                                           |
**General Note:**
- *\<reversed for indexing\>* is an arbitrary size specified by the user used to allocate the brute force index array in the VRAM. This array is also allocated in RAM so the k-sum algorithm, a CPU-heavy algorithm, can fill in before copied to the VRAM.
- *\<reserved for adjacent_search\>*: This parameter will be filled in later. It is believed that it should estimated to be smaller than the size used to allocate global max_heap.
- If you have any low-false-positive entry, please help me fill in the table and create a pull request! I'd be very appreciated :)

# Disclaimer
I haven't benchmark any of the code I produced, due to the fact that the code size is just... too big and I'm too tired to make any changes. So this entire part could be very un-optimized for all I know... The decisions I made is purely based on the fact whether I feel right or not, i.e, "vibes" :), motivated by the fact that my computing resources are limited *(btw, vibe here is not vibe-coding, I only use Claude to aid some coding parts of my decisions, the "architecture", not sure if i can call it this, is purely my idea)*.