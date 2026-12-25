# Voice AI Agent

> 🚧 **Work in progress.** The page can send your voice to the server, but the agent cannot understand or answer yet. Everything here may change.

An AI-powered voice agent that listens, understands, and responds to natural human conversations in real time.

## What works today

- The page connects to the voice server and shows the connection status.
- Start and Stop turn the microphone on and off, with clear messages when something goes wrong.
- Your voice travels to the server in small pieces, 50 times per second.
- The page shows live numbers: frames, bytes and round trip time.

## What comes next

- **Listen:** turn speech into text as the user talks
- **Understand:** follow the conversation and write an answer
- **Respond:** speak the answer in a natural voice, with little delay

## Run it

You need Python 3.12 and Node.js 24 or newer. No API keys are needed yet.

**1. Start the voice server** (port 8000):

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
uvicorn server.main:app --port 8000
```

**2. Start the page** in a second terminal (port 3000):

```bash
cd web
npm install
npm run dev
```

**3.** Open http://localhost:3000, press **Start** and allow the microphone.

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
| `web/src/` | The page (Next.js, React, TypeScript) |
| `web/public/` | The code that turns microphone sound into frames |
| `web/tests/` | Tests for the page |
