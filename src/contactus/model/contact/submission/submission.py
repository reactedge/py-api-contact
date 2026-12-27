from asyncio import to_thread

from pydantic import SecretStr

from contactus.lib.errors import ContactError
from contactus.observability.events import ContactEvent

from ..contracts import ContactRequest
from .attempts import SubmissionAttempts
from .mail import EnquirySender
from .turnstile import TurnstileVerifier
from .validation import SubmissionValidator


class ContactSubmission:
    def __init__(
        self,
        validator: SubmissionValidator,
        verifier: TurnstileVerifier,
        attempts: SubmissionAttempts,
        sender: EnquirySender,
    ) -> None:
        self._validator = validator
        self._verifier = verifier
        self._attempts = attempts
        self._sender = sender

    async def submit(self, body: ContactRequest, origin: str | None) -> None:
        try:
            enquiry, token, site = self._validator.validate(body, origin)
        except ContactError as exc:
            ContactEvent.record("validation.failed", exc.reason)
            raise
        ContactEvent.record("validation.succeeded")
        await self._verify(token, enquiry.origin, site.turnstile_secret)
        if not await to_thread(self._attempts.claim, enquiry, token):
            ContactEvent.record("duplicate.detected", "duplicate-submission")
            raise ContactError(
                409,
                "duplicate-submission",
                "An email submission has already been attempted for this enquiry",
            )
        await self._sender.send(enquiry, site.delivery_for(enquiry.category))

    async def _verify(self, token: str, host: str, secret: SecretStr) -> None:
        ContactEvent.record("turnstile.requested")
        try:
            await self._verifier.verify(token, host, secret)
        except ContactError as exc:
            ContactEvent.record("turnstile.failed", exc.reason)
            if "timeout-or-duplicate" in (exc.errors or []):
                if await to_thread(self._attempts.has_token, token):
                    ContactEvent.record("duplicate.detected")
            raise
        ContactEvent.record("turnstile.succeeded")
