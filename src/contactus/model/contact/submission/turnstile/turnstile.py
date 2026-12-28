import asyncio

import httpx
from pydantic import SecretStr

from .errors import TurnstileErrors
from .response import TurnstileResponse


class TurnstileVerifier:
    def __init__(self, client: httpx.AsyncClient) -> None:
        self._client = client

    async def verify(self, token: str, host: str, secret: SecretStr) -> None:
        try:
            async with asyncio.timeout(5):
                verification_response = await self._client.post(
                    "https://challenges.cloudflare.com/turnstile/v0/siteverify",
                    data={
                        "secret": secret.get_secret_value(),
                        "response": token,
                    },
                )
        except (TimeoutError, httpx.TimeoutException):
            raise TurnstileErrors.unavailable("siteverify-timeout") from None
        except httpx.HTTPError:
            raise TurnstileErrors.unavailable("siteverify-transport-error") from None
        TurnstileResponse.validate(verification_response, host)
