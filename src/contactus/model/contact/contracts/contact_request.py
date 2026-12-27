from pydantic import BaseModel, Field


class ContactRequest(BaseModel):
    origin: str
    category: str
    fields: dict[str, str]
    token: str | None = Field(default=None, alias="turnstileToken", repr=False)
