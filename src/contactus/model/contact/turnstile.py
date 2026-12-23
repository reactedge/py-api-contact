import asyncio

import httpx

from contactus.config import Settings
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


def unavailable(code: str) -> ContactError:
    return ContactError(
        502, "cloudflare-unreachable", "Cloudflare verification unavailable", [code]
    )


class TurnstileVerifier:
    def __init__(self, client: httpx.AsyncClient):
        self._client = client

    async def verify(self, token: str, host: str, site: Settings) -> None:
        try:
            async with asyncio.timeout(5):
                response = await self._client.post(
                    "https://challenges.cloudflare.com/turnstile/v0/siteverify",
                    data={
                        "secret": site.cloudflare_turnstile_secret.get_secret_value(),
                        "response": token,
                    },
                )
        except (TimeoutError, httpx.TimeoutException):
            raise unavailable("siteverify-timeout") from None
        except httpx.HTTPError:
            raise unavailable("siteverify-transport-error") from None
        if not response.is_success:
            raise unavailable(f"siteverify-http-{response.status_code}")
        self._check(response, host)

    @staticmethod
    def _check(response: httpx.Response, host: str) -> None:
        try:
            result = response.json()
        except (ValueError, RecursionError):
            raise unavailable("siteverify-invalid-response") from None
        if not isinstance(result, dict):
            raise unavailable("siteverify-invalid-response")
        errors = known_codes(result.get("error-codes"))
        if "internal-error" in errors:
            raise unavailable("internal-error")
        if not isinstance(result.get("success"), bool):
            raise unavailable("siteverify-invalid-response")
        if result["success"]:
            hostname = result.get("hostname")
            if isinstance(hostname, str) and hostname.lower() == host:
                return
            errors = ["hostname-mismatch"]
        raise ContactError(403, "cloudflare-rejected", "Cloudflare rejected the submission", errors)


def known_codes(codes: object) -> list[str]:
    if not isinstance(codes, list):
        return []
    return [code for code in codes if isinstance(code, str) and code in KNOWN]
