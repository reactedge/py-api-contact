import re


def valid_email(value: str) -> bool:
    local, _, domain = value.partition("@")
    atom = r"[a-zA-Z0-9!#$%&'*+/=?^`{|}~_-]+"
    label = r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?"
    return (
        len(value) <= 254
        and len(local) <= 64
        and "." in domain
        and all(re.fullmatch(atom, part) for part in local.split("."))
        and all(re.fullmatch(label, part) for part in domain.split("."))
    )
