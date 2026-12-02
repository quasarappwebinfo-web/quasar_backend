"""Notas del super administrador y registro de vistas.

Revision ID: 028_staff_notes
Revises: 027_chapter_opening_zone
Create Date: 2026-12-02
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "028_staff_notes"
down_revision: Union[str, None] = "027_chapter_opening_zone"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    tables = set(insp.get_table_names())

    if "staff_notes" not in tables:
        op.create_table(
            "staff_notes",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("body", sa.Text(), nullable=False),
            sa.Column("obra_id", sa.Integer(), nullable=True),
            sa.Column("created_by_user_id", sa.Integer(), nullable=False),
            sa.Column(
                "created_at",
                sa.DateTime(),
                server_default=sa.text("CURRENT_TIMESTAMP"),
                nullable=False,
            ),
            sa.ForeignKeyConstraint(
                ["obra_id"],
                ["obras.id"],
                name="fk_staff_notes_obra",
                ondelete="NO ACTION",
                onupdate="NO ACTION",
            ),
            sa.ForeignKeyConstraint(
                ["created_by_user_id"],
                ["users.id"],
                name="fk_staff_notes_author",
                ondelete="NO ACTION",
                onupdate="NO ACTION",
            ),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_staff_notes_obra_id", "staff_notes", ["obra_id"])

    if "staff_note_targets" not in tables:
        op.create_table(
            "staff_note_targets",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("note_id", sa.Integer(), nullable=False),
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.ForeignKeyConstraint(
                ["note_id"],
                ["staff_notes.id"],
                name="fk_staff_note_targets_note",
                ondelete="CASCADE",
                onupdate="NO ACTION",
            ),
            sa.ForeignKeyConstraint(
                ["user_id"],
                ["users.id"],
                name="fk_staff_note_targets_user",
                ondelete="NO ACTION",
                onupdate="NO ACTION",
            ),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint(
                "note_id",
                "user_id",
                name="uq_staff_note_targets_note_user",
            ),
        )
        op.create_index(
            "ix_staff_note_targets_note_id",
            "staff_note_targets",
            ["note_id"],
        )

    if "staff_note_views" not in tables:
        op.create_table(
            "staff_note_views",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("note_id", sa.Integer(), nullable=False),
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("viewed_at", sa.DateTime(), nullable=False),
            sa.ForeignKeyConstraint(
                ["note_id"],
                ["staff_notes.id"],
                name="fk_staff_note_views_note",
                ondelete="CASCADE",
                onupdate="NO ACTION",
            ),
            sa.ForeignKeyConstraint(
                ["user_id"],
                ["users.id"],
                name="fk_staff_note_views_user",
                ondelete="NO ACTION",
                onupdate="NO ACTION",
            ),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint(
                "note_id",
                "user_id",
                name="uq_staff_note_views_note_user",
            ),
        )
        op.create_index(
            "ix_staff_note_views_note_id",
            "staff_note_views",
            ["note_id"],
        )


def downgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    tables = set(insp.get_table_names())
    if "staff_note_views" in tables:
        op.drop_index("ix_staff_note_views_note_id", table_name="staff_note_views")
        op.drop_table("staff_note_views")
    if "staff_note_targets" in tables:
        op.drop_index("ix_staff_note_targets_note_id", table_name="staff_note_targets")
        op.drop_table("staff_note_targets")
    if "staff_notes" in tables:
        op.drop_index("ix_staff_notes_obra_id", table_name="staff_notes")
        op.drop_table("staff_notes")
