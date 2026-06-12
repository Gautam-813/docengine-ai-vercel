from fastapi import APIRouter, Depends
from app.core.auth import get_current_user
from app.models.user import User

router = APIRouter()


@router.post("")
async def save_signature(
    current_user: User = Depends(get_current_user),
):
    return {"id": "pending"}


@router.get("")
async def list_signatures(
    current_user: User = Depends(get_current_user),
):
    return []
