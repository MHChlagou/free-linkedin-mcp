import sqlite3
import tomllib
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app import draft_store, main
from app.approval import DraftStatus
from app.main import app
from app.token_store import TokenStoreError

pytestmark = pytest.mark.usefixtures("draft_database", "linkedin_not_connected")


@pytest.fixture
def linkedin_not_connected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(main, "connection_status", lambda: {"status": "not_connected"})


def test_health_endpoint_returns_ok() -> None:
    with TestClient(app) as client:
        response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "environment": main.settings.app_env,
        "database": "ok",
        "linkedin": "not_connected",
    }


def test_health_reports_the_linkedin_connection(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(main, "connection_status", lambda: {"status": "expired"})

    response = TestClient(app).get("/health")

    assert response.status_code == 200
    assert response.json()["linkedin"] == "expired"


def test_health_stays_ok_when_the_credentials_cannot_be_read(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def unreadable() -> dict:
        raise TokenStoreError("Stored LinkedIn credentials cannot be decrypted.")

    monkeypatch.setattr(main, "connection_status", unreadable)

    response = TestClient(app).get("/health")

    assert response.status_code == 200
    assert response.json()["linkedin"] == "unreadable_credentials"


def test_health_is_unavailable_when_the_database_cannot_be_read(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def unreadable() -> None:
        raise sqlite3.OperationalError("unable to open database file")

    monkeypatch.setattr(main, "check_database", unreadable)

    response = TestClient(app).get("/health")

    assert response.status_code == 503
    assert response.json()["status"] == "unavailable"
    assert response.json()["database"] == "unavailable"


def test_app_reports_the_package_version() -> None:
    pyproject = Path(__file__).parent.parent / "pyproject.toml"
    declared_version = tomllib.loads(pyproject.read_text(encoding="utf-8"))["project"]["version"]

    assert app.version == declared_version


async def test_startup_marks_interrupted_publishes_as_failed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # The FastMCP session manager can only run once per process, so it is replaced here.
    @asynccontextmanager
    async def mcp_lifespan(fastapi_app: object) -> AsyncIterator[None]:
        yield

    monkeypatch.setattr(main, "mcp_app", SimpleNamespace(lifespan=mcp_lifespan))
    draft = draft_store.create_draft("Interrupted")
    for expected, new in (
        (DraftStatus.DRAFT, DraftStatus.PENDING_APPROVAL),
        (DraftStatus.PENDING_APPROVAL, DraftStatus.APPROVED),
        (DraftStatus.APPROVED, DraftStatus.PUBLISHING),
    ):
        draft_store.transition(draft["id"], expected, new)

    async with main.lifespan(app):
        pass

    assert draft_store.get_draft(draft["id"])["status"] == "failed"
