from typing import Self

from pydantic import UUID4, BaseModel, ConfigDict, Field, ValidationError
from starlette.datastructures import QueryParams


class SubmissionIdentifiers(BaseModel):
    """Client IDs only associate traces. They cannot authorise or deduplicate an enquiry."""

    model_config = ConfigDict(frozen=True)
    correlation_id: UUID4 = Field(alias="correlationId")
    submission_id: UUID4 = Field(alias="submissionId")

    @classmethod
    def parse(cls, query: QueryParams) -> Self | None:
        if any(len(query.getlist(key)) != 1 for key in ("correlationId", "submissionId")):
            return None
        try:
            ids = cls.model_validate(dict(query))
        except ValidationError:
            return None
        return ids if ids.correlation_id != ids.submission_id else None
