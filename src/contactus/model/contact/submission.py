import sqlite3
from asyncio import to_thread
from contextlib import suppress

from contactus.config import Consumer, Settings
from contactus.lib.errors import ContactError
from contactus.observability.events import event

from .contracts import ContactRequest
from .enquiry import Enquiry
from .mail import EnquirySender
from .submission_attempts import SubmissionAttempts
from .turnstile import TurnstileVerifier


class ContactSubmission:
    def __init__(
        self,
        settings: Settings,
        verifier: TurnstileVerifier,
        attempts: SubmissionAttempts,
        sender: EnquirySender,
    ):
        self._settings = settings
        self._verifier = verifier
        self._attempts = attempts
        self._sender = sender

    def _validate(self, body: ContactRequest, origin: str | None) -> tuple[Enquiry, str, Consumer]:
        token = body.token
        if not token or not token.strip():
            raise ContactError(400, "missing-cloudflare-token", "Missing Cloudflare token")
        site = self._settings.consumers.get(body.origin.strip().lower())
        if site is None or (origin is not None and origin not in site.origins):
            raise ContactError(403, "forbidden-origin", "Forbidden")
        enquiry = Enquiry.parse(body, site.categories)
        if len(token) > 2048:
            raise ContactError(400, "invalid-cloudflare-token", "Invalid Cloudflare token")
        return enquiry, token, site

    async def submit(self, body: ContactRequest, origin: str | None) -> None:
        try:
            enquiry, token, site = self._validate(body, origin)
        except ContactError as exc:
            event("validation.failed", exc.reason)
            raise
        event("validation.succeeded")
        await self._verify(token, enquiry.origin, site)
        if not await to_thread(self._attempts.claim, enquiry, token):
            event("duplicate.detected", "duplicate-submission")
            raise ContactError(
                409,
                "duplicate-submission",
                "An email submission has already been attempted for this enquiry",
            )
        await self._sender.send(enquiry, site, self._settings.brevo_endpoint)

    async def _verify(self, token: str, host: str, site: Consumer) -> None:
        event("turnstile.requested")
        try:
            await self._verifier.verify(token, host, site)
        except ContactError as exc:
            event("turnstile.failed", exc.reason)
            if "timeout-or-duplicate" in (exc.errors or []):
                with suppress(sqlite3.Error):
                    if await to_thread(self._attempts.has_token, token):
                        event("duplicate.detected")
            raise
        event("turnstile.succeeded")
