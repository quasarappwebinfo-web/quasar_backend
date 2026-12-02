"""Checklist de rubros por obra.

Revision ID: 029_obra_checklist
Revises: 028_staff_notes
Create Date: 2026-12-02
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "029_obra_checklist"
down_revision: Union[str, None] = "028_staff_notes"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

ITEMS = (
    ("ARQ", "ARQ", "Arquitectura", 1),
    ("EST", "EST", "Estructura", 2),
    ("ELEC", "ELEC", "Eléctrico", 3),
    ("HS", "HS", "Hidrosanitario", 4),
    ("DOCUMENTACION", "DOCUMENTACION", "Documentación", 5),
    ("LICENCIA", "LICENCIA", "Licencia", 6),
    ("EST_SUELOS", "EST SUELOS", "Estudio de suelos", 7),
    ("RENDERS", "RENDERS", "Renders", 8),
    ("PROGRAMACION", "PROGRAMACION Y PRESUPUESTO", "Programación y presupuesto", 9),
    ("PLANOS_RECORD", "PLANOS RECORD", "Planos récord", 10),
)


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    tables = set(insp.get_table_names())

    if "obra_checklist_items" not in tables:
        op.create_table(
            "obra_checklist_items",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("code", sa.String(length=40), nullable=False),
            sa.Column("label", sa.String(length=80), nullable=False),
            sa.Column("name", sa.String(length=120), nullable=False),
            sa.Column("display_order", sa.Integer(), nullable=False),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("code", name="uq_obra_checklist_items_code"),
        )

    if "obra_checklist_marks" not in tables:
        op.create_table(
            "obra_checklist_marks",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("obra_id", sa.Integer(), nullable=False),
            sa.Column("item_id", sa.Integer(), nullable=False),
            sa.Column("status", sa.String(length=16), nullable=False),
            sa.Column("updated_by_user_id", sa.Integer(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
            sa.ForeignKeyConstraint(
                ["obra_id"],
                ["obras.id"],
                name="fk_obra_checklist_marks_obra",
                ondelete="NO ACTION",
            ),
            sa.ForeignKeyConstraint(
                ["item_id"],
                ["obra_checklist_items.id"],
                name="fk_obra_checklist_marks_item",
                ondelete="NO ACTION",
            ),
            sa.ForeignKeyConstraint(
                ["updated_by_user_id"],
                ["users.id"],
                name="fk_obra_checklist_marks_user",
                ondelete="NO ACTION",
            ),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint(
                "obra_id",
                "item_id",
                name="uq_obra_checklist_marks_obra_item",
            ),
        )
        op.create_index(
            "ix_obra_checklist_marks_obra_id",
            "obra_checklist_marks",
            ["obra_id"],
        )

    if "obra_checklist_notes" not in tables:
        op.create_table(
            "obra_checklist_notes",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("obra_id", sa.Integer(), nullable=False),
            sa.Column("item_id", sa.Integer(), nullable=False),
            sa.Column("body", sa.Text(), nullable=False),
            sa.Column("status", sa.String(length=16), nullable=False),
            sa.Column("created_by_user_id", sa.Integer(), nullable=False),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.ForeignKeyConstraint(
                ["obra_id"],
                ["obras.id"],
                name="fk_obra_checklist_notes_obra",
                ondelete="NO ACTION",
            ),
            sa.ForeignKeyConstraint(
                ["item_id"],
                ["obra_checklist_items.id"],
                name="fk_obra_checklist_notes_item",
                ondelete="NO ACTION",
            ),
            sa.ForeignKeyConstraint(
                ["created_by_user_id"],
                ["users.id"],
                name="fk_obra_checklist_notes_user",
                ondelete="NO ACTION",
            ),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index(
            "ix_obra_checklist_notes_obra_id",
            "obra_checklist_notes",
            ["obra_id"],
        )
        op.create_index(
            "ix_obra_checklist_notes_item_id",
            "obra_checklist_notes",
            ["item_id"],
        )

    items = sa.table(
        "obra_checklist_items",
        sa.column("code", sa.String),
        sa.column("label", sa.String),
        sa.column("name", sa.String),
        sa.column("display_order", sa.Integer),
    )
    existing = {
        row[0]
        for row in bind.execute(sa.text("SELECT code FROM obra_checklist_items")).fetchall()
    }
    missing = [item for item in ITEMS if item[0] not in existing]
    if missing:
        op.bulk_insert(
            items,
            [
                {"code": code, "label": label, "name": name, "display_order": order}
                for code, label, name, order in missing
            ],
        )


def downgrade() -> None:
    op.drop_index("ix_obra_checklist_notes_item_id", table_name="obra_checklist_notes")
    op.drop_index("ix_obra_checklist_notes_obra_id", table_name="obra_checklist_notes")
    op.drop_table("obra_checklist_notes")
    op.drop_index("ix_obra_checklist_marks_obra_id", table_name="obra_checklist_marks")
    op.drop_table("obra_checklist_marks")
    op.drop_table("obra_checklist_items")
