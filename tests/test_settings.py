from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from contactus.config import Settings


def test_local_example(tmp_path, monkeypatch, providers, payload):
    monkeypatch.delenv("CONSUMERS", raising=False)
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
    assert settings.consumers["www.flowers.test"].origins == ["https://www.flowers.test"]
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


def test_empty_consumers_rejected():
    with pytest.raises(ValidationError):
        Settings(_env_file=None, consumers={})


def test_flat_mismatch_rejected():
    with pytest.raises(ValidationError, match="FRONTEND_URL"):
        Settings(
            _env_file=None,
            contact_allowed_origins="flowers.test",
            frontend_url="https://other.test",
        )


def test_unrecognised_category_destination(settings):
    site = settings.consumers["flowers.test"]
    with pytest.raises(ValidationError):
        type(site).model_validate(
            {**site.model_dump(), "category_recipients": {"no": "test@example.org"}}
        )
