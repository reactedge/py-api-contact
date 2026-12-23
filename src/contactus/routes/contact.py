from typing import Annotated

from fastapi import APIRouter, Depends, Request

from contactus.controller.contact_handler import ContactHandler, get_handler
from contactus.model.contact.contracts import ContactRequest, Success

router = APIRouter()
SUBMISSIONS_PER_MINUTE = 30


@router.post("/send/message")
async def send_message(
    body: ContactRequest, request: Request, handler: Annotated[ContactHandler, Depends(get_handler)]
) -> Success:
    return await handler.send(body, request)
