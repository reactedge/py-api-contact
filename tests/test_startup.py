from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from contactus.main import run


def test_entry_point(settings, providers) -> None:
    app = providers.app(settings)
    with (
        patch("contactus.main.Settings", return_value=settings),
        patch("contactus.main.create_app", return_value=app) as factory,
        patch("contactus.main.uvicorn.run") as serve,
    ):
        run()
    factory.assert_called_once_with(settings)
    serve.assert_called_once_with(app, host="127.0.0.1", port=settings.port, access_log=False)


@pytest.mark.parametrize("prefix", ["", "/contact", "/api/contact"])
def test_observation_wraps_cors_and_limits(settings, providers, prefix) -> None:
    settings.service_prefix = prefix
    origin = "https://flowers.test"
    with TestClient(providers.app(settings)) as client:
        response = client.post(
            prefix + "/send/message",
            content="bad",
            headers={"Origin": origin, "Content-Type": "text/plain"},
        )
    assert response.status_code == 415
    assert response.headers["access-control-allow-origin"] == origin
    assert response.headers["cache-control"] == "no-store"
    span, request = providers.spans.get_finished_spans()
    assert request.name == "contact.request"
    assert request.attributes["url.path"] == prefix + "/send/message"
    assert request.attributes["http.response.status_code"] == 415
    assert span.parent.span_id == request.context.span_id
    assert span.name == "contact.submit"
    assert span.attributes["http.response.status_code"] == 415
    assert not providers.tokens


def test_submission_lifetime(settings, providers) -> None:
    app = providers.app(settings)
    with TestClient(app):
        assert app.state.submission is not None
    assert not hasattr(app.state, "submission")


def test_mounted_service_uses_the_same_route_for_telemetry_and_limits(
    settings, providers, payload, monkeypatch
) -> None:
    monkeypatch.setattr("contactus.access.request_limits.traffic.monotonic", lambda: 60)
    settings.submissions_per_minute = 1
    with TestClient(providers.app(settings), root_path="/gateway") as client:
        path = "/gateway/contact/send/message"
        assert client.post(path, json=payload).status_code == 200
        assert client.post(path, json=payload).status_code == 429
    assert len(providers.finished_spans("contact.submit")) == 2
    assert len(providers.emails) == 1
