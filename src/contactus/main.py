import sys

from contactus.lib.initialisers import create_app as create_app
from contactus.lib.server import start_server


def run() -> None:
    try:
        start_server()
    except Exception as error:
        # Configuration errors can contain credentials. Keep raw values out of stderr.
        print(f"Contact API failed to start: {type(error).__name__}", file=sys.stderr)
        raise SystemExit(1) from error
