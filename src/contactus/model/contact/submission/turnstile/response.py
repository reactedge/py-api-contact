import httpx

from contactus.lib.errors import ContactError


class TurnstileResponse:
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
    def validate(cls, response: httpx.Response, host: str) -> None:
        if not response.is_success:
            raise cls.unavailable(f"siteverify-http-{response.status_code}")
        result = cls._parse(response)
        errors = cls._known_codes(result.get("error-codes"))
        if "internal-error" in errors:
            raise cls.unavailable("internal-error")
        if not isinstance(result.get("success"), bool):
            raise cls.unavailable("siteverify-invalid-response")
        if result["success"]:
            hostname = result.get("hostname")
            if isinstance(hostname, str) and hostname.lower() == host:
                return
            errors = ["hostname-mismatch"]
        raise ContactError(403, "cloudflare-rejected", "Cloudflare rejected the submission", errors)

    @classmethod
    def _parse(cls, response: httpx.Response) -> dict[str, object]:
        try:
            result = response.json()
        except (ValueError, RecursionError):
            raise cls.unavailable("siteverify-invalid-response") from None
        if not isinstance(result, dict):
            raise cls.unavailable("siteverify-invalid-response")
        return result

    @classmethod
    def _known_codes(cls, codes: object) -> list[str]:
        if not isinstance(codes, list):
            return []
        return [code for code in codes if isinstance(code, str) and code in cls._KNOWN_CODES]

    @staticmethod
    def unavailable(code: str) -> ContactError:
        return ContactError(
            502, "cloudflare-unreachable", "Cloudflare verification unavailable", [code]
        )
