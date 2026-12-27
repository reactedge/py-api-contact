from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from contactus.config import Settings


def setup_cors(app: FastAPI, settings: Settings) -> None:
    origins = settings.origins
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_methods=["GET", "HEAD", "POST"],
        allow_headers=["Content-Type"],
    )
