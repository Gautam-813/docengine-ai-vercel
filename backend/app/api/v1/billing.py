from fastapi import APIRouter, Depends
from app.core.auth import get_current_user
from app.models.user import User

router = APIRouter()


@router.get("/plans")
async def get_plans():
    return [
        {"name": "Free", "price": 0, "features": ["Basic PDF tools", "Limited documents", "5 AI credits"]},
        {"name": "Premium", "price": 9.99, "features": ["Unlimited documents", "Full AI access", "OCR", "No ads"]},
        {"name": "Business", "price": 29.99, "features": ["Team accounts", "More storage", "Advanced automation"]},
    ]


@router.post("/subscribe")
async def subscribe(
    data: dict,
    current_user: User = Depends(get_current_user),
):
    return {"status": "active"}


@router.get("/status")
async def subscription_status(
    current_user: User = Depends(get_current_user),
):
    return {"plan": "free", "status": "active", "renews_at": None}
