"""Integration tests for BriefReady Phase 4 FastAPI backend & SQLAlchemy persistence."""

from __future__ import annotations

import hashlib
import pathlib
import sys
from unittest.mock import patch
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError

BACKEND_ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.config import Settings  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.db.models import BriefGenerationModel  # noqa: E402
from app.db.repository import BriefRepository  # noqa: E402
from app.main import create_app  # noqa: E402
from app.schemas.brief import BriefResponse  # noqa: E402
from app.services.brief_generator import generate_initial_brief  # noqa: E402

BAKERY_REQUEST = (
    "Need a modern website for my bakery. Keep it simple. "
    "It should have a menu and an order page. Budget around 30k. "
    "Need it ASAP. I will send the logo later."
)


@pytest.fixture()
def app_and_client(tmp_path: pathlib.Path):
    db_path = tmp_path / "test_briefready.db"
    db_url = f"sqlite:///{db_path.as_posix()}"
    settings = Settings(
        database_url=db_url,
        cors_origins=["http://localhost:3000"],
        max_source_chars=10000,
        environment="test",
    )
    app = create_app(settings)
    Base.metadata.create_all(bind=app.state.engine)
    with TestClient(app) as client:
        yield app, client


class TestHealthAndCreation:
    def test_health_endpoint_ok(self, app_and_client) -> None:
        _, client = app_and_client
        resp = client.get("/api/health")
        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "ok"
        assert body["database"] == "ok"
        assert body["engine"] == "rules-engine"

    def test_create_brief_preserves_exact_source_and_computes_sha256(
        self, app_and_client
    ) -> None:
        _, client = app_and_client
        source = "🎂 Need a bakery website.\r\nBudget ₹30,000.  "
        expected_hash = hashlib.sha256(source.encode("utf-8")).hexdigest()

        resp = client.post(
            "/api/briefs",
            json={"source_text": source, "title": "Bakery Site"},
        )
        assert resp.status_code == 201
        data = resp.json()
        assert data["source_text"] == source
        assert data["source_sha256"] == expected_hash
        assert data["title"] == "Bakery Site"
        assert data["latest_brief"] is None
        assert data["generation_count"] == 0

    def test_client_cannot_supply_authoritative_hash(self, app_and_client) -> None:
        _, client = app_and_client
        resp = client.post(
            "/api/briefs",
            json={
                "source_text": "Need a bakery website.",
                "source_sha256": "0" * 64,
            },
        )
        assert resp.status_code == 422
        assert resp.json()["error"]["code"] == "VALIDATION_ERROR"

    @pytest.mark.parametrize("bad_text", ["", "   ", "\r\n\t"])
    def test_empty_and_whitespace_input_rejected(
        self, app_and_client, bad_text: str
    ) -> None:
        _, client = app_and_client
        resp = client.post("/api/briefs", json={"source_text": bad_text})
        assert resp.status_code == 422

    def test_oversized_input_rejected(self, app_and_client) -> None:
        _, client = app_and_client
        resp = client.post("/api/briefs", json={"source_text": "a" * 10001})
        assert resp.status_code == 422

    def test_oversized_against_lower_env_limit_returns_413(
        self, tmp_path: pathlib.Path
    ) -> None:
        db_url = f"sqlite:///{(tmp_path / 'limit.db').as_posix()}"
        app = create_app(
            Settings(database_url=db_url, max_source_chars=50, environment="test")
        )
        Base.metadata.create_all(bind=app.state.engine)
        with TestClient(app) as client:
            resp = client.post("/api/briefs", json={"source_text": "a" * 60})
            assert resp.status_code == 413
            assert resp.json()["error"]["code"] == "SOURCE_TOO_LARGE"

    def test_malformed_json_returns_safe_422(self, app_and_client) -> None:
        _, client = app_and_client
        resp = client.post(
            "/api/briefs",
            content="{not valid json",
            headers={"Content-Type": "application/json"},
        )
        assert resp.status_code == 422
        body = resp.json()
        assert body["error"]["code"] == "VALIDATION_ERROR"
        assert "Traceback" not in resp.text

    def test_database_error_returns_safe_500_without_leaking_details(
        self, app_and_client
    ) -> None:
        from sqlalchemy.exc import OperationalError

        _, client = app_and_client
        created = client.post(
            "/api/briefs",
            json={"source_text": "SUPER_SECRET_CLIENT_TEXT bakery website."},
        )
        brief_id = created.json()["id"]

        with patch.object(
            BriefRepository,
            "record_generation",
            side_effect=OperationalError("SELECT secret_table", {}, Exception("db down")),
        ):
            # TestClient raises server exceptions unless raise_server_exceptions=False
            with TestClient(client.app, raise_server_exceptions=False) as safe_client:
                resp = safe_client.post(f"/api/briefs/{brief_id}/generate")
                assert resp.status_code == 500
                body = resp.json()
                assert body["error"]["code"] == "DATABASE_ERROR"
                assert "secret_table" not in resp.text
                assert "SUPER_SECRET_CLIENT_TEXT" not in resp.text
                assert "Traceback" not in resp.text


