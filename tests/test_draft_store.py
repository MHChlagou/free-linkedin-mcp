from types import SimpleNamespace

import pytest

from app import draft_store


def test_draft_persists_and_requires_approval(
    tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    database = tmp_path / "drafts.sqlite3"
    monkeypatch.setattr(
        draft_store,
        "get_settings",
        lambda: SimpleNamespace(database_path=str(database)),
    )

    draft = draft_store.create_draft("A reviewed LinkedIn post")
    assert draft["status"] == "draft"

    with pytest.raises(ValueError):
        draft_store.transition(draft["id"], "approved", "publishing")

    pending = draft_store.transition(draft["id"], "draft", "pending_approval")
    assert pending["status"] == "pending_approval"

    approved = draft_store.transition(
        draft["id"],
        "pending_approval",
        "approved",
        approved_text="A reviewed LinkedIn post",
    )
    assert approved["approved_text"] == approved["text"]

    publishing = draft_store.transition(draft["id"], "approved", "publishing")
    assert publishing["status"] == "publishing"


def test_pending_drafts_can_be_listed(
    tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        draft_store,
        "get_settings",
        lambda: SimpleNamespace(database_path=str(tmp_path / "drafts.sqlite3")),
    )

    draft = draft_store.create_draft("Pending content")
    draft_store.transition(draft["id"], "draft", "pending_approval")

    pending = draft_store.list_pending_drafts()
    assert [item["id"] for item in pending] == [draft["id"]]
