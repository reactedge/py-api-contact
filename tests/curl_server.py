"""Run the README curl examples with fake providers and isolated storage."""

from pathlib import Path
from tempfile import TemporaryDirectory

import uvicorn
from conftest import FakeProviders

from contactus.config import Settings

if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        settings = Settings(
            _env_file=None,
            service_prefix="",
            contact_submissions_db=Path(directory) / "submissions.sqlite",
            consumers={
                "flowers.test": {
                    "origins": ["https://flowers.test"],
                    "categories": ["delivery"],
                    "sender": "hello@flowers.test",
                    "recipient": "owner@flowers.test",
                    "turnstile_secret": "secret-flowers.test",
                    "brevo_api_key": "key-flowers.test",
                }
            },
        )
        uvicorn.run(FakeProviders().app(settings), host="127.0.0.1", port=8002, access_log=False)
