import re
from urllib.parse import urlsplit


class HostnameValidator:
    _LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")

    @classmethod
    def validate(cls, host: str, origins: list[str]) -> None:
        cls._check_syntax(host)
        for origin in origins:
            cls._check_origin(host, origin)

    @classmethod
    def _check_syntax(cls, host: str) -> None:
        if len(host) > 253 or not all(cls._LABEL.fullmatch(part) for part in host.split(".")):
            raise ValueError("CONSUMERS keys must be lowercase hostnames")

    @staticmethod
    def _check_origin(host: str, origin: str) -> None:
        url = urlsplit(origin)
        port = f":{url.port}" if url.port is not None else ""
        if url.scheme not in {"https", "http"} or origin != f"{url.scheme}://{host}{port}":
            raise ValueError("Each browser origin must match its configured hostname")
