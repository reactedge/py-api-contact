import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.sdk.trace.sampling import ALWAYS_ON

from contactus.config import Settings
from contactus.main import create_app


@pytest.fixture
def consumers() -> dict[str, dict[str, object]]:
    return {
        "flowers.test": {
            "origins": ["https://flowers.test"],
            "categories": ["", "listing", "general", "bouquet"],
            "sender": "hello@flowers.test",
            "recipient": "admin@flowers.test",
            "category_recipients": {"listing": "team@flowers.test"},
            "turnstile_secret": "secret-flowers.test",
            "brevo_api_key": "key-flowers.test",
        },
        "school.test": {
            "origins": ["https://school.test"],
            "categories": ["general", "group"],
            "sender": "hello@school.test",
            "recipient": "admin@school.test",
            "turnstile_secret": "secret-school.test",
            "brevo_api_key": "key-school.test",
            "template_id": 2,
        },
    }


@pytest.fixture
def settings(tmp_path: Path, consumers: dict[str, dict[str, object]]) -> Settings:
    return Settings(
        _env_file=None,
        consumers=consumers,
        service_prefix="/contact",
        contact_submissions_db=tmp_path / "test.sqlite",
    )


@pytest.fixture
def payload() -> dict[str, Any]:
    return {
        "origin": "flowers.test",
        "category": "listing",
        "fields": {
            "name": "<b>Visitor</b>",
            "email": "a@example.org",
            "message": "Hello\r\nWorld<script>hidden</script>",
        },
        "turnstileToken": "private-token",
    }


class FakeProviders:
    def __init__(self) -> None:
        self.tokens: list[str] = []
        self.emails: list[tuple[str, dict[str, Any]]] = []
        self.brevo_outcome: int | Exception = 201
        self.turnstile_outcome: httpx.Response | Exception | None = None
        self.spans = InMemorySpanExporter()

    async def dispatch(self, request: httpx.Request) -> httpx.Response:
        if request.url.host == "challenges.cloudflare.com":
            form = parse_qs(request.content.decode())
            self.tokens.append(form["response"][0])
            if isinstance(self.turnstile_outcome, Exception):
                raise self.turnstile_outcome
            if self.turnstile_outcome is not None:
                return self.turnstile_outcome
            return httpx.Response(
                200, json={"success": True, "hostname": form["secret"][0].removeprefix("secret-")}
            )
        assert request.url == httpx.URL("https://api.brevo.com/v3/smtp/email")
        self.emails.append((request.headers["api-key"], json.loads(request.content)))
        if isinstance(self.brevo_outcome, Exception):
            raise self.brevo_outcome
        return httpx.Response(self.brevo_outcome, text="private provider details")

    def app(self, settings: Settings) -> FastAPI:
        tracer_provider = TracerProvider(sampler=ALWAYS_ON)
        tracer_provider.add_span_processor(SimpleSpanProcessor(self.spans))
        return create_app(
            settings, transport=httpx.MockTransport(self.dispatch), tracing=tracer_provider
        )


@pytest.fixture
def providers() -> FakeProviders:
    return FakeProviders()


@pytest.fixture
def client(settings: Settings, providers: FakeProviders) -> Iterator[TestClient]:
    with TestClient(providers.app(settings)) as client:
        yield client
