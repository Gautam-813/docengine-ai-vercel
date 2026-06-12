from fastapi import APIRouter, Depends
from app.core.auth import get_current_user
from app.models.user import User

router = APIRouter()


@router.get("")
async def check_credits(
    current_user: User = Depends(get_current_user),
):
    return {"remaining": 100}
