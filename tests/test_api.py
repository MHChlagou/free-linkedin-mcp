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


@pytest.fixture(autouse=True)
def temporary_database(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        draft_store,
        "get_settings",
        lambda: SimpleNamespace(database_path=str(tmp_path / "drafts.sqlite3")),
    )


def test_health_endpoint_returns_ok() -> None:
    with TestClient(app) as client:
        response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"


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
