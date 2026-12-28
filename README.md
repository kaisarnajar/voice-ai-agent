# Voice AI Agent

> 🚧 **Work in progress.** You can ask a question and hear an answer, but it takes a few seconds. Everything here may change.

An AI-powered voice agent that listens, understands, and responds to natural human conversations in real time.

## What works today

- Ask a question, and hear the agent answer. It notices by itself when you start and stop talking. It remembers the conversation.
- Read everything you both said, and see how long each step of an answer took.
- Type what is hard to hear, such as an email address. The agent still answers with its voice.
- Talk over the agent, and it stops to listen.
- Ask it to look things up and to do things for you. See [What it can do](#what-it-can-do).
- The page connects to the voice server and shows the connection status.
- Start and Stop turn the microphone on and off, with clear messages when something goes wrong.
- Your voice travels to the server in small pieces, 50 times per second.
- The waveform moves with your voice and the agent's voice.
- **Details** shows live numbers: frames, bytes and round trip time.

## What comes next

- **Faster answers:** notice sooner that you have finished talking
- **Short lines during a slow lookup,** so you know that it is working
- **More tools** through MCP servers

## Run it

You need Python 3.12, Node.js 24 or newer, and two API keys:

- [Deepgram](https://console.deepgram.com), for speech to text and text to speech
- [Anthropic](https://platform.claude.com), for the answers

**1. Add your keys.** Copy the example file, then fill in both keys in `.env`:

```bash
cp .env.example .env
```

**2. Start the voice server** (port 8000):

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
uvicorn server.main:app --port 8000
```

**3. Start the page** in a second terminal (port 3000):

```bash
cd web
npm install
npm run dev
```

**4.** Open http://localhost:3000, press **Start** and allow the microphone. The agent greets you, and then you just start talking.

## What it can do

| Ask about | For example |
| --- | --- |
| The weather | "Is it warmer in Pune or in London?" |
| An order (sample data: 1234 and 5678) | "Where is order 1234?" or "Cancel order 5678." |
| The web | "What is in the news today?" |
| The time, timers and reminders | "Remind me in ten minutes to call the doctor." |

Timers and reminders work while the page is open. A web search costs a little extra on your Anthropic account.

### Tools for your own computer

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

- The agent can use only **one folder**: `workspace/` in this project, or the folder in `WORKSPACE_FOLDER`. It never opens hidden files there, such as `.env`, and it cannot delete files.
- It can run only the commands in `ALLOWED_COMMANDS`. `.env.example` explains both settings.
- What the agent reads is sent to Anthropic, because the language model needs it for the answer.

## Measure the speed

This plays a recorded question to the running server and prints how long the answer took. It uses a little of your Deepgram and Anthropic credit.

```bash
python -m benchmarks.simulate
```

To say something else after the answer, for example a yes, use `--then`:

```bash
python -m benchmarks.simulate benchmarks/cancel.wav --then benchmarks/yes.wav
```

To speak over the answer, use `--over`:

```bash
python -m benchmarks.simulate --over benchmarks/wait.wav
```

To say nothing until the server ends the call, use `--idle`.

The server saves the times of every turn in `traces.jsonl`. This shows the usual wait (p50) and the slow ones (p95 and p99), and marks each step that is too slow. It costs nothing.

```bash
python -m benchmarks.analyze
```

To see what your saved calls have cost, and the cost per minute, run `python -m benchmarks.cost`. It is an estimate, with the prices in `server/prices.json`. The server uses the same estimate to refuse new calls when a day gets too expensive. `.env.example` explains this limit.

## Your saved calls

The server saves every call on your computer: one file in `calls/`, with the transcript, the reason why it ended, and what it used (speech, tokens and web searches). The files stay there, and you can delete them at any time.

## Run the checks

Server, from the main folder with `.venv` active:

```bash
ruff check .
ruff format --check .
pytest
```

Page, from the `web` folder:

```bash
npm run lint
npm run typecheck
npm test
npm run build
```

## Folders

| Folder | What is inside |
| --- | --- |
| `server/` | The voice server (Python, FastAPI) |
| `tests/` | Tests for the server |
| `benchmarks/` | A simulated caller that measures the speed |
| `web/src/` | The page (Next.js, React, TypeScript) |
| `web/public/` | The code that turns microphone sound into frames |
| `web/tests/` | Tests for the page |

## Credits

[Weather data by Open-Meteo.com](https://open-meteo.com/), under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
