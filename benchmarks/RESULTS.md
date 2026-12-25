# Results

How long the caller waits, from the end of the question to the start of the answer.

- **p50:** the middle result. This is a normal wait.
- **p95:** a bad wait. With only 10 runs, it is simply the slowest one.

Every row uses the same question, `question.wav` ("What is the capital of France?"), asked 10 times, one after another, with `python -m benchmarks.simulate`. The server runs on our own computer.

| Date | Version | p50 | p95 |
| --- | --- | --- | --- |
| 2026-12-25 | Batch: each step waits for the one before | 2,560 ms | 3,774 ms |

## Batch

| Step | p50 | p95 |
| --- | --- | --- |
| Speech to text | 511 ms | 1,598 ms |
| Answer | 676 ms | 752 ms |
| Voice | 1,369 ms | 1,534 ms |

- Making the voice is the slowest step. It takes about half of the wait.
- The first run was the slowest (3,774 ms), because speech to text took 1,598 ms. The other nine took between 2,378 and 2,920 ms.
- The answer here is one short sentence. Longer answers take longer.

All 10 delays, in order: 3774, 2812, 2420, 2535, 2519, 2378, 2920, 2396, 2585, 2685 ms.
