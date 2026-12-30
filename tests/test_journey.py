from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

EVENTS = "/contact/events/contact"
SUBMIT = "/contact/send/message"
HEADERS = {"Origin": "https://flowers.test"}
IDS = {"correlationId": str(uuid4()), "submissionId": str(uuid4())}
VISIT = {"event": "form-visited", "sequence": 1, "correlationId": IDS["correlationId"]}


def test_complete_journey(client, providers, payload) -> None:
    stages = ["form-visited", "form-started", "form-submitted"]
    for sequence, event in enumerate(stages, 1):
        body = {**VISIT, "event": event, "sequence": sequence}
        assert client.post(EVENTS, headers=HEADERS, json=body).status_code == 204
    assert not providers.tokens and not providers.emails
    response = client.post(SUBMIT, headers=HEADERS, params=IDS, json=payload)
    assert response.json() == {"status": "ok"}
    spans = providers.spans.get_finished_spans()
    assert [span.name for span in spans] == ["contact.journey"] * 3 + ["contact.submit"]
    for span in spans:
        assert span.attributes["contact.journey.id"] == IDS["correlationId"]
        assert span.attributes["correlation.id"] == IDS["correlationId"]
        assert span.attributes["contact.journey.origin"] == HEADERS["Origin"]
        assert "private-token" not in span.to_json()
    assert spans[-1].attributes["contact.submission.id"] == IDS["submissionId"]
    events = [
        event for span in spans for event in span.events if not event.name.startswith("contact.")
    ]
    assert [event.name for event in events] == stages + ["api-received", "email-accepted"]
    assert [e.attributes["contact.journey.sequence"] for e in events[:3]] == [1, 2, 3]
    assert len(providers.tokens) == len(providers.emails) == 1


@pytest.mark.parametrize(
    "changes",
    [
        {"event": "api-received"},
        {"event": "email-accepted"},
        {"event": "form_started"},
        {"sequence": True},
        {"sequence": 0},
        {"sequence": "1"},
        {"correlationId": "private-token"},
        {"message": "private-token"},
    ],
)
def test_invalid_milestone(client, providers, changes) -> None:
    response = client.post(EVENTS, headers=HEADERS, json={**VISIT, **changes})
    assert response.status_code == 400
    span = providers.spans.get_finished_spans()[-1]
    assert "private-token" not in response.text + span.to_json()
    assert "contact.journey.id" not in span.attributes
    assert not providers.tokens and not providers.emails


def test_journey_access(settings, providers, payload, monkeypatch) -> None:
    monkeypatch.setattr("contactus.access.request_limits.traffic.monotonic", lambda: 60)
    settings.journey_events_per_minute = 3
    with TestClient(providers.app(settings)) as client:
        assert client.post(EVENTS, json=VISIT).status_code == 403
        assert (
            client.post(EVENTS, headers={"origin": "https://bad.test"}, json=VISIT).status_code
            == 403
        )
        headers = {**HEADERS, "Access-Control-Request-Method": "POST"}
        assert client.options(EVENTS, headers=headers).status_code == 200
        assert client.post(EVENTS, headers=HEADERS, json=VISIT).status_code == 204
        assert client.post(EVENTS, headers=HEADERS, json=VISIT).status_code == 429
        assert client.post(SUBMIT, headers=HEADERS, json=payload).status_code == 200


@pytest.mark.parametrize(
    "params",
    [
        {},
        {"correlationId": IDS["correlationId"]},
        {**IDS, "submissionId": "private-token"},
        {**IDS, "submissionId": IDS["correlationId"]},
        {**IDS, "correlationId": [IDS["correlationId"], str(uuid4())]},
    ],
)
def test_untracked_submission(client, providers, payload, params) -> None:
    response = client.post(SUBMIT, headers=HEADERS, params=params, json=payload)
    assert response.status_code == 200
    span = providers.spans.get_finished_spans()[-1]
    assert "contact.journey.id" not in span.attributes
    assert all(event.name.startswith("contact.") for event in span.events)
    assert "private-token" not in span.to_json()


def test_no_false_acceptance(client, providers, payload) -> None:
    providers.status = 500
    for status in (502, 409):
        response = client.post(SUBMIT, headers=HEADERS, params=IDS, json=payload)
        assert response.status_code == status
        span = providers.spans.get_finished_spans()[-1]
        assert span.attributes["contact.submission.id"] == IDS["submissionId"]
        names = [event.name for event in span.events]
        assert names.count("api-received") == 1
        assert "email-accepted" not in names
    assert len(providers.emails) == 1
