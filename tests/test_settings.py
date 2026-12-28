import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from contactus.config import Settings


def test_local_example(tmp_path, monkeypatch, providers) -> None:
    monkeypatch.delenv("CONSUMERS", raising=False)
    settings = Settings(
        _env_file=Path(".env.example"), contact_submissions_db=tmp_path / "example.sqlite"
    )
    assert settings.origins == ["http://localhost:3000", "https://flowers.test"]
    with TestClient(providers.app(settings)) as client:
        assert client.get("/status").json() == {"status": "ok"}
    assert not providers.tokens and not providers.emails


@pytest.mark.parametrize("stage", ["development", "staging", "production"])
def test_environment_isolation(stage, tmp_path, consumers, monkeypatch) -> None:
    host = f"{stage}.test"
    consumer = {**consumers["school.test"], "origins": [f"https://{host}"]}
    env_path = tmp_path / f".env.{stage}"
    env_path.write_text(f"CONSUMERS='{json.dumps({host: consumer})}'\n")
    monkeypatch.delenv("CONSUMERS", raising=False)
    assert Settings(_env_file=env_path).origins == consumer["origins"]
    monkeypatch.setenv("CONSUMERS", json.dumps(consumers))
    assert set(Settings(_env_file=env_path).consumers) == set(consumers)
    del consumers["flowers.test"]["brevo_api_key"]
    monkeypatch.setenv("CONSUMERS", json.dumps(consumers))
    with pytest.raises(ValidationError, match="brevo_api_key"):
        Settings(_env_file=Path(".env.example"))


@pytest.mark.parametrize("consumers_json", ["{}", "[]", "{"])
def test_invalid_map(consumers_json, monkeypatch) -> None:
    monkeypatch.setenv("CONSUMERS", consumers_json)
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_duplicate_hostname(consumers, monkeypatch) -> None:
    consumer_json = json.dumps(consumers["flowers.test"])
    monkeypatch.setenv(
        "CONSUMERS", f'{{"flowers.test":{consumer_json},"flowers.test":{consumer_json}}}'
    )
    with pytest.raises(ValidationError, match="Duplicate key"):
        Settings(_env_file=None)


def test_missing_consumers(monkeypatch) -> None:
    monkeypatch.delenv("CONSUMERS", raising=False)
    with pytest.raises(ValidationError, match="consumers"):
        Settings(_env_file=None)


@pytest.mark.parametrize("field", ["turnstile_secret", "brevo_api_key"])
def test_missing_credentials(consumers, field) -> None:
    consumers["school.test"][field] = "   "
    with pytest.raises(ValidationError) as error:
        Settings(_env_file=None, consumers=consumers)
    assert "secret-flowers.test" not in str(error.value)
    assert "key-flowers.test" not in str(error.value)


def test_secrets_are_masked(settings) -> None:
    for output in (repr(settings), settings.model_dump_json()):
        assert "secret-flowers.test" not in output
        assert "key-flowers.test" not in output


@pytest.mark.parametrize("host", ["", "*.test", "Site.test", "foo..test", "site.test:3000", "-bad"])
def test_invalid_hostname(consumers, host) -> None:
    consumer = consumers.pop("school.test")
    consumer["origins"] = [f"https://{host}"]
    with pytest.raises(ValidationError):
        Settings(_env_file=None, consumers={host: consumer})


@pytest.mark.parametrize(
    "origin",
    [
        "https://school.test",
        "https://flowers.test/path",
        "https://user@flowers.test",
        "https://flowers.test?query",
        "https://flowers.test#fragment",
        "ftp://flowers.test",
        "https://flowers.test:65536",
        "https://flowers.test:",
        "*",
    ],
)
def test_invalid_browser_origin(consumers, origin) -> None:
    consumers["flowers.test"]["origins"] = ["https://flowers.test", origin]
    with pytest.raises(ValidationError):
        Settings(_env_file=None, consumers=consumers)


@pytest.mark.parametrize(
    "invalid_settings",
    [
        {"categories": []},
        {"categories": [" general"]},
        {"origins": []},
        {"sender": "bad"},
        {"recipient": "bad"},
        {"template_id": 0},
        {"typo": 1},
        {"category_recipients": {"general": "bad"}},
        {"category_recipients": {"listing": "other@school.test"}},
    ],
)
def test_invalid_consumer(consumers, invalid_settings) -> None:
    consumers["school.test"].update(invalid_settings)
    with pytest.raises(ValidationError):
        Settings(_env_file=None, consumers=consumers)


def test_consumer_categories(client, providers, payload) -> None:
    payload["category"] = "bouquet"
    url = "/contact/send/message"
    assert client.post(url, json={**payload, "origin": "school.test"}).status_code == 400
    assert not providers.tokens
    assert client.post(url, json=payload).status_code == 200
    assert providers.emails[0][1]["to"] == [{"email": "admin@flowers.test"}]


def test_legacy_endpoint_alias(settings, monkeypatch) -> None:
    settings_fields = settings.model_dump(exclude={"brevo_endpoint"})
    monkeypatch.setenv("BREVO_ENDOINT", "https://legacy.test")
    assert Settings(_env_file=None, **settings_fields).brevo_endpoint == "https://legacy.test"
    monkeypatch.setenv("BREVO_ENDPOINT", "https://current.test")
    assert Settings(_env_file=None, **settings_fields).brevo_endpoint == "https://current.test"


def test_multiple_origins_with_ports(consumers) -> None:
    origins = ["https://flowers.test", "http://flowers.test:3000"]
    consumers["flowers.test"]["origins"] = origins
    settings = Settings(_env_file=None, consumers=consumers)
    assert settings.consumers["flowers.test"].origins == origins
