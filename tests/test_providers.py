import httpx
import pytest
from fastapi.testclient import TestClient

URL = "/contact/send/message"


@pytest.mark.parametrize(
    "verification,status,errors",
    [
        (
            httpx.Response(200, json={"success": True, "hostname": "school.test"}),
            403,
            ["hostname-mismatch"],
        ),
        (
            httpx.Response(
                200, json={"success": False, "error-codes": ["invalid-input-response", "private"]}
            ),
            403,
            ["invalid-input-response"],
        ),
        (httpx.Response(200, json={"error-codes": ["internal-error"]}), 502, ["internal-error"]),
        (httpx.Response(200, json=[]), 502, ["siteverify-invalid-response"]),
        (httpx.Response(200, json={"success": 1}), 502, ["siteverify-invalid-response"]),
        (httpx.Response(200, json={"success": True}), 403, ["hostname-mismatch"]),
        (httpx.Response(200, text="invalid"), 502, ["siteverify-invalid-response"]),
        (httpx.Response(503), 502, ["siteverify-http-503"]),
        (httpx.ReadTimeout("private"), 502, ["siteverify-timeout"]),
        (httpx.ConnectError("private"), 502, ["siteverify-transport-error"]),
    ],
)
def test_verification_failures(client, providers, payload, verification, status, errors) -> None:
    providers.verification = verification
    result = client.post(URL, json=payload)
    assert result.status_code == status
    assert result.json()["errors"] == errors
    assert not providers.emails
    assert "private" not in result.text


@pytest.mark.parametrize(
    "outcome,status,reason",
    [
        (200, 502, "send-failed"),
        (401, 502, "send-failed"),
        (503, 502, "send-outcome-unknown"),
        (504, 504, "send-outcome-unknown"),
        (httpx.ReadTimeout("private"), 504, "send-outcome-unknown"),
        (httpx.ConnectError("private"), 502, "send-outcome-unknown"),
    ],
)
def test_mail_failures_do_not_retry(client, providers, payload, outcome, status, reason) -> None:
    providers.status = outcome
    result = client.post(URL, json=payload)
    assert result.status_code == status
    assert result.json()["reason"] == reason
    assert "private" not in result.text
    assert len(providers.emails) == 1


def test_timeout_persists_across_restart(settings, providers, payload) -> None:
    providers.status = 504
    with TestClient(providers.app(settings)) as first:
        assert first.post(URL, json=payload).status_code == 504
    payload["turnstileToken"] = "fresh"
    with TestClient(providers.app(settings)) as second:
        assert second.post(URL, json=payload).status_code == 409
    assert len(providers.emails) == 1


def test_replayed_token(client, payload, providers) -> None:
    assert client.post(URL, json=payload).status_code == 200
    providers.verification = httpx.Response(
        200, json={"success": False, "error-codes": ["timeout-or-duplicate"]}
    )
    assert client.post(URL, json=payload).status_code == 403
    events = providers.finished_span("contact.submit").events
    assert "contact.duplicate.detected" in [e.name for e in events]
    assert len(providers.emails) == 1


def test_replay_lookup_failure_preserves_rejection(client, settings, providers, payload) -> None:
    settings.contact_submissions_db.unlink()
    providers.verification = httpx.Response(
        200, json={"success": False, "error-codes": ["timeout-or-duplicate"]}
    )
    response = client.post(URL, json=payload)
    assert response.status_code == 403
    assert response.json()["errors"] == ["timeout-or-duplicate"]
    assert not providers.emails
