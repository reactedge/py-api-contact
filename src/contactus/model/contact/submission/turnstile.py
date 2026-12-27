import asyncio

import httpx
from pydantic import SecretStr

from contactus.lib.errors import ContactError

KNOWN = {
    "missing-input-secret",
    "invalid-input-secret",
    "missing-input-response",
    "invalid-input-response",
    "bad-request",
    "timeout-or-duplicate",
    "internal-error",
}


class TurnstileVerifier:
    def __init__(self, client: httpx.AsyncClient) -> None:
        self._client = client

    async def verify(self, token: str, host: str, secret: SecretStr) -> None:
        try:
            async with asyncio.timeout(5):
                response = await self._client.post(
                    "https://challenges.cloudflare.com/turnstile/v0/siteverify",
                    data={
                        "secret": secret.get_secret_value(),
                        "response": token,
                    },
                )
        except (TimeoutError, httpx.TimeoutException):
            raise self._unavailable("siteverify-timeout") from None
        except httpx.HTTPError:
            raise self._unavailable("siteverify-transport-error") from None
        if not response.is_success:
            raise self._unavailable(f"siteverify-http-{response.status_code}")
        self._check(response, host)

    @classmethod
    def _check(cls, response: httpx.Response, host: str) -> None:
        try:
            result = response.json()
        except (ValueError, RecursionError):
            raise cls._unavailable("siteverify-invalid-response") from None
        if not isinstance(result, dict):
            raise cls._unavailable("siteverify-invalid-response")
        errors = cls._known_codes(result.get("error-codes"))
        if "internal-error" in errors:
            raise cls._unavailable("internal-error")
        if not isinstance(result.get("success"), bool):
            raise cls._unavailable("siteverify-invalid-response")
        if result["success"]:
            hostname = result.get("hostname")
            if isinstance(hostname, str) and hostname.lower() == host:
                return
            errors = ["hostname-mismatch"]
        raise ContactError(403, "cloudflare-rejected", "Cloudflare rejected the submission", errors)

    @staticmethod
    def _unavailable(code: str) -> ContactError:
        return ContactError(
            502, "cloudflare-unreachable", "Cloudflare verification unavailable", [code]
        )

    @staticmethod
    def _known_codes(codes: object) -> list[str]:
        if not isinstance(codes, list):
            return []
        return [code for code in codes if isinstance(code, str) and code in KNOWN]
