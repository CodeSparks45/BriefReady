"""Minimal Phase 4 ORM models: Brief and BriefGeneration history.

Intentionally excludes future scope-change tables (`source_messages`,
`requirement_changes`, approval workflows, etc.).
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional
from uuid import uuid4

from sqlalchemy import DateTime, ForeignKey, Index, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class BriefModel(Base):
    __tablename__ = "briefs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    title: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="draft")
    source_text: Mapped[str] = mapped_column(Text, nullable=False)
    source_sha256: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    latest_response_json: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now, onupdate=_utc_now
    )

    generations: Mapped[list["BriefGenerationModel"]] = relationship(
        "BriefGenerationModel",
        back_populates="brief",
        cascade="all, delete-orphan",
        order_by="BriefGenerationModel.created_at.desc()",
    )


class BriefGenerationModel(Base):
    __tablename__ = "brief_generations"
    __table_args__ = (
        Index("ix_brief_generations_brief_created", "brief_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    brief_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("briefs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    source_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    provider_name: Mapped[str] = mapped_column(String(64), nullable=False)
    generation_status: Mapped[str] = mapped_column(String(32), nullable=False, default="completed")
    response_snapshot_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )

    brief: Mapped[BriefModel] = relationship("BriefModel", back_populates="generations")
