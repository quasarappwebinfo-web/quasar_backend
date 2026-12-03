"""El hash del código de recuperación pasa a bcrypt y no cabe en 64 caracteres.

Revision ID: 030_password_reset_hash
Revises: 029_obra_checklist
Create Date: 2026-12-03
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "030_password_reset_hash"
down_revision: Union[str, None] = "029_obra_checklist"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.alter_column(
        "password_reset_codes",
        "code_hash",
        existing_type=sa.String(length=64),
        type_=sa.String(length=255),
        existing_nullable=False,
    )


def downgrade() -> None:
    op.alter_column(
        "password_reset_codes",
        "code_hash",
        existing_type=sa.String(length=255),
        type_=sa.String(length=64),
        existing_nullable=False,
    )
