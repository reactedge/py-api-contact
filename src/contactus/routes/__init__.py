from fastapi import FastAPI
from opentelemetry.sdk.trace import TracerProvider

from contactus.access.request_limits import RequestLimits, Traffic
from contactus.config import Settings
from contactus.controller.contact_handler.telemetry_observer import TelemetryObserver
from contactus.lib.cors import Cors
from contactus.observability.activity import OpenTelemetryObserver
from contactus.observability.request_operation_middleware import RequestOperationMiddleware

from . import contact, journey, status


def install(app: FastAPI, config: Settings, provider: TracerProvider) -> None:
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
        RequestOperationMiddleware,
        telemetry=OpenTelemetryObserver(provider.get_tracer("contactus")),
        operation_name="contact.request",
        operations={
            ("POST", submit_path): (contact.OPERATION, TelemetryObserver.for_submission),
            ("POST", journey_path): (journey.OPERATION, None),
        },
    )
