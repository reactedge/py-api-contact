from contextlib import suppress

import httpx
import uvicorn
from fastapi import FastAPI
from opentelemetry.sdk.trace import TracerProvider

from contactus.config import Settings
from contactus.lib.initialisers import initialise_app
from contactus.lib.lifespan import lifespan
from contactus.observability.tracing import setup_tracing


def create_app(
    settings: Settings | None = None,
    *,
    transport: httpx.AsyncBaseTransport | None = None,
    tracing: TracerProvider | None = None,
) -> FastAPI:
    config = settings or Settings()
    provider = tracing if tracing is not None else setup_tracing(config)
    try:
        app = FastAPI(
            lifespan=lifespan(config, provider, transport),
            openapi_url=None,
            redirect_slashes=False,
        )
        initialise_app(app, config, provider)
    except Exception:
        # Lifespan has not started. Preserve the original failure if cleanup fails.
        if tracing is None:
            with suppress(Exception):
                provider.shutdown()
        raise
    return app


def start_server() -> None:
    config = Settings()
    uvicorn.run(create_app(config), host="127.0.0.1", port=config.port, access_log=False)
