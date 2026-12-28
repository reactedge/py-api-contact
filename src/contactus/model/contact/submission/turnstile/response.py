import httpx

from contactus.lib.errors import ContactError

from .errors import TurnstileErrors


class TurnstileResponse:
    @classmethod
    def validate(cls, response: httpx.Response, host: str) -> None:
        if not response.is_success:
            raise TurnstileErrors.unavailable(f"siteverify-http-{response.status_code}")
        result = cls._parse(response)
        errors = TurnstileErrors.filter(result.get("error-codes"))
        if "internal-error" in errors:
            raise TurnstileErrors.unavailable("internal-error")
        if not isinstance(result.get("success"), bool):
            raise TurnstileErrors.unavailable("siteverify-invalid-response")
        if result["success"]:
            hostname = result.get("hostname")
            if isinstance(hostname, str) and hostname.lower() == host:
                return
            errors = ["hostname-mismatch"]
        raise ContactError(403, "cloudflare-rejected", "Cloudflare rejected the submission", errors)

    @staticmethod
    def _parse(response: httpx.Response) -> dict[str, object]:
        try:
            result = response.json()
        except (ValueError, RecursionError):
            raise TurnstileErrors.unavailable("siteverify-invalid-response") from None
        if not isinstance(result, dict):
            raise TurnstileErrors.unavailable("siteverify-invalid-response")
        return result
