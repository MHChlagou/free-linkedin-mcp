from pathlib import Path
from types import SimpleNamespace

import pytest

from app import draft_store, post_content


@pytest.fixture
def draft_database(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    database = tmp_path / "drafts.sqlite3"
    monkeypatch.setattr(
        draft_store,
        "get_settings",
        lambda: SimpleNamespace(database_path=str(database)),
    )
    return database


@pytest.fixture
def media_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    directory = tmp_path / "media"
    directory.mkdir()
    monkeypatch.setattr(
        post_content,
        "get_settings",
        lambda: SimpleNamespace(media_dir=str(directory)),
    )
    return directory
