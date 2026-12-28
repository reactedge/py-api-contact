from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from contactus.main import run


def test_entry_point(settings, providers) -> None:
    app = providers.app(settings)
    with (
        patch("contactus.main.Settings", return_value=settings),
        patch("contactus.main.create_app", return_value=app) as app_factory,
        patch("contactus.main.uvicorn.run") as run_server,
    ):
        run()
    app_factory.assert_called_once_with(settings)
    run_server.assert_called_once_with(app, host="127.0.0.1", port=settings.port, access_log=False)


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
    (span,) = providers.spans.get_finished_spans()
    assert span.name == "contact.submit"
    assert span.attributes["http.response.status_code"] == 415
    assert not providers.tokens


def test_submission_lifetime(settings, providers) -> None:
    app = providers.app(settings)
    with TestClient(app):
        assert app.state.submission is not None
    assert not hasattr(app.state, "submission")
