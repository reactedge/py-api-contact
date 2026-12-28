import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, Request
from opentelemetry.sdk.trace import TracerProvider

from contactus.config import Settings
from contactus.model.contact.submission import ContactSubmission
from contactus.model.contact.submission.attempts import SubmissionAttempts
from contactus.model.contact.submission.mail import EnquirySender
from contactus.model.contact.submission.turnstile import TurnstileVerifier
from contactus.model.contact.submission.validation import SubmissionValidator


class Lifespan:
    def __init__(
        self,
        settings: Settings,
        provider: TracerProvider,
        transport: httpx.AsyncBaseTransport | None,
    ) -> None:
        self._tracer_provider = provider
        self._transport = transport
        self._attempts = SubmissionAttempts(settings.contact_submissions_db)
        self._validator = SubmissionValidator(settings.consumers)
        self._brevo_endpoint = settings.brevo_endpoint

    @asynccontextmanager
    async def manage(self, app: FastAPI) -> AsyncIterator[None]:
        try:
            await asyncio.to_thread(self._attempts.initialise)
            async with httpx.AsyncClient(
                transport=self._transport, timeout=10, follow_redirects=False, trust_env=False
            ) as http_client:
                app.state.submission = ContactSubmission(
                    self._validator,
                    TurnstileVerifier(http_client),
                    self._attempts,
                    EnquirySender(http_client, self._brevo_endpoint),
                )
                try:
                    yield
                finally:
                    del app.state.submission
        finally:
            await asyncio.to_thread(self._tracer_provider.shutdown)

    @staticmethod
    def submission(request: Request) -> ContactSubmission:
        submission: ContactSubmission = request.app.state.submission
        return submission
