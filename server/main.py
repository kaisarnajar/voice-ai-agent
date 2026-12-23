"""FastAPI app: health check and the static page."""

from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

WEB_DIR = Path(__file__).resolve().parent.parent / "web"

app = FastAPI(title="Voice AI Agent")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


# Mounted last so routes above win over the static files.
app.mount("/", StaticFiles(directory=WEB_DIR, html=True), name="web")
