from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from opentelemetry.sdk.trace import TracerProvider

from contactus.access.request_limits import RequestLimits
from contactus.access.traffic import Traffic
from contactus.config import Settings
from contactus.lib.cors import setup_cors
from contactus.lib.errors import ContactError, contact_error, invalid_request
from contactus.observability.operation import Observation
from contactus.routes import contact, setup_routes


def initialise_app(app: FastAPI, config: Settings, provider: TracerProvider) -> None:
    app.add_exception_handler(RequestValidationError, invalid_request)
    app.add_exception_handler(ContactError, contact_error)
    setup_routes(app, config.service_prefix)
    submit = str(app.url_path_for(contact.send_message.__name__))
    # Starlette runs the last middleware registered first, including on rejected requests.
    app.add_middleware(RequestLimits, traffic=Traffic(submit, contact.SUBMISSIONS_PER_MINUTE))
    setup_cors(app, config)
    app.add_middleware(Observation, provider=provider, submit=submit)
