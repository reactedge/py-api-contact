import httpx

from contactus.lib.errors import ContactError

from .errors import TurnstileErrors


class TurnstileResponse:
    @classmethod
    def validate(cls, response: httpx.Response, host: str) -> None:
        if not response.is_success:
            raise TurnstileErrors.unavailable(f"siteverify-http-{response.status_code}")
        verification_payload = cls._parse(response)
        error_codes = TurnstileErrors.filter(verification_payload.get("error-codes"))
        if "internal-error" in error_codes:
            raise TurnstileErrors.unavailable("internal-error")
        if not isinstance(verification_payload.get("success"), bool):
            raise TurnstileErrors.unavailable("siteverify-invalid-response")
        if verification_payload["success"]:
            returned_hostname = verification_payload.get("hostname")
            if isinstance(returned_hostname, str) and returned_hostname.lower() == host:
                return
            error_codes = ["hostname-mismatch"]
        raise ContactError(
            403, "cloudflare-rejected", "Cloudflare rejected the submission", error_codes
        )

    @staticmethod
    def _parse(response: httpx.Response) -> dict[str, object]:
        try:
            verification_payload = response.json()
        except (ValueError, RecursionError):
            raise TurnstileErrors.unavailable("siteverify-invalid-response") from None
        if not isinstance(verification_payload, dict):
            raise TurnstileErrors.unavailable("siteverify-invalid-response")
        return verification_payload
