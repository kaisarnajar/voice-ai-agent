# Voice AI Agent

**A voice agent you can interrupt, and that asks before it acts.**

FastAPI · Next.js · Deepgram Flux and Aura-2 · Claude Haiku 5.5

<img src="images/conversation.jpg" alt="The agent asks before it cancels an order, with buttons for yes and no" width="900" />

## What is Voice AI Agent?

Talk to an AI agent in your browser, and it answers with its voice. It hears when you have finished, looks things up, and does small tasks for you. If you are silent, it asks if you are still there, and then it says goodbye. A call ends after about 15 minutes.

## Highlights

<table>
  <tr>
    <td width="50%"><b>Interrupt it</b><br>Speak over an answer, and it stops to listen. An "okay" or "mm-hmm" does not stop it.</td>
    <td width="50%"><b>It waits for you</b><br>It notices when your sentence sounds unfinished. Say "hold on", and it gives you more time.</td>
  </tr>
  <tr>
    <td width="50%"><b>It asks first</b><br>It needs your yes, by voice or with a button, before it cancels an order, changes a file, runs a command or opens something.</td>
    <td width="50%"><b>It looks things up</b><br>Weather, orders, web search, timers and, if you allow it, files on your computer.</td>
  </tr>
  <tr>
    <td width="50%"><b>Type when it is easier</b><br>Type an email address or a name. It still answers with its voice.</td>
    <td width="50%"><b>You see every step</b><br>The page shows both sides of the conversation, and how long each step took.</td>
  </tr>
</table>

## What it can do

| Ask about | For example |
| --- | --- |
| The weather | "Is it warmer in Pune or in London?" |
| An order (sample data: 1234 and 5678) | "Where is order 1234?" or "Cancel order 5678." |
| The web | "What is in the news today?" |
| The time, timers and reminders | "Remind me in ten minutes to call the doctor." |

Timers and reminders work while the page is open.

<details>
<summary><b>Tools for your own computer</b></summary>

These are **off** until you add this line to `.env` and restart the server. Use them only when the server runs on your own computer, and nobody else can reach it.

```bash
LOCAL_TOOLS=on
```

| Ask it to | For example | Asks for your yes |
| --- | --- | --- |
| List, find, read and search files | "What does my shopping list say?" | No |
| Write and edit files | "Add butter to my shopping list." | Yes |
| Run a command | "Show me the git status." | Yes |
| Open an app or a web page (macOS) | "Open the calculator." | Yes |

- The file tools use only **one folder**: `workspace/` in this project, or the folder in `WORKSPACE_FOLDER`. They never open hidden files there, such as `.env`, and they cannot delete files.
- It can run only the commands in `ALLOWED_COMMANDS`.
- What the agent reads is sent to Anthropic, because the language model needs it for the answer.
</details>

## Quick start

You need Python 3.12, Node.js 24 or newer, Google Chrome, and two API keys:

