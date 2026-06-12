import uuid
from datetime import datetime
from datetime import datetime, date
from sqlalchemy import Column, Integer, DateTime, ForeignKey, Date
from sqlalchemy.dialects.postgresql import UUID
from app.models.base import Base


def _next_reset_date():
    """Default reset date: first day of next month."""
    today = date.today()
    if today.month == 12:
        return date(today.year + 1, 1, 1)
    return date(today.year, today.month + 1, 1)


class AICredit(Base):
    __tablename__ = "ai_credits"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    monthly_limit = Column(Integer, default=100, nullable=False)
    used_credits = Column(Integer, default=0, nullable=False)
    reset_date = Column(Date, default=_next_reset_date, nullable=False)
