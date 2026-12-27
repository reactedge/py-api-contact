from pydantic import SecretStr


class Credentials:
    @staticmethod
    def verify(turnstile_secret: SecretStr, brevo_api_key: SecretStr) -> None:
        if not all(
            secret.get_secret_value().strip() for secret in (turnstile_secret, brevo_api_key)
        ):
            raise ValueError("Missing provider credentials")
