import asyncio
import json
from collections.abc import AsyncGenerator, AsyncIterator, Callable
from contextlib import asynccontextmanager
from urllib.parse import urlencode

import websockets
from websockets.asyncio.client import ClientConnection

from server.errors import ServiceError
from server.log import logger

DEFAULT_HOST = "api.deepgram.com"
TIMEOUT = 10.0  # seconds
CLOSE_TIMEOUT = 1.0  # seconds

TOO_SLOW = "Deepgram took too long."
NOT_REACHED = "We could not reach Deepgram."
WRONG_KEY = "Deepgram refused the key. Check DEEPGRAM_API_KEY."
CONNECTION_LOST = "We lost the connection to Deepgram."


class DeepgramSocket:
    def __init__(self, ws: ClientConnection):
        self.ws = ws

    async def send(self, data: bytes | dict) -> None:
        if isinstance(data, dict):
            data = json.dumps(data)
        try:
            await self.ws.send(data)
        except websockets.ConnectionClosed:
            raise ServiceError(CONNECTION_LOST) from None

    async def listen(
        self, may_be_quiet: Callable[[], bool] = lambda: False
    ) -> AsyncIterator[bytes | dict]:
        while True:
            was_quiet = may_be_quiet()
            try:
                async with asyncio.timeout(TIMEOUT):
                    data = await self.ws.recv()
            except TimeoutError:
                if was_quiet:
                    continue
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
    def __init__(self, api_key: str, host: str = DEFAULT_HOST):
        self.api_key = api_key
        self.url = f"wss://{host}"

    @asynccontextmanager
    async def open_socket(
        self, path: str, params: dict
    ) -> AsyncGenerator[DeepgramSocket]:
        ws = await self.connect(path, params)
        try:
            yield DeepgramSocket(ws)
        finally:
            await ws.close()

    async def connect(self, path: str, params: dict) -> ClientConnection:
        query = urlencode(params, doseq=True)  # a list repeats its name for each item
        try:
            return await websockets.connect(
                f"{self.url}{path}?{query}",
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
