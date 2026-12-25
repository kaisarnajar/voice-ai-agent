"""Sends requests to Deepgram. Speech to text and text to speech both use this."""

import httpx

from server.errors import ServiceError

DEEPGRAM_URL = "https://api.deepgram.com/v1"
TIMEOUT = 10.0  # seconds without any answer before we give up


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
            raise ServiceError("Deepgram took too long.") from None
        except httpx.RequestError:
            raise ServiceError("We could not reach Deepgram.") from None

        if response.status_code == 401:
            raise ServiceError("Deepgram refused the key. Check DEEPGRAM_API_KEY.")
        if response.status_code != 200:
            raise ServiceError(f"Deepgram failed (error {response.status_code}).")
        return response