- [Deepgram](https://console.deepgram.com), for speech to text and text to speech
- [Anthropic](https://platform.claude.com), for the answers

We tested these steps on macOS. The automatic checks also run on Linux.

**1. Get the code and add your keys.** Fill in both keys in the new `.env` file:

```bash
git clone https://github.com/kaisarnajar/voice-ai-agent.git
cd voice-ai-agent
cp .env.example .env
```

**2. Start the voice server** (port 8000):

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
uvicorn server.main:app --port 8000
```

**3. Start the page** in a second terminal, from the same folder (port 3000):

```bash
cd web
npm install
npm run dev
```

**4.** Put on headphones, open http://localhost:3000, press **Start** and allow the microphone. The agent greets you, and then you just start talking.

<details>
<summary><b>What it costs</b></summary>

You pay Deepgram and Anthropic for each call: about **0.034 US dollars per minute** in our few test calls. A call with web searches costs more. This is our own estimate, and we have not compared it with a bill.

The server refuses a new call when 3 calls are running, or when the calls of the day have cost about 3 dollars. You can change both limits in `.env`. Please also set a spending limit in your Deepgram and Anthropic accounts.
</details>

## How it works

```mermaid
flowchart LR
    mic["Microphone"] --> server["Voice server"]
    server --> silero["Silero: is that a voice?"]
    server --> flux["Deepgram Flux: words, and the end of your turn"]
    flux --> claude["Claude Haiku 5.5: the answer"]
    claude <--> tools["Tools"]
    claude --> aura["Deepgram Aura-2: the voice"]
    aura --> speaker["Speaker"]
```

The page and the server talk over one WebSocket. Silero runs on the server. When it hears you during an answer, the agent pauses. Your words then decide if it stops or goes on.

The steps overlap, and that makes it fast: your words are recognized while you talk, and the voice starts after the first sentence of the answer. When you have probably finished, Claude already writes a draft. A Deepgram server close to you makes the voice start sooner: choose it with `TTS_HOST` in `.env`.

<details>
<summary><b>Change the agent</b></summary>

`server/agent.py` holds what makes this agent: its prompt, voice, tools and fixed lines. `TTS_MODEL` in `.env` replaces the voice. `.env.example` explains all settings. Restart the server after a change.
</details>

<details>
<summary><b>Your data</b></summary>

Your voice and the text of the answers go to Deepgram, and the conversation goes to Anthropic. For the weather, the name of the place goes to Open-Meteo. The server also saves each call on your computer: one file in `calls/`, with the transcript, the reason why it ended, and what it used. `traces.jsonl` holds the times of every turn. You can delete all of them at any time. After a restart, the server knows the spending of the day only from the files in `calls/`.
</details>

## Results

The time from the end of a question to the first sound of the answer. We asked "Tell me four sentences about the moon." 10 times for each version, with a recorded computer voice and the server on our own computer. The p50 is the middle result.

| Version | p50 |
| --- | --- |
| 1. Batch: each step waits for the one before | 9,685 ms |
| 2. Streaming output: the voice starts after the first sentence | 2,479 ms |
| 3. Streaming transcription: the server listens while the user talks | 1,448 ms |
| 4. No button: the server waits for silence | 1,964 ms |
| 5. Turn detection: Deepgram Flux decides when the user has finished | 2,161 ms |
| 6. Interruptions: the user can speak over the answer | 2,386 ms |
| 7. Tools: the agent looks things up and does things | 2,312 ms |
| 8. Feels immediate: a draft of the answer, and a voice server in India | 1,072 ms |
| 9. Edge cases: silence, goodbyes, time limits and clearer speech | 1,271 ms |

We did not measure all of them on the same day, so small differences mean little. Version 8 looks about 0.4 seconds better than it is, because its calls start with a greeting. Versions 8 and 9 use a voice server close to us; with the normal one, version 8 needed 1,622 ms. [All results](benchmarks/RESULTS.md) has the details, and slower cases such as a web search.

## Known limits

- **Echo:** without headphones, the agent may hear itself. In our test with a strong echo, it often interrupted itself in the first 2 seconds.
- **Short numbers:** after a sentence that ends with a number, such as "Cancel order 5678", the answer can take about 3 seconds.
- **Sample orders:** they are not real, and they start again each time you open the page.
- **English only:** both the speech model and our own rules, such as those for "okay" and "hold on", are made for English.
- **No sign-in:** anybody who can reach the server can use it and spend your credit. Do not put it on the internet as it is.
- **Other browsers:** we tested only Chrome.

## Project files

| Folder | What is inside |
| --- | --- |
| `server/`, `tests/` | The voice server (Python, FastAPI) and its tests |
| `server/call/` | One call from start to end: the session, its state and its turns |
| `server/hearing/` | What the user says: the words, the end of a turn, interruptions and echoes |
| `server/thinking/` | The answer: Claude, the prompts and the memory |
| `server/speaking/` | The voice: sentences, and how numbers and dates are read aloud |
| `server/tools/` | What the agent can do, such as the weather and orders |
| `server/records/` | What is saved: times, transcripts and costs |
| `web/src/`, `web/tests/` | The page (Next.js, React, TypeScript) and its tests |
| `web/public/` | The code that turns microphone sound into small pieces |
| `benchmarks/` | A simulated caller, the results, and the cost script |

<details>
<summary><b>Measure and check</b></summary>

Run these from the main folder with `.venv` active:

| Command | What it does |
| --- | --- |
| `python -m benchmarks.simulate` | Asks the running server a recorded question |
| `python -m benchmarks.simulate benchmarks/cancel.wav --then benchmarks/yes.wav` | Asks, and then says yes |
| `python -m benchmarks.simulate --over benchmarks/wait.wav` | Interrupts the answer |
| `python -m benchmarks.simulate --idle` | Says nothing, until the server ends the call |
| `python -m benchmarks.analyze` | Shows how fast your calls were |
| `python -m benchmarks.cost` | Estimates what your calls have cost |

Only the `simulate` commands use a little of your credit.

Checks for the server, from the main folder:

```bash
ruff check .
ruff format --check .
pytest
```

Checks for the page, from the `web` folder:

```bash
npm run lint
npm run typecheck
npm test
npm run build
```
</details>

## License

[MIT](LICENSE). [Weather data by Open-Meteo.com](https://open-meteo.com/), under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

## Let's talk

I'm **Kaisar Ahmad Najar**, and I built this agent end to end: the conversation, the tools, the speed work and the page. If you're building a voice or AI product and want someone who can take it from idea to a working, tested app, I'd love to hear from you.

**[Open an issue](https://github.com/kaisarnajar/voice-ai-agent/issues)** or find me on **[GitHub](https://github.com/kaisarnajar)**.