class TestRetrievalGenerationAndHistory:
    def test_full_lifecycle_and_multiple_generations_preserved(
        self, app_and_client
    ) -> None:
        _, client = app_and_client

        # Create
        created = client.post(
            "/api/briefs",
            json={"source_text": BAKERY_REQUEST, "title": "Bakery Brief"},
        )
        assert created.status_code == 201
        brief_id = created.json()["id"]
        expected_hash = hashlib.sha256(BAKERY_REQUEST.encode("utf-8")).hexdigest()

        # Generate twice
        g1 = client.post(f"/api/briefs/{brief_id}/generate")
        assert g1.status_code == 200
        parsed_1 = BriefResponse.model_validate(g1.json())
        assert parsed_1.source_text == BAKERY_REQUEST
        assert parsed_1.source_sha256 == expected_hash
        assert parsed_1.provider_metadata.provider_name == "rules-engine"

        g2 = client.post(f"/api/briefs/{brief_id}/generate")
        assert g2.status_code == 200
        BriefResponse.model_validate(g2.json())

        # Retrieve brief shows latest snapshot and count == 2
        fetched = client.get(f"/api/briefs/{brief_id}")
        assert fetched.status_code == 200
        detail = fetched.json()
        assert detail["generation_count"] == 2
        assert detail["latest_brief"] is not None
        assert detail["source_text"] == BAKERY_REQUEST

        # List briefs includes it
        listing = client.get("/api/briefs")
        assert listing.status_code == 200
        items = listing.json()
        assert len(items) == 1
        assert items[0]["id"] == brief_id
        assert items[0]["generation_count"] == 2

        # History contains both distinct generation records
        history = client.get(f"/api/briefs/{brief_id}/history")
        assert history.status_code == 200
        hist_items = history.json()
        assert len(hist_items) == 2
        assert hist_items[0]["id"] != hist_items[1]["id"]

        # Each individual history entry returns a valid frozen BriefResponse snapshot
        for item in hist_items:
            one = client.get(f"/api/briefs/{brief_id}/history/{item['id']}")
            assert one.status_code == 200
            body = one.json()
            assert body["brief_id"] == brief_id
            assert body["source_sha256"] == expected_hash
            BriefResponse.model_validate(body["brief_response"])

    def test_no_cross_brief_history_leakage(self, app_and_client) -> None:
        _, client = app_and_client
        b1 = client.post("/api/briefs", json={"source_text": "Need a bakery site."}).json()["id"]
        b2 = client.post("/api/briefs", json={"source_text": "Need a clinic site."}).json()["id"]

        client.post(f"/api/briefs/{b1}/generate")
        gen1_id = client.get(f"/api/briefs/{b1}/history").json()[0]["id"]

        # Accessing b1's generation through b2 must 404
        leak = client.get(f"/api/briefs/{b2}/history/{gen1_id}")
        assert leak.status_code == 404
        assert leak.json()["error"]["code"] == "GENERATION_NOT_FOUND"

    def test_unknown_ids_and_invalid_uuids(self, app_and_client) -> None:
        _, client = app_and_client
        missing = str(uuid4())
        assert client.get(f"/api/briefs/{missing}").status_code == 404
        assert client.post(f"/api/briefs/{missing}/generate").status_code == 404
        assert client.get(f"/api/briefs/{missing}/history").status_code == 404
        assert client.get(f"/api/briefs/{missing}/history/{uuid4()}").status_code == 404
        assert client.get("/api/briefs/not-a-uuid").status_code == 422


class TestDatabaseIntegrityAndMigrations:
    def test_transaction_rollback_leaves_no_partial_generation(
        self, app_and_client
    ) -> None:
        app, _ = app_and_client
        session = app.state.session_factory()
        try:
            repo = BriefRepository(session)
            brief = repo.create_brief("Need a simple website.")
            generated = generate_initial_brief(brief.source_text)

            with patch.object(session, "commit", side_effect=RuntimeError("boom")):
                with pytest.raises(RuntimeError, match="boom"):
                    repo.record_generation(brief=brief, generated=generated)

            assert repo.count_generations(brief.id) == 0
            refreshed = repo.get_brief(brief.id)
            assert refreshed is not None
            assert refreshed.latest_response_json is None
        finally:
            session.close()

    def test_sqlite_foreign_key_constraint_enforced(self, app_and_client) -> None:
        app, _ = app_and_client
        session = app.state.session_factory()
        try:
            orphan = BriefGenerationModel(
                id=str(uuid4()),
                brief_id=str(uuid4()),
                source_sha256="a" * 64,
                provider_name="rules-engine",
                generation_status="completed",
                response_snapshot_json={},
            )
            session.add(orphan)
            with pytest.raises(IntegrityError):
                session.commit()
            session.rollback()
        finally:
            session.close()

    def test_alembic_upgrade_downgrade_upgrade_on_empty_db(
        self, tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        db_path = tmp_path / "alembic_test.db"
        db_url = f"sqlite:///{db_path.as_posix()}"
        monkeypatch.setenv("DATABASE_URL", db_url)

        alembic_ini = BACKEND_ROOT / "alembic.ini"
        cfg = Config(str(alembic_ini))
        cfg.set_main_option("script_location", str(BACKEND_ROOT / "alembic"))
        cfg.set_main_option("sqlalchemy.url", db_url)

        command.upgrade(cfg, "head")
        from sqlalchemy import create_engine

        eng = create_engine(db_url)
        tables = set(inspect(eng).get_table_names())
        assert "briefs" in tables
        assert "brief_generations" in tables
        eng.dispose()

        command.downgrade(cfg, "base")
        eng2 = create_engine(db_url)
        tables_after_down = set(inspect(eng2).get_table_names())
        assert "briefs" not in tables_after_down
        assert "brief_generations" not in tables_after_down
        eng2.dispose()

        command.upgrade(cfg, "head")
        eng3 = create_engine(db_url)
        tables_after_reup = set(inspect(eng3).get_table_names())
        assert "briefs" in tables_after_reup
        assert "brief_generations" in tables_after_reup
        eng3.dispose()
