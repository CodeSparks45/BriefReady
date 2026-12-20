"""Parameterized SQLAlchemy repository for briefs and generation history."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional
from uuid import UUID, uuid4

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import BriefGenerationModel, BriefModel
from app.schemas.brief import BriefResponse
from app.services.verifier import compute_source_sha256


class BriefRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def create_brief(
        self,
        source_text: str,
        title: Optional[str] = None,
    ) -> BriefModel:
        """Persist a new brief with server-computed UTF-8 SHA-256."""
        now = datetime.now(timezone.utc)
        brief = BriefModel(
            id=str(uuid4()),
            title=title.strip() if title and title.strip() else None,
            status="draft",
            source_text=source_text,
            source_sha256=compute_source_sha256(source_text),
            latest_response_json=None,
            created_at=now,
            updated_at=now,
        )
        self._session.add(brief)
        self._session.commit()
        self._session.refresh(brief)
        return brief

    def get_brief(self, brief_id: UUID | str) -> Optional[BriefModel]:
        stmt = select(BriefModel).where(BriefModel.id == str(brief_id))
        return self._session.execute(stmt).scalar_one_or_none()

    def list_briefs(self, limit: int = 50, offset: int = 0) -> list[tuple[BriefModel, int]]:
        count_subq = (
            select(
                BriefGenerationModel.brief_id,
                func.count(BriefGenerationModel.id).label("gen_count"),
            )
            .group_by(BriefGenerationModel.brief_id)
            .subquery()
        )
        stmt = (
            select(BriefModel, func.coalesce(count_subq.c.gen_count, 0))
            .outerjoin(count_subq, BriefModel.id == count_subq.c.brief_id)
            .order_by(BriefModel.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return [(row[0], int(row[1])) for row in self._session.execute(stmt).all()]

    def count_generations(self, brief_id: UUID | str) -> int:
        stmt = select(func.count(BriefGenerationModel.id)).where(
            BriefGenerationModel.brief_id == str(brief_id)
        )
        return int(self._session.execute(stmt).scalar_one())

    def record_generation(
        self,
        brief: BriefModel,
        generated: BriefResponse,
        generation_status: str = "completed",
    ) -> BriefGenerationModel:
        """Atomically persist a new generation snapshot and update latest response.

        Never overwrites previous `brief_generations` records or `brief.source_text`.
        """
        snapshot = generated.model_dump(mode="json")
        now = datetime.now(timezone.utc)

        gen = BriefGenerationModel(
            id=str(uuid4()),
            brief_id=brief.id,
            source_sha256=brief.source_sha256,
            provider_name=generated.provider_metadata.provider_name,
            generation_status=generation_status,
            response_snapshot_json=snapshot,
            created_at=now,
        )
        try:
            self._session.add(gen)
            brief.latest_response_json = snapshot
            brief.status = generated.status.value
            brief.updated_at = now
            self._session.commit()
        except Exception:
            self._session.rollback()
            raise

        self._session.refresh(gen)
        return gen

    def list_history(self, brief_id: UUID | str) -> list[BriefGenerationModel]:
        stmt = (
            select(BriefGenerationModel)
            .where(BriefGenerationModel.brief_id == str(brief_id))
            .order_by(BriefGenerationModel.created_at.desc(), BriefGenerationModel.id.desc())
        )
        return list(self._session.execute(stmt).scalars().all())

    def get_generation(
        self, brief_id: UUID | str, generation_id: UUID | str
    ) -> Optional[BriefGenerationModel]:
        stmt = select(BriefGenerationModel).where(
            BriefGenerationModel.brief_id == str(brief_id),
            BriefGenerationModel.id == str(generation_id),
        )
        return self._session.execute(stmt).scalar_one_or_none()
