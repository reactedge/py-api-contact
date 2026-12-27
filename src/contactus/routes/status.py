from fastapi import APIRouter

from contactus.model.contact.contracts import Success


class Status:
    @staticmethod
    async def check() -> Success:
        return Success()


router = APIRouter()
router.add_api_route(
    "/status", Status.check, methods=["HEAD"], name="status", include_in_schema=False
)
router.add_api_route("/status", Status.check, methods=["GET"], name="status")
