from typing import Literal

from pydantic import BaseModel


class Success(BaseModel):
    status: Literal["ok"] = "ok"
