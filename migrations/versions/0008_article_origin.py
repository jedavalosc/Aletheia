"""origin of each article: own reporting or agency (D76)

Revision ID: 0008
Revises: 0007
"""
import sqlalchemy as sa
from alembic import op

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("article", sa.Column("origen_nota", sa.String(10), nullable=True))
    op.add_column("article", sa.Column("agencia", sa.String(40), nullable=True))


def downgrade() -> None:
    op.drop_column("article", "agencia")
    op.drop_column("article", "origen_nota")
