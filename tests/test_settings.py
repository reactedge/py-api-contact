from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from contactus.config import Settings


def test_local_example(tmp_path, monkeypatch, providers, payload):
    for name, value in {
        "FRONTEND_URL": "https://flowers.test, https://www.flowers.test",
        "CONTACT_ALLOWED_ORIGINS": "flowers.test,www.flowers.test",
        "CLOUDFLARE_TURNSTILE_SECRET": "secret-flowers.test",
        "BREVO_API_KEY": "fake",
        "CONTACT_SENDER_EMAIL": "from@flowers.test",
        "ADMIN_EMAIL": "owner@flowers.test",
        "CONTACT_CATEGORY_RECIPIENTS": '{"listing":"list@flowers.test"}',
    }.items():
        monkeypatch.setenv(name, value)
    settings = Settings(
        _env_file=Path(".env.example"), contact_submissions_db=tmp_path / "example.sqlite"
    )
    assert settings.otel_host == "http://localhost:4318"
    assert settings.origins == ["https://flowers.test", "https://www.flowers.test"]
    payload["category"] = "listing"
    with TestClient(providers.app(settings)) as client:
        assert client.get("/status").status_code == 200
        assert (
            client.post(
                "/send/message", json=payload, headers={"Origin": "https://www.flowers.test"}
            ).status_code
            == 403
        )
        assert (
            client.post(
                "/send/message", json=payload, headers={"Origin": "https://flowers.test"}
            ).status_code
            == 200
        )
    assert providers.emails[0][1]["to"] == [{"email": "list@flowers.test"}]


def test_missing_credentials(settings):
    with pytest.raises(ValidationError):
        Settings.model_validate({**settings.model_dump(), "brevo_api_key": ""})


def test_invalid_browser_origin(settings):
    with pytest.raises(ValidationError, match="FRONTEND_URL"):
        Settings.model_validate(
            {**settings.model_dump(), "frontend_url": "https://flowers.test/path"}
        )


def test_unrecognised_category_destination(settings):
    with pytest.raises(ValidationError):
        Settings.model_validate(
            {**settings.model_dump(), "contact_category_recipients": {"no": "test@example.org"}}
        )


def test_node_endpoint_alias(settings, monkeypatch):
    data = settings.model_dump(exclude={"brevo_endpoint"})
    monkeypatch.setenv("BREVO_ENDOINT", "https://legacy.test")
    assert Settings(_env_file=None, **data).brevo_endpoint == "https://legacy.test"
    monkeypatch.setenv("BREVO_ENDPOINT", "https://current.test")
    assert Settings(_env_file=None, **data).brevo_endpoint == "https://current.test"


def test_node_environment_keys():
    assert set(Settings.model_fields) == {
        "port",
        "frontend_url",
        "service_prefix",
        "contact_allowed_origins",
        "cloudflare_turnstile_secret",
        "brevo_endpoint",
        "brevo_api_key",
        "contact_sender_email",
        "admin_email",
        "contact_category_recipients",
        "contact_submissions_db",
        "otel_host",
        "otel_service_name",
    }
