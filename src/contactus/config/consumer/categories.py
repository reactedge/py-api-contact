class Categories:
    @staticmethod
    def verify(allowed: set[str], recipients: dict[str, str]) -> None:
        if any(category != category.strip() for category in allowed):
            raise ValueError("Categories must not contain surrounding whitespace")
        if not recipients.keys() <= allowed:
            raise ValueError("Unknown recipient category")
