from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Any

from app.core.database import get_db
from app.core.auth import get_current_user
from app.models.user import User
from app.models.edit_operation import EditOperation
from app.schemas.common import OperationRequest, OperationResponse

router = APIRouter()


@router.post("/operation", response_model=OperationResponse)
async def save_operation(
    request: OperationRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    operation = EditOperation(
        document_id=request.document_id,
        user_id=current_user.id,
        operation_type=request.type,
        operation_data=request.data,
    )
    db.add(operation)
    return OperationResponse()


@router.get("/history/{document_id}")
async def get_edit_history(
    document_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(EditOperation)
        .where(
            EditOperation.document_id == document_id,
            EditOperation.user_id == current_user.id,
        )
        .order_by(EditOperation.created_at.desc())
        .limit(100)
    )
    operations = result.scalars().all()
    return [
        {
            "id": str(op.id),
            "type": op.operation_type,
            "page": op.page_number,
            "data": op.operation_data,
            "created_at": op.created_at.isoformat(),
        }
        for op in operations
    ]


@router.post("/undo", response_model=OperationResponse)
async def undo_operation():
    # Undo logic - would require tracking current state
    return OperationResponse()
