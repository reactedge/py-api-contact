from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from contactus.config import Settings
from contactus.main import create_app


def test_local_example(tmp_path, monkeypatch):
    monkeypatch.delenv("CONSUMERS", raising=False)
    settings = Settings(
        _env_file=Path(".env.example"),
        contact_submissions_db=tmp_path / "example.sqlite",
        otel_endpoint=None,
    )
    with TestClient(create_app(settings)) as client:
        assert client.get(settings.service_prefix + "/status").status_code == 200


def test_unrecognised_category_destination(settings):
    site = settings.consumers["flowers.test"]
    with pytest.raises(ValidationError):
        type(site).model_validate(
            {**site.model_dump(), "category_recipients": {"no": "test@example.org"}}
        )
