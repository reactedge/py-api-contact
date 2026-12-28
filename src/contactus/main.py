import httpx
import uvicorn
from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from opentelemetry.sdk.trace import TracerProvider

from contactus.access.request_limits import RequestLimits, SubmissionRateLimiter
from contactus.config import Settings
from contactus.lib.cors import Cors
from contactus.lib.errors import ContactError
from contactus.lib.invalid_request import InvalidRequest
from contactus.lib.lifespan import Lifespan
from contactus.observability.operation import RequestTracingMiddleware
from contactus.observability.tracing import Tracing
from contactus.routes import contact, status


def create_app(
    settings: Settings | None = None,
    *,
    transport: httpx.AsyncBaseTransport | None = None,
    tracing: TracerProvider | None = None,
) -> FastAPI:
    config = settings or Settings()
    tracer_provider = tracing or Tracing.create(
        config.otel_service_name, config.otel_version, config.otel_endpoint
    )
    app = FastAPI(
        lifespan=Lifespan(config, tracer_provider, transport).manage,
        openapi_url=None,
        redirect_slashes=False,
    )
    app.add_exception_handler(RequestValidationError, InvalidRequest.handle)
    app.add_exception_handler(ContactError, ContactError.handle)
    prefix = config.service_prefix
    app.include_router(status.router, prefix=prefix)
    app.include_router(contact.router, prefix=prefix)
    submit_path = prefix + contact.PATH
    app.add_middleware(
        RequestLimits, traffic=SubmissionRateLimiter(submit_path, config.submissions_per_minute)
    )
    Cors.install(app, config.origins)
    app.add_middleware(RequestTracingMiddleware, provider=tracer_provider, submit=submit_path)
    return app


def run() -> None:
    config = Settings()
    uvicorn.run(create_app(config), host=config.host, port=config.port, access_log=False)
