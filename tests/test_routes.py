import json

import pytest
from fastapi.testclient import TestClient

URL = "/contact/send/message"


def test_prefix_and_status(client) -> None:
    assert client.get("/status").status_code == 404
    response = client.get("/contact/status")
    assert response.json() == {"status": "ok"}
    assert response.headers["cache-control"] == "no-store"
    assert client.head("/contact/status").status_code == 200


def test_quota_and_preflights(settings, providers, payload, monkeypatch) -> None:
    monkeypatch.setattr("contactus.access.request_limits.traffic.monotonic", lambda: 60)
    with TestClient(providers.app(settings)) as client:
        origin = "https://flowers.test"
        headers = {"Origin": origin, "Access-Control-Request-Method": "POST"}
        assert client.options(URL, headers=headers).headers["access-control-allow-origin"] == origin
        assert client.post(URL, json=payload).status_code == 200
        for _ in range(29):
            assert client.post(URL, json={}).status_code == 400
        assert client.post(URL, json=payload).status_code == 429
        assert client.get("/contact/status").status_code == 200
        assert client.options(URL, headers=headers).status_code == 200
        assert (
            client.options(URL, headers={**headers, "Origin": "https://other.test"}).status_code
            == 400
        )
    assert len(providers.tokens) == 1


@pytest.mark.parametrize(
    "body,content_type,encoding,expected_status",
    [
        ("", "application/json", "identity", 400),
        ("{", "application/json", "identity", 400),
        ("x" * 32769, "application/json", "identity", 413),
        ("{}", "text/plain", "identity", 415),
        ("{}", "application/json", "gzip", 415),
    ],
)
def test_request_limits(client, providers, body, content_type, encoding, expected_status) -> None:
    response = client.post(
        URL, content=body, headers={"content-type": content_type, "content-encoding": encoding}
    )
    assert response.status_code == expected_status
    assert response.json()["error"]
    assert providers.tokens == []


@pytest.mark.parametrize(
    "overrides,expected_status,expected_reason",
    [
        ({"origin": "malicious.test"}, 403, "forbidden-origin"),
        ({"category": "tutor"}, 400, "invalid-category"),
        ({"fields": []}, 400, "invalid-payload"),
        ({"fields": {}}, 400, "missing-fields"),
        ({"turnstileToken": None}, 400, "missing-cloudflare-token"),
        ({"turnstileToken": "x" * 2049}, 400, "invalid-cloudflare-token"),
    ],
)
def test_rejections_before_provider(
    client, payload, providers, overrides, expected_status, expected_reason
) -> None:
    response = client.post(URL, json={**payload, **overrides})
    assert response.status_code == expected_status
    assert response.json()["reason"] == expected_reason
    assert not providers.tokens


def test_fields(client, payload, providers) -> None:
    payload["fields"]["email"] = "a..b@example.org"
    assert client.post(URL, json=payload).json()["reason"] == "invalid-email"
    payload["fields"]["email"] = "a@example.org"
    payload["fields"]["message"] = "é" * 1001
    assert client.post(URL, json=payload).json()["reason"] == "message-too-long"
    payload["fields"]["message"] = "é" * 1000
    payload["category"] = ""
    assert client.post(URL, json=payload).status_code == 200
    assert providers.emails[0][1]["to"] == [{"email": "admin@flowers.test"}]


def test_additional_fields(client, payload, providers) -> None:
    payload["fields"].update({"Delivery date": "Sunday", "Bouquet": "Rosés", "category": "gift"})
    response = client.post(URL, json=payload)
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    ((_, brevo_payload),) = providers.emails
    assert brevo_payload["params"]["message"] == (
        "Hello\nWorld\n\nDelivery date: Sunday\nBouquet: Rosés\ncategory: gift"
    )
    assert brevo_payload["params"]["category"] == "listing"
    assert brevo_payload["to"] == [{"email": "team@flowers.test"}]


