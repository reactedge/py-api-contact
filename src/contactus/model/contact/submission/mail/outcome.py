from contactus.lib.errors import ContactError


class DeliveryOutcome:
    @classmethod
    def verify(cls, status: int) -> None:
        if status >= 500:
            raise cls.uncertain(timeout=status == 504)
        if status != 201:
            raise ContactError(502, "send-failed", "Email provider did not confirm acceptance")

    @staticmethod
    def uncertain(*, timeout: bool) -> ContactError:
        return ContactError(
            504 if timeout else 502,
            "send-outcome-unknown",
            "Email submission could not be confirmed",
        )
