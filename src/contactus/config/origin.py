from urllib.parse import urlsplit


class BrowserOrigin:
    @staticmethod
    def verify(origin: str, host: str) -> None:
        url = urlsplit(origin)
        port = f":{url.port}" if url.port is not None else ""
        if url.scheme not in {"https", "http"} or origin != f"{url.scheme}://{host}{port}":
            raise ValueError("Each browser origin must match its configured hostname")
