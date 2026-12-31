"""conversations about a case, not only about an edition (D88)

Revision ID: 0010
Revises: 0009
"""
import sqlalchemy as sa
from alembic import op

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None


def upgrade() -> None:
    for table in ("chat_session", "chat_suggestion"):
        op.add_column(table, sa.Column("case_slug", sa.String(120), nullable=True))
        op.alter_column(table, "edition_id", existing_type=sa.Integer(), nullable=True)
    op.create_check_constraint("ck_chat_session_subject", "chat_session", "(edition_id IS NULL) <> (case_slug IS NULL)")


def downgrade() -> None:
    op.drop_constraint("ck_chat_session_subject", "chat_session")
    op.execute("DELETE FROM chat_message WHERE session_id IN (SELECT id FROM chat_session WHERE edition_id IS NULL)")
    for table in ("chat_session", "chat_suggestion"):
        op.execute(f"DELETE FROM {table} WHERE edition_id IS NULL")
        op.alter_column(table, "edition_id", existing_type=sa.Integer(), nullable=False)
        op.drop_column(table, "case_slug")
