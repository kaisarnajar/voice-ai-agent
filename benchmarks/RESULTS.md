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
| 8. Feels immediate: a draft of the answer, and a voice server in India | 1,072 ms | 1,808 ms |
| 9. Edge cases: silence, goodbyes, time limits and clearer speech | 1,271 ms | 1,860 ms |

Phase 8 looks about 0.4 seconds better here than it is, because its calls start with a greeting. The section on phase 8 has a fair comparison.

Phase 9 looks slower than phase 8, but its code is not. The section on phase 9 shows why.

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

## Phase 8: feels immediate

We compared three versions, 10 runs each. One call to each version ran at the same time, so a slow moment on the internet affected all three.

- **Before:** commit `5e7bd22`, before the speed changes.
- **After:** commit `d1ffcd8`, with the normal voice server.
- **After, India:** the same code, with `TTS_HOST=api.in.deepgram.com`. This server is closer to our computer.

| Step | Before, p50 | p95 | After, p50 | p95 | After, India, p50 | p95 |
| --- | --- | --- | --- | --- | --- | --- |
| Noticing the end | 759 ms | 811 ms | 734 ms | 798 ms | 747 ms | 924 ms |
| First words | 692 ms | 753 ms | 193 ms | 320 ms | 176 ms | 727 ms |
| First sentence | 105 ms | 189 ms | 106 ms | 162 ms | 120 ms | 210 ms |
| Voice, until the first piece of sound | 305 ms | 338 ms | 694 ms | 778 ms | 96 ms | 408 ms |
| **The whole wait** | **1,743 ms** | **1,869 ms** | **1,622 ms** | **1,708 ms** | **1,072 ms** | **1,808 ms** |

- The goal was about 1 second. With the server in India, we almost reach it. With the normal server, we do not.
- The biggest part that remains is noticing the end, with about 0.7 seconds. It did not get faster.
- The draft brings the first words about 0.5 seconds sooner. With the normal server, the user gets only about 0.1 seconds of that: the first sentence is ready, but the connection for the voice is not open yet.
- The server in India opens that connection much faster (0.12 seconds instead of 0.7), so the sentence hardly ever has to wait.
- One of the 10 calls with India was slow, because Claude needed 0.7 seconds for its first words, even with a draft.

All 10 delays, in order:

- Before: 1811, 1865, 1754, 1721, 1689, 1742, 1727, 1743, 1751, 1869 ms.
- After: 1627, 1673, 1691, 1708, 1600, 1639, 1621, 1566, 1622, 1621 ms.
- After, India: 1808, 1072, 1088, 1366, 1154, 976, 1116, 1036, 1024, 1019 ms.

These numbers change from hour to hour. An earlier round of 10 gave these p50 values: 1,859 ms before, 1,650 ms after, and 1,261 ms with India. The order of the three versions was the same.

### The start of the call matters

Until phase 7, the recording started at the very beginning of the call. Now the agent greets the user first. This alone changes the result: when we gave the old code 6 seconds of silence before the question, Flux noticed the end after 759 ms instead of 1,201 ms, and the whole wait was 1,743 ms instead of 2,168 ms. We do not know why. So "Before" above has the silence too, and the 0.4 seconds are not a success of phase 8.

### Which change helped most

We measured the first four on their own, 10 runs each (20 for the connection to Claude). The greeting was one call on the page. The last two rows come from the table above.

| Change | What it brings |
| --- | --- |
| One open connection to Claude | no new connection for each question, which takes about 54 ms |
| Warm-up at the start of the call | first question: first words after 746 ms instead of 976 ms |
| Voice server in India, the voice alone | first sound after 98 ms instead of 303 ms |
| Voice server in India, opening its connection | 119 ms instead of 731 ms |
| Greeting from a stored clip | the user hears it about 0.14 seconds after Start |
| All changes in the code together, with the draft | whole wait: 121 ms less |
| Then also the voice server in India | whole wait: 550 ms less |

- The closer voice server helped most. It is only a setting, and the best server depends on where you are.
- The draft and the closer server help each other: the draft has the words early, and the server can say them at once.

### Other questions

5 runs each, before and after with the server in India.

| The user says | First sound, p50, before | After | p95, before | After |
| --- | --- | --- | --- | --- |
| "Cancel order five six seven eight." | 4,091 ms | 2,098 ms | 4,209 ms | 2,372 ms |
| "Yes, please." | 1,750 ms | 1,452 ms | 1,891 ms | 1,535 ms |
| "Is it warmer in Pune or in London?" | 2,516 ms | 2,325 ms | 2,547 ms | 2,381 ms |

