import logging
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.auth import get_current_user
from app.models.user import User
from app.models.user_profile import UserProfile
from app.schemas.forms import (
    ProfileCreateRequest,
    ProfileCreateResponse,
    ProfileListItem,
    ProfileDetailResponse,
)

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("", response_model=ProfileCreateResponse)
async def create_profile(
    request: ProfileCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Create a new user profile with reusable form data."""
    profile = UserProfile(
        user_id=current_user.id,
        profile_name=request.name,
        profile_data=request.profile_data,
    )
    db.add(profile)
    await db.flush()

    return ProfileCreateResponse(id=str(profile.id))


@router.get("", response_model=list[ProfileListItem])
async def list_profiles(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List all profiles for the current user."""
    result = await db.execute(
        select(UserProfile).where(
            UserProfile.user_id == current_user.id,
        ).order_by(UserProfile.created_at.desc())
    )
    profiles = result.scalars().all()

    return [ProfileListItem(id=str(p.id), name=p.profile_name) for p in profiles]


@router.get("/{profile_id}", response_model=ProfileDetailResponse)
async def get_profile(
    profile_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get profile details including all field data."""
    result = await db.execute(
        select(UserProfile).where(
            UserProfile.id == profile_id,
            UserProfile.user_id == current_user.id,
        )
    )
    profile = result.scalar_one_or_none()
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")

    return ProfileDetailResponse(
        id=str(profile.id),
        name=profile.profile_name,
        profile_data=profile.profile_data or {},
        created_at=profile.created_at.isoformat() if profile.created_at else "",
    )


@router.put("/{profile_id}", response_model=ProfileDetailResponse)
async def update_profile(
    profile_id: str,
    request: ProfileCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Update an existing profile."""
    result = await db.execute(
        select(UserProfile).where(
            UserProfile.id == profile_id,
            UserProfile.user_id == current_user.id,
        )
    )
    profile = result.scalar_one_or_none()
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")

    profile.profile_name = request.name
    profile.profile_data = request.profile_data
    await db.flush()

    return ProfileDetailResponse(
        id=str(profile.id),
        name=profile.profile_name,
        profile_data=profile.profile_data or {},
        created_at=profile.created_at.isoformat() if profile.created_at else "",
    )


@router.delete("/{profile_id}")
async def delete_profile(
    profile_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Delete a profile."""
    result = await db.execute(
        select(UserProfile).where(
            UserProfile.id == profile_id,
            UserProfile.user_id == current_user.id,
        )
    )
    profile = result.scalar_one_or_none()
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")

    await db.delete(profile)
    await db.flush()

    return {"message": "Profile deleted successfully"}
