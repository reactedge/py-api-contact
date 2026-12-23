import uvicorn

from contactus.config import Settings
from contactus.lib.initialisers import create_app


def start_server() -> None:
    config = Settings()
    uvicorn.run(create_app(config), host="127.0.0.1", port=config.port, access_log=False)
