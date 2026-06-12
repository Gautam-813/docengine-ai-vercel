"""Add ON DELETE CASCADE to all foreign keys

Revision ID: 002
Revises: 001
Create Date: 2025-06-12

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "002"
down_revision: Union[str, None] = "001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# All foreign key constraints to update with CASCADE
FOREIGN_KEYS = [
    ("documents", "user_id", "users.id"),
    ("document_pages", "document_id", "documents.id"),
    ("edit_operations", "document_id", "documents.id"),
    ("edit_operations", "user_id", "users.id"),
    ("document_versions", "document_id", "documents.id"),
    ("extracted_text", "document_id", "documents.id"),
    ("handwriting_blocks", "document_id", "documents.id"),
    ("ai_requests", "user_id", "users.id"),
    ("ai_requests", "document_id", "documents.id"),
    ("user_profiles", "user_id", "users.id"),
    ("signatures", "user_id", "users.id"),
    ("files", "owner_id", "users.id"),
    ("ai_credits", "user_id", "users.id"),
    ("ads_events", "user_id", "users.id"),
    ("subscriptions", "user_id", "users.id"),
]


def _get_fk_constraint_name(table: str, column: str, conn) -> str:
    """Find the FK constraint name for a given table.column."""
    result = conn.execute(
        sa.text(
            "SELECT conname FROM pg_constraint "
            "WHERE conrelid = :table::regclass "
            "AND contype = 'f' "
            "AND pg_get_constraintdef(oid) LIKE :pattern"
        ),
        {"table": table, "pattern": f"%({column})%"},
    )
    row = result.fetchone()
    return row[0] if row else None


def upgrade() -> None:
    conn = op.get_bind()

    for table, column, ref in FOREIGN_KEYS:
        constraint_name = _get_fk_constraint_name(table, column, conn)
        if constraint_name:
            ref_table, ref_column = ref.split(".")
            # ai_requests.document_id is nullable -> SET NULL instead of CASCADE
            ondelete = "SET NULL" if table == "ai_requests" and column == "document_id" else "CASCADE"
            op.drop_constraint(constraint_name, table, type_="foreignkey")
            op.create_foreign_key(
                constraint_name,
                table,
                ref_table,
                [column],
                [ref_column],
                ondelete=ondelete,
            )


def downgrade() -> None:
    conn = op.get_bind()

    for table, column, ref in FOREIGN_KEYS:
        constraint_name = _get_fk_constraint_name(table, column, conn)
        if constraint_name:
            ref_table, ref_column = ref.split(".")
            op.drop_constraint(constraint_name, table, type_="foreignkey")
            op.create_foreign_key(
                constraint_name,
                table,
                ref_table,
                [column],
                [ref_column],
            )
