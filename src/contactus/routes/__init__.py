from fastapi import FastAPI

from contactus.routes import contact, status


def setup_routes(app: FastAPI, prefix: str) -> None:
    app.include_router(status.router, prefix=prefix)
    app.include_router(contact.router, prefix=prefix)
