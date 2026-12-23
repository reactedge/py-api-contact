from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from contactus.main import run


def test_entry_point(settings, providers):
    app = providers.app(settings)
    with (
        patch("contactus.lib.server.Settings", return_value=settings),
        patch("contactus.lib.server.create_app", return_value=app) as factory,
        patch("contactus.lib.server.uvicorn.run") as serve,
    ):
        run()
    factory.assert_called_once_with(settings)
    serve.assert_called_once_with(app, host="127.0.0.1", port=settings.port, access_log=False)


@pytest.mark.parametrize("prefix", ["", "/contact", "/api/contact"])
def test_observation_wraps_cors_and_limits(settings, providers, prefix):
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


def test_startup_error(capsys):
    failure = RuntimeError("private credential")
    with (
        patch("contactus.main.start_server", side_effect=failure),
        pytest.raises(SystemExit) as exc,
    ):
        run()
    assert exc.value.code == 1
    assert exc.value.__cause__ is failure
    output = capsys.readouterr()
    assert output.out == ""
    assert output.err == "Contact API failed to start: RuntimeError\n"


@pytest.mark.parametrize("signal", [KeyboardInterrupt(), SystemExit(3)])
def test_process_exit_passes_through(signal, capsys):
    with (
        patch("contactus.main.start_server", side_effect=signal),
        pytest.raises(type(signal)) as exc,
    ):
        run()
    assert exc.value is signal
    assert capsys.readouterr().err == ""


def test_server_passes_created_app_to_initialiser(settings):
    from contactus.lib.server import create_app

    with (
        patch("contactus.lib.server.setup_tracing") as setup,
        patch("contactus.lib.server.initialise_app") as initialise,
    ):
        app = create_app(settings)
    initialise.assert_called_once_with(app, settings, setup.return_value)
    setup.return_value.shutdown.assert_not_called()


@pytest.mark.parametrize("stage", ["FastAPI", "initialise_app"])
def test_factory_failure_releases_own_tracing(settings, stage):
    from contactus.main import create_app

    with (
        patch("contactus.lib.server.setup_tracing") as setup,
        patch(f"contactus.lib.server.{stage}", side_effect=RuntimeError("startup")),
        pytest.raises(RuntimeError, match="startup"),
    ):
        setup.return_value.shutdown.side_effect = RuntimeError("cleanup")
        create_app(settings)
    setup.return_value.shutdown.assert_called_once_with()


def test_factory_failure_leaves_injected_tracing_with_caller(settings):
    from unittest.mock import Mock

    from contactus.main import create_app

    provider = Mock()
    with (
        patch("contactus.lib.server.initialise_app", side_effect=RuntimeError("startup")),
        pytest.raises(RuntimeError, match="startup"),
    ):
        create_app(settings, tracing=provider)
    provider.shutdown.assert_not_called()
