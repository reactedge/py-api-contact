import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from opentelemetry.sdk.trace import ReadableSpan, TracerProvider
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


class Providers:
    def __init__(self) -> None:
        self.tokens: list[str] = []
        self.emails: list[tuple[str, dict[str, Any]]] = []
        self.status: int | Exception = 201
        self.verification: httpx.Response | Exception | None = None
        self.spans = InMemorySpanExporter()

    async def dispatch(self, request: httpx.Request) -> httpx.Response:
        if request.url.host == "challenges.cloudflare.com":
            form = parse_qs(request.content.decode())
            self.tokens.append(form["response"][0])
            if isinstance(self.verification, Exception):
                raise self.verification
            if self.verification is not None:
                return self.verification
            return httpx.Response(
                200, json={"success": True, "hostname": form["secret"][0].removeprefix("secret-")}
            )
        assert request.url == httpx.URL("https://api.brevo.com/v3/smtp/email")
        self.emails.append((request.headers["api-key"], json.loads(request.content)))
        if isinstance(self.status, Exception):
            raise self.status
        return httpx.Response(self.status, text="private provider details")

    def finished_spans(self, name: str) -> list[ReadableSpan]:
        return [span for span in self.spans.get_finished_spans() if span.name == name]

    def finished_span(self, name: str) -> ReadableSpan:
        return self.finished_spans(name)[-1]

    def app(self, settings: Settings) -> FastAPI:
        provider = TracerProvider(sampler=ALWAYS_ON)
        provider.add_span_processor(SimpleSpanProcessor(self.spans))
        return create_app(settings, transport=httpx.MockTransport(self.dispatch), tracing=provider)


@pytest.fixture
def providers() -> Providers:
    return Providers()


@pytest.fixture
def client(settings: Settings, providers: Providers) -> Iterator[TestClient]:
    with TestClient(providers.app(settings)) as client:
        yield client
