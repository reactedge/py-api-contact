from starlette.datastructures import Headers

from contactus.lib.errors import ContactError


class JsonHeaders:
    @staticmethod
    def verify(headers: Headers) -> None:
        if headers.get("content-type", "").split(";")[0].strip().lower() != "application/json":
            raise ContactError(415, "unsupported-media-type", "Expected application/json")
        if headers.get("content-encoding", "identity").lower() != "identity":
            raise ContactError(415, "unsupported-encoding", "Unsupported request encoding")
