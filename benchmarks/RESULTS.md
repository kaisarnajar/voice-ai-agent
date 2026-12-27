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
| 4. No button: the server waits for silence | 1,964 ms | 2,034 ms |
| 5. Turn detection: Deepgram Flux decides when the user has finished | 2,161 ms | 2,902 ms |
| 6. Interruptions: the user can speak over the answer | 2,386 ms | 2,648 ms |
| 7. Tools: the agent looks things up and does things | 2,312 ms | 2,538 ms |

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

## Phase 4: no button

Measured with commit `0563c0f`.

| Step | p50 | p95 |
| --- | --- | --- |
| Silence | 704 ms | 704 ms |
| Speech to text | 275 ms | 324 ms |
| First words | 567 ms | 729 ms |
| First sentence | 144 ms | 324 ms |
| Voice, until the first piece of sound | 353 ms | 443 ms |

- The wait is about half a second longer than in phase 3. That is the price for having no button: the server waits for 0.7 seconds of silence before it answers.
- The silence is now the slowest step.
- The steps count from the end of the voice, and the delays from the end of the recording. The recording ends with a short quiet part, so the delays are a little smaller than all steps together.

All 10 delays, in order: 2034, 1921, 2031, 1940, 1915, 1980, 1922, 2022, 1948, 2024 ms.

### The pause problem

`pause.wav` says "My order is late.", waits one second, and then says "Can you check it?". We asked it 3 times, with the same result each time:

- The server took the pause for the end of the question. It heard only "My order is late."
- The user said "Can you check it?" while the agent was thinking. The server does not listen then, so these words were lost.
- The agent answered only the first half, for example: "I'm sorry your order is late. Can you tell me your order number, so I can look into what's happening?"

Waiting longer for silence would help, but then every answer would be slower. The next phase uses Deepgram Flux, which also looks at the words to decide if the user has finished.

## Phase 5: turn detection

Measured with commit `7498fce`, Flux 1.5 and our default threshold of 0.7. The threshold says how sure Flux must be that the user has finished.

| Step | p50 | p95 |
| --- | --- | --- |
| Noticing the end | 1,217 ms | 1,284 ms |
| First words | 607 ms | 1,504 ms |
| First sentence | 144 ms | 405 ms |
| Voice, until the first piece of sound | 300 ms | 364 ms |

- The wait is about 0.2 seconds longer than in phase 4. There, silence and speech to text took about 979 ms together. Flux needs about 1,217 ms for both.
- Noticing the end is now more than half of the wait. Phase 8 will use this time to prepare the answer.
- The slowest run had a slow start from Claude (1,504 ms), not from Flux.

All 10 delays, in order: 2443, 2061, 2077, 2185, 2902, 2139, 2082, 2183, 2082, 2252 ms.

### The pause problem again

Both recordings have a pause of one second in the middle. We asked each one 3 times with each threshold, and the 3 results were always the same. At the same time, we asked the moon question 10 times with a threshold of 0.8.

| | Phase 4 | Flux, 0.7 | Flux, 0.8 |
| --- | --- | --- | --- |
| `pause.wav`: "My order is late. ... Can you check it?" | cut in two | cut in two | one question |
| `pause_unfinished.wav`: "I want to know if ... my order is late." | not measured | one question | one question |
| Moon question, p50 | 1,964 ms | 2,161 ms | 2,812 ms |
| Moon question, p95 | 2,034 ms | 2,902 ms | 3,377 ms |

- Flux waits when the words clearly sound unfinished. Phase 4 would have cut that pause too, because it was longer than 0.7 seconds.
- "My order is late." is already a full sentence. At 0.7, Flux takes it for the end.
- At 0.8 both pauses work, but every answer comes about 0.65 seconds later. So we keep 0.7 for now.
- These are computer voices. Real voices may give other results.

## Phase 6: interruptions

Measured with commit `9b5a68d`.

| Step | p50 | p95 |
| --- | --- | --- |
| Noticing the end | 1,238 ms | 1,278 ms |
| First words | 765 ms | 1,072 ms |
| First sentence | 198 ms | 344 ms |
| Voice, until the first piece of sound | 308 ms | 373 ms |

- The wait is about 0.2 seconds longer than in phase 5. Almost all of it comes from Claude: the first words and the first sentence took longer. We did not measure both phases on the same day, so this may only be a slower moment.
- The steps that run in our own code and at Deepgram took as long as before.

All 10 delays, in order: 2484, 2335, 2272, 2467, 2648, 2379, 2389, 2433, 2262, 2382 ms.

### Speaking over the answer

We spoke over the moon answer, 2 seconds after it started, 10 times with each recording. The times count from the start of the recording.

| Spoken over the answer | Result | Paused, p50 | Stopped, p50 | Stopped, slowest |
| --- | --- | --- | --- | --- |
| `okay.wav`: "Okay" | went on 10 of 10 times | 341 ms | never | never |
| `wait.wav`: "Wait, tell me about Mars." | stopped and answered 10 of 10 times | 343 ms | 1,125 ms | 1,202 ms |

- The user hears silence after about 0.35 seconds. The decision comes later, but the agent is already quiet then.
- These are computer voices in a silent room. Real voices may give other results.

### Echo

Without headphones, the microphone also hears the agent. We sent the agent's voice straight back into the microphone, without the echo removal of the browser. This is harder than a normal laptop.

- In 3 of 5 tries, the agent still interrupted itself in the first 2 seconds. It pauses when it hears itself, so the sound is cut into pieces and Flux hears wrong words, such as "The mood" for "The moon".
- In the other 2 tries it noticed the echo in time and kept speaking.
- **Not tested yet:** a real laptop speaker, with the echo removal of the browser on and off. Until then, use headphones.

## Phase 7: tools

Measured with the code of commit `071f96e`.

| Step | p50 | p95 |
| --- | --- | --- |
| Noticing the end | 1,252 ms | 1,258 ms |
| First words | 818 ms | 959 ms |
| First sentence | 99 ms | 318 ms |
| Voice, until the first piece of sound | 312 ms | 319 ms |

- A question that needs no tool is as fast as in phase 6, although Claude now also reads the descriptions of all the tools.

All 10 delays, in order: 2339, 2362, 2247, 2308, 2317, 2296, 2457, 2290, 2227, 2538 ms.

### Questions that need a tool

10 runs each, several calls at the same time. The first sound may be a short line, such as "Just a moment.", so we also measure when the real answer begins.

| The user says | First sound, p50 | First sound, p95 | Answer, p50 | Answer, p95 |
| --- | --- | --- | --- | --- |
| "Is it warmer in Pune or in London?" | 2,618 ms | 3,090 ms | 3,905 ms | 4,220 ms |
| "What is in the news about space today?" | 2,003 ms | 2,105 ms | 6,979 ms | 7,742 ms |
| "Cancel order five six seven eight." | 2,427 ms | 2,668 ms | the same | the same |
| "Yes, please." | 1,926 ms | 2,296 ms | the same | the same |

- The weather needs a little more than 2 seconds, so all 10 calls got a short line first, and the answer came right after it. A faster lookup would need no line at all.
- A web search is the slowest. The short line comes after 2 seconds, and then the user waits about 5 more seconds.
- Cancelling an order worked 10 of 10 times. The server asks the question itself, so it needs Claude only once.
- These are computer voices in a silent room. Real voices may give other results.
