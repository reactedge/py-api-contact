import httpx
import uvicorn
from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from opentelemetry.sdk.trace import TracerProvider

from contactus import routes
from contactus.config import Settings
from contactus.lib.errors import ContactError
from contactus.lib.invalid_request import InvalidRequest
from contactus.lib.lifespan import Lifespan
from contactus.observability.tracing import Tracing


def create_app(
    settings: Settings | None = None,
    *,
    transport: httpx.AsyncBaseTransport | None = None,
    tracing: TracerProvider | None = None,
) -> FastAPI:
    config = settings or Settings()
    provider = tracing or Tracing.create(
        config.otel_service_name, config.otel_version, config.otel_endpoint
    )
    app = FastAPI(
        lifespan=Lifespan(config, provider, transport).manage,
        openapi_url=None,
        redirect_slashes=False,
    )
    app.add_exception_handler(RequestValidationError, InvalidRequest.handle)
    app.add_exception_handler(ContactError, ContactError.handle)
    routes.install(app, config, provider)
    return app


def run() -> None:
    config = Settings()
    uvicorn.run(create_app(config), host=config.host, port=config.port, access_log=False)
