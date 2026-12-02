from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import relationship

from app.db.base import Base


class ObraChecklistItem(Base):
    """Rubro del checklist del arquitecto. El mismo listado aplica a cada obra."""

    __tablename__ = "obra_checklist_items"

    id = Column(Integer, primary_key=True, autoincrement=True)
    code = Column(String(40), nullable=False, unique=True)
    label = Column(String(80), nullable=False)
    name = Column(String(120), nullable=False)
    display_order = Column(Integer, nullable=False, default=0)

    marks = relationship("ObraChecklistMark", back_populates="item")
    notes = relationship("ObraChecklistNote", back_populates="item")


class ObraChecklistMark(Base):
    """Estado del rubro en una obra: pendiente, en curso o listo."""

    __tablename__ = "obra_checklist_marks"
    __table_args__ = (
        UniqueConstraint("obra_id", "item_id", name="uq_obra_checklist_marks_obra_item"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    obra_id = Column(
        Integer,
        ForeignKey("obras.id", ondelete="NO ACTION", onupdate="NO ACTION"),
        nullable=False,
        index=True,
    )
    item_id = Column(
        Integer,
        ForeignKey("obra_checklist_items.id", ondelete="NO ACTION", onupdate="NO ACTION"),
        nullable=False,
    )
    status = Column(String(16), nullable=False, default="pending")
    updated_by_user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="NO ACTION", onupdate="NO ACTION"),
        nullable=False,
    )
    updated_at = Column(DateTime, nullable=False)

    item = relationship("ObraChecklistItem", back_populates="marks")
    updated_by = relationship("User")


class ObraChecklistNote(Base):
    """Qué se hizo al marcar el rubro. Puede haber varias mientras sigue en curso."""

    __tablename__ = "obra_checklist_notes"

    id = Column(Integer, primary_key=True, autoincrement=True)
    obra_id = Column(
        Integer,
        ForeignKey("obras.id", ondelete="NO ACTION", onupdate="NO ACTION"),
        nullable=False,
        index=True,
    )
    item_id = Column(
        Integer,
        ForeignKey("obra_checklist_items.id", ondelete="NO ACTION", onupdate="NO ACTION"),
        nullable=False,
        index=True,
    )
    body = Column(Text, nullable=False)
    status = Column(String(16), nullable=False)
    created_by_user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="NO ACTION", onupdate="NO ACTION"),
        nullable=False,
    )
    created_at = Column(DateTime, nullable=False)

    item = relationship("ObraChecklistItem", back_populates="notes")
    author = relationship("User")
