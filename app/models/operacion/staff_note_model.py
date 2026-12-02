from sqlalchemy import Column, DateTime, ForeignKey, Integer, Text, UniqueConstraint
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.db.base import Base


class StaffNote(Base):
    """Nota del super administrador. Llega a todos; la vista se registra aparte."""

    __tablename__ = "staff_notes"

    id = Column(Integer, primary_key=True, autoincrement=True)
    body = Column(Text, nullable=False)
    obra_id = Column(
        Integer,
        ForeignKey("obras.id", ondelete="NO ACTION", onupdate="NO ACTION"),
        nullable=True,
        index=True,
    )
    created_by_user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="NO ACTION", onupdate="NO ACTION"),
        nullable=False,
    )
    created_at = Column(DateTime, nullable=False, server_default=func.now())

    obra = relationship("Obra")
    author = relationship("User", foreign_keys=[created_by_user_id])
    targets = relationship(
        "StaffNoteTarget",
        back_populates="note",
        cascade="all, delete-orphan",
    )
    views = relationship(
        "StaffNoteView",
        back_populates="note",
        cascade="all, delete-orphan",
    )


class StaffNoteTarget(Base):
    """Si hay filas, solo estos usuarios pueden marcar la nota como vista."""

    __tablename__ = "staff_note_targets"
    __table_args__ = (
        UniqueConstraint("note_id", "user_id", name="uq_staff_note_targets_note_user"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    note_id = Column(
        Integer,
        ForeignKey("staff_notes.id", ondelete="CASCADE", onupdate="NO ACTION"),
        nullable=False,
        index=True,
    )
    user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="NO ACTION", onupdate="NO ACTION"),
        nullable=False,
    )

    note = relationship("StaffNote", back_populates="targets")
    user = relationship("User")


class StaffNoteView(Base):
    """Quién marcó la nota como vista y a qué hora (Colombia)."""

    __tablename__ = "staff_note_views"
    __table_args__ = (
        UniqueConstraint("note_id", "user_id", name="uq_staff_note_views_note_user"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    note_id = Column(
        Integer,
        ForeignKey("staff_notes.id", ondelete="CASCADE", onupdate="NO ACTION"),
        nullable=False,
        index=True,
    )
    user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="NO ACTION", onupdate="NO ACTION"),
        nullable=False,
    )
    viewed_at = Column(DateTime, nullable=False)

    note = relationship("StaffNote", back_populates="views")
    user = relationship("User")
