from contactus.lib.errors import ContactError


class TurnstileErrors:
    _KNOWN_CODES = {
        "missing-input-secret",
        "invalid-input-secret",
        "missing-input-response",
        "invalid-input-response",
        "bad-request",
        "timeout-or-duplicate",
        "internal-error",
    }

    @classmethod
    def filter(cls, codes: object) -> list[str]:
        if not isinstance(codes, list):
            return []
        return [code for code in codes if isinstance(code, str) and code in cls._KNOWN_CODES]

    @staticmethod
    def unavailable(code: str) -> ContactError:
        return ContactError(
            502, "cloudflare-unreachable", "Cloudflare verification unavailable", [code]
        )
