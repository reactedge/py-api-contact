import re

from .origin import BrowserOrigin


class Site:
    _LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")

    @classmethod
    def verify(cls, host: str, origins: list[str]) -> None:
        if len(host) > 253 or not all(cls._LABEL.fullmatch(label) for label in host.split(".")):
            raise ValueError("CONSUMERS keys must be lowercase hostnames")
        for origin in origins:
            BrowserOrigin.verify(origin, host)
