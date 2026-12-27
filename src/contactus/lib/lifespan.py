import asyncio
from collections.abc import AsyncIterator, Callable
from contextlib import AbstractAsyncContextManager, asynccontextmanager

import httpx
from fastapi import FastAPI
from opentelemetry.sdk.trace import TracerProvider

from contactus.config import Settings
from contactus.model.contact.submission import ContactSubmission
from contactus.model.contact.submission.attempts import SubmissionAttempts
from contactus.model.contact.submission.mail import EnquirySender
from contactus.model.contact.submission.turnstile import TurnstileVerifier
from contactus.model.contact.submission.validation import SubmissionValidator


def lifespan(
    settings: Settings, provider: TracerProvider, transport: httpx.AsyncBaseTransport | None
) -> Callable[[FastAPI], AbstractAsyncContextManager[None]]:
    @asynccontextmanager
    async def manage(app: FastAPI) -> AsyncIterator[None]:
        try:
            attempts = SubmissionAttempts(settings.contact_submissions_db)
            await asyncio.to_thread(attempts.initialise)
            async with httpx.AsyncClient(
                transport=transport, timeout=10, follow_redirects=False, trust_env=False
            ) as client:
                app.state.submission = ContactSubmission(
                    SubmissionValidator(settings.consumers),
                    TurnstileVerifier(client),
                    attempts,
                    EnquirySender(client, settings.brevo_endpoint),
                )
                try:
                    yield
                finally:
                    del app.state.submission
        finally:
            await asyncio.to_thread(provider.shutdown)

    return manage
