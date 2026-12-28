from asyncio import to_thread

from contactus.lib.errors import ContactError
from contactus.observability.events import ContactEvent

from ..contracts import ContactRequest
from .attempts import SubmissionAttempts
from .mail import EnquirySender
from .turnstile import TurnstileVerifier
from .validation import SubmissionValidator
from .verification import TokenVerification


class ContactSubmission:
    def __init__(
        self,
        validator: SubmissionValidator,
        verifier: TurnstileVerifier,
        attempts: SubmissionAttempts,
        sender: EnquirySender,
    ) -> None:
        self._validator = validator
        self._verification = TokenVerification(verifier, attempts)
        self._attempts = attempts
        self._sender = sender

    async def submit(self, body: ContactRequest, origin: str | None) -> None:
        try:
            enquiry, token, consumer = self._validator.validate(body, origin)
        except ContactError as exc:
            ContactEvent.record("validation.failed", exc.reason)
            raise
        ContactEvent.record("validation.succeeded")
        await self._verification.verify(token, enquiry.origin, consumer.turnstile_secret)
        if not await to_thread(self._attempts.claim, enquiry, token):
            ContactEvent.record("duplicate.detected", "duplicate-submission")
            raise ContactError(
                409,
                "duplicate-submission",
                "An email submission has already been attempted for this enquiry",
            )
        await self._sender.send(enquiry, consumer.delivery_for(enquiry.category))
