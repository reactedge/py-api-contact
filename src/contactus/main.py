import httpx
import uvicorn
from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from opentelemetry.sdk.trace import TracerProvider

from contactus.access.request_limits import RequestLimits, Traffic
from contactus.config import Settings
from contactus.lib.cors import Cors
from contactus.lib.errors import ContactError
from contactus.lib.invalid_request import InvalidRequest
from contactus.lib.lifespan import Lifespan
from contactus.observability.operation import Observation
from contactus.observability.tracing import Tracing
from contactus.routes import contact, journey, status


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
    install_routes(app, config, provider)
    return app


def install_routes(app: FastAPI, config: Settings, provider: TracerProvider) -> None:
    prefix = config.service_prefix
    app.include_router(status.router, prefix=prefix)
    app.include_router(contact.router, prefix=prefix)
    app.include_router(journey.router, prefix=prefix)
    app.state.journey_origins = frozenset(config.origins)
    submit_path, journey_path = prefix + contact.PATH, prefix + journey.PATH
    limits = {
        submit_path: Traffic(config.submissions_per_minute),
        journey_path: Traffic(config.journey_events_per_minute),
    }
    app.add_middleware(RequestLimits, traffic=limits)
    Cors.install(app, config.origins)
    app.add_middleware(
        Observation,
        provider=provider,
        operations={submit_path: "contact.submit", journey_path: "contact.journey"},
    )


def run() -> None:
    config = Settings()
    uvicorn.run(create_app(config), host=config.host, port=config.port, access_log=False)
