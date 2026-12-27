import httpx
import uvicorn
from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from opentelemetry.sdk.trace import TracerProvider

from contactus.access.request_limits import RequestLimits, Traffic
from contactus.config import Settings
from contactus.lib.cors import Cors
from contactus.lib.errors import ContactError, contact_error, invalid_request
from contactus.lib.lifespan import Lifespan
from contactus.observability.operation import Observation
from contactus.observability.tracing import Tracing
from contactus.routes import contact, status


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
    app.add_exception_handler(RequestValidationError, invalid_request)
    app.add_exception_handler(ContactError, contact_error)
    prefix = config.service_prefix
    app.include_router(status.router, prefix=prefix)
    app.include_router(contact.router, prefix=prefix)
    submit_path = prefix + contact.PATH
    app.add_middleware(RequestLimits, traffic=Traffic(submit_path, config.submissions_per_minute))
    Cors.install(app, config.origins)
    app.add_middleware(Observation, provider=provider, submit=submit_path)
    return app


def run() -> None:
    config = Settings()
    uvicorn.run(create_app(config), host=config.host, port=config.port, access_log=False)