def test_additional_fields_sanitised(client, payload, providers) -> None:
    payload["fields"][" <b>Call</b>\r\ntime "] = " <i>After</i>\x00six<script>hidden</script> "
    payload["fields"]["<style>hidden</style>"] = "unlabelled"
    assert client.post(URL, json=payload).status_code == 200
    ((_, brevo_payload),) = providers.emails
    assert brevo_payload["params"]["message"] == "Hello\nWorld\n\nCall time: After six"


def test_recipient_resolution(client, payload, providers) -> None:
    headers = {"Origin": "https://school.test"}
    assert client.post(URL, json=payload, headers=headers).status_code == 403
    assert not providers.tokens
    headers = {"Origin": "https://flowers.test"}
    payload["fields"]["recipient"] = "user@example.org"
    assert client.post(URL, json=payload, headers=headers).status_code == 200
    api_key, brevo_payload = providers.emails[0]
    assert api_key == "key-flowers.test"
    assert brevo_payload["to"] == [{"email": "team@flowers.test"}]
    assert "recipient" not in brevo_payload["params"]


def test_delivery_and_safe_tracing(client, payload, providers) -> None:
    assert client.post(URL, json=payload).json() == {"status": "ok"}
    api_key, brevo_payload = providers.emails[0]
    assert api_key == "key-flowers.test"
    assert brevo_payload["templateId"] == 1
    assert brevo_payload["replyTo"] == {"email": "a@example.org"}
    assert brevo_payload["params"] == dict(
        origin="flowers.test",
        name="Visitor",
        message="Hello\nWorld",
        category="listing",
        email="a@example.org",
    )
    (span,) = providers.spans.get_finished_spans()
    assert [event.name for event in span.events] == [
        "contact." + stage
        for stage in (
            "api.received",
            "validation.succeeded",
            "turnstile.requested",
            "turnstile.succeeded",
            "email.requested",
            "email.accepted",
            "api.succeeded",
        )
    ]
    assert span.attributes["http.response.status_code"] == 200
    for sensitive_value in ["Visitor", "a@example.org", "Hello", "private-token", api_key]:
        assert sensitive_value not in span.to_json()


def test_streaming_body_limit(client, providers) -> None:
    body_chunks = (chunk for chunk in [b" " * 16384, b" " * 16384, b"{}"])
    response = client.post(URL, content=body_chunks, headers={"content-type": "application/json"})
    assert response.status_code == 413
    assert not providers.tokens


def test_same_message_isolated_by_hostname(client, providers, payload) -> None:
    payload["category"] = "general"
    assert client.post(URL, json=payload).status_code == 200
    payload.update(origin="school.test", turnstileToken="different")
    assert client.post(URL, json=payload).status_code == 200
    assert [brevo_payload["to"][0]["email"] for _, brevo_payload in providers.emails] == [
        "admin@flowers.test",
        "admin@school.test",
    ]
    api_key, brevo_payload = providers.emails[1]
    assert api_key == "key-school.test"
    assert brevo_payload["sender"] == {"email": "hello@school.test"}
    assert brevo_payload["templateId"] == 2


def test_normalised_hostname_selects_consumer(client, providers, payload) -> None:
    payload.update(origin=" SCHOOL.TEST ", category=" group ")
    response = client.post(URL, headers={"Origin": "https://school.test"}, json=payload)
    assert response.status_code == 200
    ((api_key, brevo_payload),) = providers.emails
    assert api_key == "key-school.test"
    assert brevo_payload["to"] == [{"email": "admin@school.test"}]
    assert brevo_payload["params"]["origin"] == "school.test"
    assert brevo_payload["params"]["category"] == "group"


def test_request_at_body_limit(client, payload, providers) -> None:
    body = json.dumps(payload).encode().ljust(32768, b" ")
    response = client.post(
        URL, content=body, headers={"Content-Type": "application/json; charset=utf-8"}
    )
    assert response.status_code == 200
    assert len(providers.emails) == 1
