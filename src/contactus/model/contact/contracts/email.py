import re


class EmailAddress:
    _ATOM = re.compile(r"[a-zA-Z0-9!#$%&'*+/=?^`{|}~_-]+")
    _LABEL = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?")

    @classmethod
    def is_valid(cls, value: str) -> bool:
        local, _, domain = value.partition("@")
        return (
            len(value) <= 254
            and len(local) <= 64
            and "." in domain
            and all(cls._ATOM.fullmatch(part) for part in local.split("."))
            and all(cls._LABEL.fullmatch(part) for part in domain.split("."))
        )
