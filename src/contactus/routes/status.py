from fastapi import APIRouter

from contactus.model.contact.contracts import Success

router = APIRouter()


@router.get("/status")
@router.head("/status", include_in_schema=False)
async def status() -> Success:
    return Success()
