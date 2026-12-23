import json
from urllib.parse import parse_qs

import httpx
import pytest
from fastapi.testclient import TestClient
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.sdk.trace.sampling import ALWAYS_ON

from contactus.config import Settings
from contactus.main import create_app


@pytest.fixture
def settings(tmp_path):
    return Settings(
        _env_file=None,
        frontend_url="https://flowers.test,https://school.test",
        contact_allowed_origins="flowers.test,school.test",
        contact_sender_email="hello@flowers.test",
        admin_email="admin@flowers.test",
        contact_category_recipients={"listing": "team@flowers.test"},
        cloudflare_turnstile_secret="secret-flowers.test",
        brevo_api_key="key-flowers.test",
        service_prefix="/contact",
        contact_submissions_db=tmp_path / "test.sqlite",
    )


@pytest.fixture
def payload():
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
    def __init__(self):
        self.tokens = []
        self.emails = []
        self.status = 201
        self.verification = None
        self.spans = InMemorySpanExporter()

    async def dispatch(self, request):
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

    def app(self, settings):
        provider = TracerProvider(sampler=ALWAYS_ON)
        provider.add_span_processor(SimpleSpanProcessor(self.spans))
        return create_app(settings, transport=httpx.MockTransport(self.dispatch), tracing=provider)


@pytest.fixture
def providers():
    return Providers()


@pytest.fixture
def client(settings, providers):
    with TestClient(providers.app(settings)) as client:
        yield client
