from asyncio import to_thread

from pydantic import SecretStr

from contactus.lib.errors import ContactError
from contactus.observability.events import ContactEvent

from .attempts import SubmissionAttempts
from .turnstile import TurnstileVerifier


class TokenVerification:
    def __init__(self, verifier: TurnstileVerifier, attempts: SubmissionAttempts) -> None:
        self._verifier = verifier
        self._attempts = attempts

    async def verify(self, token: str, host: str, secret: SecretStr) -> None:
        ContactEvent.record("turnstile.requested")
        try:
            await self._verifier.verify(token, host, secret)
        except ContactError as exc:
            ContactEvent.record("turnstile.failed", exc.reason)
            if "timeout-or-duplicate" in (exc.errors or []) and await to_thread(
                self._attempts.has_token, token
            ):
                ContactEvent.record("duplicate.detected")
            raise
        ContactEvent.record("turnstile.succeeded")
