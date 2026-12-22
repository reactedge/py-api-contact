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
        (httpx.Response(200, text="invalid"), 502, ["siteverify-invalid-response"]),
        (httpx.Response(503), 502, ["siteverify-http-503"]),
        (httpx.ReadTimeout("private"), 502, ["siteverify-timeout"]),
        (httpx.ConnectError("private"), 502, ["siteverify-transport-error"]),
    ],
)
def test_verification_failures(client, providers, payload, verification, status, errors):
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
def test_mail_failures_do_not_retry(client, providers, payload, outcome, status, reason):
    providers.status = outcome
    result = client.post(URL, json=payload)
    assert result.status_code == status
    assert result.json()["reason"] == reason
    assert "private" not in result.text
    assert len(providers.emails) == 1


def test_timeout_persists_across_restart(settings, providers, payload):
    providers.status = 504
    with TestClient(providers.app(settings)) as first:
        assert first.post(URL, json=payload).status_code == 504
    payload["turnstileToken"] = "fresh"
    with TestClient(providers.app(settings)) as second:
        assert second.post(URL, json=payload).status_code == 409
    assert len(providers.emails) == 1


def test_replayed_token(client, payload, providers):
    assert client.post(URL, json=payload).status_code == 200
    providers.verification = httpx.Response(
        200, json={"success": False, "error-codes": ["timeout-or-duplicate"]}
    )
    assert client.post(URL, json=payload).status_code == 403
    events = providers.spans.get_finished_spans()[-1].events
    assert "contact.duplicate.detected" in [e.name for e in events]
    assert len(providers.emails) == 1


def test_duplicate_after_acceptance(client, payload, providers):
    assert client.post(URL, json=payload).status_code == 200
    payload["turnstileToken"] = "fresh"
    assert client.post(URL, json=payload).status_code == 409
    assert len(providers.emails) == 1
