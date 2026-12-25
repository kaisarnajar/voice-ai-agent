# Results

How long the caller waits, from the end of the question to the first sound of the answer.

- **p50:** the middle result. This is a normal wait.
- **p95:** a bad wait. With only 10 runs, it is simply the slowest one.

We ask the same question after every phase: `question.wav` ("Tell me four sentences about the moon."), 10 times, one after another. The server runs on our own computer. To ask it once, run `python -m benchmarks.simulate`.

| Phase | p50 | p95 |
| --- | --- | --- |
| 1. Batch: each step waits for the one before | 9,685 ms | 11,387 ms |
| 2. Streaming output: the voice starts after the first sentence | 2,479 ms | 3,111 ms |
| 3. Streaming transcription: the server listens while the user talks | 1,448 ms | 1,563 ms |

We measured phases 1 and 2 side by side and in turns, so a slow moment on the internet affected both. The answers were about equally long (47 and 49 words, p50).

## Phase 1: batch

Measured with commit `07bed9b`.

| Step | p50 | p95 |
| --- | --- | --- |
| Speech to text | 1,496 ms | 1,932 ms |
| Whole answer | 979 ms | 1,174 ms |
| Whole voice | 7,062 ms | 8,907 ms |

- Making the voice is the slowest step, because the caller waits for the sound of the whole answer (about 16 seconds of speech).

All 10 delays, in order: 9102, 8605, 9816, 8434, 9962, 11387, 9789, 9065, 9581, 10296 ms.

## Phase 2: streaming output

| Step | p50 | p95 |
| --- | --- | --- |
| Speech to text | 1,464 ms | 1,899 ms |
| First words | 546 ms | 677 ms |
| First sentence | 107 ms | 164 ms |
| Voice, until the first piece of sound | 392 ms | 515 ms |

- The caller waits about 7 seconds less. A longer answer does not make the wait longer any more.
- Speech to text is now the slowest step. We send the whole recording only when the user has finished talking. The next phase sends it while they talk.

All 10 delays, in order: 2389, 2783, 2579, 3111, 2257, 2521, 2255, 2490, 2453, 2468 ms.

## Phase 3: streaming transcription

Measured with commit `64a39de`.

| Step | p50 | p95 |
| --- | --- | --- |
| Speech to text | 304 ms | 387 ms |
| First words | 476 ms | 605 ms |
| First sentence | 89 ms | 128 ms |
| Voice, until the first piece of sound | 548 ms | 623 ms |

- We measured phase 2 again on the same day, in turns with phase 3. The internet was slower than the first time: phase 2 now had a p50 of 2,951 ms and a p95 of 3,891 ms. So phase 3 saves about 1.5 seconds.
- Speech to text is done almost as soon as the user stops talking, because most of the work happens while they talk.
- The wait is also more even: all 10 delays are within 152 ms of each other. In phase 2 they were up to 1,291 ms apart.
- The first words of the answer and the voice are now the slowest steps.

All 10 delays, in order: 1417, 1442, 1563, 1475, 1423, 1446, 1411, 1550, 1457, 1449 ms.
