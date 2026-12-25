"""Talks to Deepgram. Speech to text and text to speech both use this."""

import asyncio
import json
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from urllib.parse import urlencode

import httpx
import websockets
from websockets.asyncio.client import ClientConnection

from server.errors import ServiceError

DEEPGRAM_URL = "https://api.deepgram.com/v1"
DEEPGRAM_SOCKET_URL = "wss://api.deepgram.com/v1"
TIMEOUT = 10.0  # seconds without any answer before we give up
# Deepgram closes an unused connection after about 4.8 seconds. We must stop
# using it earlier, or the next question is sent into a closed connection.
KEEP_UNUSED = 3.0
CLOSE_TIMEOUT = 1.0  # do not wait long for a polite goodbye

TOO_SLOW = "Deepgram took too long."
NOT_REACHED = "We could not reach Deepgram."
WRONG_KEY = "Deepgram refused the key. Check DEEPGRAM_API_KEY."
CONNECTION_LOST = "We lost the connection to Deepgram."

logger = logging.getLogger("uvicorn.error")


def create_http_client() -> httpx.AsyncClient:
    return httpx.AsyncClient(limits=httpx.Limits(keepalive_expiry=KEEP_UNUSED))


class DeepgramSocket:
    """A connection that stays open. Both sides can send whenever they want."""

    def __init__(self, ws: ClientConnection):
        self.ws = ws

    async def send(self, data: bytes | dict) -> None:
        """Send sound (bytes) or a message (dict)."""
        if isinstance(data, dict):
            data = json.dumps(data)
        try:
            await self.ws.send(data)
        except websockets.ConnectionClosed:
            raise ServiceError(CONNECTION_LOST) from None

    async def listen(self) -> AsyncIterator[bytes | dict]:
        """Hand over everything Deepgram sends, until it closes the connection."""
        while True:
            try:
                async with asyncio.timeout(TIMEOUT):
                    data = await self.ws.recv()
            except TimeoutError:
                raise ServiceError(TOO_SLOW) from None
            except websockets.ConnectionClosedOK:
                return
            except websockets.ConnectionClosed as error:
                logger.warning("Deepgram closed the connection: %s", error)
                raise ServiceError(CONNECTION_LOST) from None

            if isinstance(data, bytes):
                yield data
            else:
                message = json.loads(data)
                check_message(message)
                yield message


def check_message(message: dict) -> None:
    if message["type"] == "Warning":
        logger.warning("Deepgram warning: %s", message)
    if message["type"] == "Error":
        logger.warning("Deepgram error: %s", message)
        raise ServiceError("Deepgram reported an error.")


class DeepgramClient:
    def __init__(self, api_key: str, http: httpx.AsyncClient):
        self.api_key = api_key
        self.http = http  # tests pass one that never uses the internet

    async def post(
        self, path: str, params: dict, body: bytes, content_type: str
    ) -> httpx.Response:
        """Send one request. Any problem becomes a ServiceError with clear words."""
        try:
            response = await self.http.post(
                DEEPGRAM_URL + path,
                params=params,
                headers={
                    "Authorization": f"Token {self.api_key}",
                    "Content-Type": content_type,
                },
                content=body,
                timeout=TIMEOUT,
            )
        except httpx.TimeoutException:
            raise ServiceError(TOO_SLOW) from None
        except httpx.RequestError:
            raise ServiceError(NOT_REACHED) from None

        if response.status_code == 401:
            raise ServiceError(WRONG_KEY)
        if response.status_code != 200:
            raise ServiceError(f"Deepgram failed (error {response.status_code}).")
        return response

    @asynccontextmanager
    async def open_socket(
        self, path: str, params: dict
    ) -> AsyncIterator[DeepgramSocket]:
        """Use it with "async with", so the connection is always closed."""
        ws = await self.connect(path, params)
        try:
            yield DeepgramSocket(ws)
        finally:
            await ws.close()

    async def connect(self, path: str, params: dict) -> ClientConnection:
        try:
            return await websockets.connect(
                f"{DEEPGRAM_SOCKET_URL}{path}?{urlencode(params)}",
                additional_headers={"Authorization": f"Token {self.api_key}"},
                open_timeout=TIMEOUT,
                close_timeout=CLOSE_TIMEOUT,
            )
        except websockets.InvalidStatus as error:
            status = error.response.status_code
            if status == 401:
                raise ServiceError(WRONG_KEY) from None
            raise ServiceError(f"Deepgram failed (error {status}).") from None
        except TimeoutError:
            raise ServiceError(TOO_SLOW) from None
        except (OSError, websockets.WebSocketException):
            raise ServiceError(NOT_REACHED) from None
