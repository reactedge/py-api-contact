import re


class EmailAddress:
    _ATOM = re.compile(r"[a-zA-Z0-9!#$%&'*+/=?^`{|}~_-]+")
    _LABEL = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?")

    @classmethod
    def is_valid(cls, value: str) -> bool:
        local_part, _, domain = value.partition("@")
        return (
            len(value) <= 254
            and len(local_part) <= 64
            and "." in domain
            and all(cls._ATOM.fullmatch(atom) for atom in local_part.split("."))
            and all(cls._LABEL.fullmatch(label) for label in domain.split("."))
        )
