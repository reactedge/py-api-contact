import asyncio
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient

EVENTS = "/contact/events/contact"
SUBMIT = "/contact/send/message"
HEADERS = {"Origin": "https://flowers.test"}
IDS = {"correlationId": str(uuid4()), "submissionId": str(uuid4())}
VISIT = {"event": "feature-seen", "sequence": 1, "correlationId": IDS["correlationId"]}


def test_complete_journey(client, providers, payload) -> None:
    assert client.post(EVENTS, headers=HEADERS, json=VISIT).status_code == 204
    assert not providers.tokens and not providers.emails
    response = client.post(SUBMIT, headers=HEADERS, params=IDS, json=payload)
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    complete = {**VISIT, "event": "feature-complete", "sequence": 2}
    assert client.post(EVENTS, headers=HEADERS, json=complete).status_code == 204
    spans = providers.spans.get_finished_spans()
    assert len(spans) == 7
    for span in spans:
        assert span.attributes["correlation.id"] == IDS["correlationId"]
        assert "private-token" not in span.to_json()
    routes = [span for span in spans if span.name in {"contact.journey", "contact.submit"}]
    requests = providers.finished_spans("contact.request")
    for route, request in zip(routes, requests, strict=True):
        assert route.parent.span_id == request.context.span_id
        assert route.attributes["contact.journey.id"] == IDS["correlationId"]
        assert route.attributes["contact.journey.origin"] == HEADERS["Origin"]
    events = [
        event for route in routes for event in route.events if not event.name.startswith("contact.")
    ]
    assert [event.name for event in events] == [
        "feature-seen",
        "api-received",
        "email-accepted",
        "feature-complete",
    ]
    assert len(providers.tokens) == len(providers.emails) == 1


def test_ordered_journey_attributes(client, providers) -> None:
    for sequence, event in enumerate(["feature-seen", "feature-failed", "feature-complete"], 1):
        body = {**VISIT, "event": event, "sequence": sequence}
        assert client.post(EVENTS, headers=HEADERS, json=body).status_code == 204
        route = providers.finished_span("contact.journey")
        assert route.attributes["journey.event"] == event
        assert route.attributes["journey.sequence"] == sequence
        (milestone,) = [item for item in route.events if item.name == event]
        assert milestone.attributes["contact.journey.sequence"] == sequence
        assert "journey.event" not in providers.finished_span("contact.request").attributes
    assert not providers.emails and not providers.tokens


def test_submission_trace(client, providers, payload) -> None:
    assert client.post(SUBMIT, headers=HEADERS, params=IDS, json=payload).status_code == 200
    provider, route, request = providers.spans.get_finished_spans()
    assert request.name == "contact.request" and request.parent is None
    assert route.name == "contact.submit" and route.parent.span_id == request.context.span_id
    assert provider.name == "contact.provider" and provider.parent.span_id == route.context.span_id
    assert request.context.trace_id == route.context.trace_id == provider.context.trace_id
    assert request.attributes["journey.event"] == "api-received"
    assert route.attributes["journey.event"] == "email-accepted"
    assert route.attributes["submission.outcome"] == "accepted"
    assert (
        route.attributes["submission.id"]
        == route.attributes["contact.submission.id"]
        == IDS["submissionId"]
    )
    assert "submission.id" not in request.attributes and "submission.id" not in provider.attributes
    assert provider.attributes["http.response.status_code"] == 201
    assert "journey.event" not in provider.attributes
    assert all(value not in str(providers.emails) for value in IDS.values())


@pytest.mark.parametrize(
    "changes",
    [
        {"event": "api-received"},
        {"event": "email-accepted"},
        {"event": "form-visited"},
        {"event": "form-started"},
        {"event": "form-submitted"},
        {"event": "form_start"},
        {"event": "form_submit"},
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
    assert response.json() == {"error": "Invalid payload", "reason": "invalid-payload"}
    for span in providers.spans.get_finished_spans():
        assert "private-token" not in response.text + span.to_json()
        assert "journey.event" not in span.attributes
        assert "contact.journey.id" not in span.attributes
        assert "correlation.id" not in span.attributes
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
    for span in providers.spans.get_finished_spans():
        assert "contact.journey.id" not in span.attributes
        assert "correlation.id" not in span.attributes
        assert "submission.id" not in span.attributes
        assert "journey.event" not in span.attributes
        assert all(event.name.startswith("contact.") for event in span.events)
        assert "private-token" not in span.to_json()


def test_no_false_acceptance(client, providers, payload) -> None:
    providers.status = 500
    for status in (502, 409):
        response = client.post(SUBMIT, headers=HEADERS, params=IDS, json=payload)
        assert response.status_code == status
        span = providers.finished_span("contact.submit")
        assert (
            providers.finished_span("contact.request").attributes["journey.event"] == "api-received"
        )
        assert span.attributes["submission.outcome"] == "error"
        assert "journey.event" not in span.attributes
        assert span.attributes["contact.submission.id"] == IDS["submissionId"]
        names = [event.name for event in span.events]
        assert names.count("api-received") == 1
        assert "email-accepted" not in names
    assert len(providers.emails) == 1
    (provider,) = providers.finished_spans("contact.provider")
    assert provider.attributes["error.type"] == "provider_error"
    assert provider.attributes["http.response.status_code"] == 500
    assert "private provider details" not in provider.to_json()


def test_receipt_before_body_validation(client, providers) -> None:
    response = client.post(SUBMIT, headers=HEADERS, params=IDS, content="invalid")
    assert response.status_code == 415
    route, request = providers.spans.get_finished_spans()
    assert request.attributes["journey.event"] == "api-received"
    assert "journey.event" not in route.attributes
    assert route.attributes["correlation.id"] == IDS["correlationId"]
    assert not providers.tokens and not providers.emails


def test_concurrent_trace_isolation(settings, providers, payload) -> None:
    ids = {"correlationId": str(uuid4()), "submissionId": str(uuid4())}
    other = {**payload, "category": "general", "origin": "school.test", "turnstileToken": "second"}
    app = providers.app(settings)

    async def submit_both() -> None:
        async with app.router.lifespan_context(app):
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="https://contact.test"
            ) as client:
                results = await asyncio.gather(
                    client.post(SUBMIT, headers=HEADERS, params=IDS, json=payload),
                    client.post(
                        SUBMIT, headers={"Origin": "https://school.test"}, params=ids, json=other
                    ),
                )
        assert [response.status_code for response in results] == [200, 200]

    asyncio.run(submit_both())
    expected = {"https://flowers.test": IDS, "https://school.test": ids}
    routes = providers.finished_spans("contact.submit")
    assert len(routes) == 2
    for route in routes:
        pair = expected[route.attributes["contact.journey.origin"]]
        assert route.attributes["submission.id"] == pair["submissionId"]
        for span in providers.spans.get_finished_spans():
            if span.context.trace_id == route.context.trace_id:
                assert span.attributes["correlation.id"] == pair["correlationId"]