- For the cancelled order, about 1.1 seconds of the difference come from Flux, which noticed the end sooner. We do not know why. After that, the draft was ready at once: the sound came 245 ms after the end was noticed, and before it took 1,079 ms.
- "Yes, please." gets no draft, because the action must run first. It gains mostly from the faster voice.
- The weather still needs a short line first ("Just a moment."), and that line comes after 2 seconds. So the first sound is only a little faster.
- These are computer voices in a silent room. Real voices may give other results.

## Phase 9: edge cases

Measured with commit `763749c`, in the same way as "After, India" in phase 8: with `TTS_HOST=api.in.deepgram.com`, and one call after another.

| Step | p50 | p95 |
| --- | --- | --- |
| Noticing the end | 743 ms | 824 ms |
| First words | 436 ms | 1,027 ms |
| First sentence | 122 ms | 148 ms |
| Voice, until the first piece of sound | 95 ms | 103 ms |
| **The whole wait** | **1,271 ms** | **1,860 ms** |

- Only the first words took longer than in phase 8 (176 ms there). All 10 answers used a draft.
- The slowest call waited about 1 second for the first words of Claude.

All 10 delays, in order: 1119, 1355, 1368, 1156, 1367, 1271, 1860, 1085, 1282, 1123 ms.

### Is the new code slower?

No. We ran the code of phase 8 (commit `d1ffcd8`) again on the same day, in turns with the new code: 5 calls to one, then 5 to the other, twice.

| Step | Phase 8 code, p50 | p95 | Phase 9 code, p50 | p95 |
| --- | --- | --- | --- | --- |
| Noticing the end | 713 ms | 765 ms | 912 ms | 1,105 ms |
| First words | 509 ms | 1,393 ms | 322 ms | 634 ms |
| **The whole wait** | **1,346 ms** | **2,158 ms** | **1,316 ms** | **1,839 ms** |

- The old code was also slower than on the day of phase 8. So it was a slower day, and not our new work.
- The new code seemed to notice the end later. This came from the greeting, as the next section shows.

### The length of the greeting changes the result

Every new server makes its own recording of the greeting. In the comparison above, it was 6.3 seconds long for the old code and 5.4 seconds for the new code. We asked "Cancel order five six seven eight." 10 times with each, and then swapped the two recordings:

| Greeting | Phase 8 code notices the end after | Phase 9 code notices the end after |
| --- | --- | --- |
| 6.3 seconds | 1.6 or 2.4 to 2.5 seconds | 1.6 or 2.4 to 2.5 seconds |
| 5.4 seconds | 2.1 or 2.9 seconds | 2.1 or 2.9 seconds |

- The time follows the greeting and not the code. So the moment when the question starts changes how soon Flux notices its end. We do not know why.
- To compare two versions, give both the same recording of the greeting (the files in `clips/`). We did not do this in phase 8, so a part of its differences may come from here.

### Other questions

5 runs each. Phase 8 is "After" with the server in India.

| The user says | First sound, p50, phase 8 | Phase 9 | p95, phase 8 | Phase 9 |
| --- | --- | --- | --- | --- |
| "Cancel order five six seven eight." | 2,098 ms | 2,854 ms | 2,372 ms | 2,872 ms |
| "Yes, please." | 1,452 ms | 1,616 ms | 1,535 ms | 1,680 ms |
| "Is it warmer in Pune or in London?" | 2,325 ms | 2,230 ms | 2,381 ms | 2,247 ms |

- For the cancelled order, Flux noticed the end only after 2.1 to 2.8 seconds. The sound came about 0.2 seconds later, as in phase 8.
- We made a new recording of the weather question, so its two phases are not exactly the same test. The real answer began after 3.7 to 3.9 seconds.

### Speaking over the answer

10 runs each, 2 seconds after the moon answer started, as in phase 6.

| Spoken over the answer | Result | Paused, p50 | Stopped, p50 | Stopped, slowest |
| --- | --- | --- | --- | --- |
| `okay.wav`: "Okay" | went on 10 of 10 times | 340 ms | never | never |
| `wait.wav`: "Wait, tell me about Mars." | stopped and answered 10 of 10 times | 343 ms | 1,179 ms | 1,275 ms |

- This is almost the same as in phase 6.

### Saying nothing

`python -m benchmarks.simulate --idle` says nothing after the greeting. 5 runs, all with the same times, counted from the end of the greeting:

| What happens | After |
| --- | --- |
| "Are you still there?" | 8.0 seconds |
| "I'll let you go now. Goodbye!" | 17.4 seconds |
| The server ends the call, with the reason `silence` | 20.6 seconds |

- The server ended the call by itself 5 of 5 times.
- These are computer voices in a silent room. Real voices may give other results.
