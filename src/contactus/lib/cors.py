from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware


class Cors:
    @staticmethod
    def install(app: FastAPI, origins: list[str]) -> None:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=origins,
            allow_methods=["GET", "HEAD", "POST"],
            allow_headers=["Content-Type"],
        )
