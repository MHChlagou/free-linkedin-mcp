from types import SimpleNamespace

import pytest

from app import draft_store
from app.approval import DraftStatus


@pytest.fixture(autouse=True)
def temporary_database(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        draft_store,
        "get_settings",
        lambda: SimpleNamespace(database_path=str(tmp_path / "drafts.sqlite3")),
    )


def test_draft_persists_and_requires_approval() -> None:
    draft = draft_store.create_draft("A reviewed LinkedIn post")
    assert draft["status"] == "draft"

    with pytest.raises(ValueError):
        draft_store.transition(draft["id"], DraftStatus.APPROVED, DraftStatus.PUBLISHING)

    pending = draft_store.transition(
        draft["id"], DraftStatus.DRAFT, DraftStatus.PENDING_APPROVAL
    )
    assert pending["status"] == "pending_approval"

    approved = draft_store.transition(
        draft["id"],
        DraftStatus.PENDING_APPROVAL,
        DraftStatus.APPROVED,
        approved_text="A reviewed LinkedIn post",
    )
    assert approved["approved_text"] == approved["text"]

    publishing = draft_store.transition(
        draft["id"], DraftStatus.APPROVED, DraftStatus.PUBLISHING
    )
    assert publishing["status"] == "publishing"


def test_transition_rejects_a_step_the_workflow_does_not_allow() -> None:
    draft = draft_store.create_draft("Unreviewed content")

    with pytest.raises(ValueError, match="Invalid draft transition"):
        draft_store.transition(draft["id"], DraftStatus.DRAFT, DraftStatus.PUBLISHED)

    assert draft_store.get_draft(draft["id"])["status"] == "draft"


def test_pending_drafts_can_be_listed() -> None:
    draft = draft_store.create_draft("Pending content")
    draft_store.transition(draft["id"], DraftStatus.DRAFT, DraftStatus.PENDING_APPROVAL)

    pending = draft_store.list_pending_drafts()
    assert [item["id"] for item in pending] == [draft["id"]]


def test_drafts_can_be_listed_with_and_without_a_status() -> None:
    assert draft_store.list_drafts() == []

    first = draft_store.create_draft("First")
    second = draft_store.create_draft("Second")
    draft_store.transition(second["id"], DraftStatus.DRAFT, DraftStatus.PENDING_APPROVAL)

    assert [item["id"] for item in draft_store.list_drafts()] == [first["id"], second["id"]]
    assert [item["id"] for item in draft_store.list_drafts(DraftStatus.DRAFT)] == [first["id"]]
    assert draft_store.list_drafts(DraftStatus.FAILED) == []


def test_interrupted_publishes_are_marked_failed() -> None:
    interrupted = draft_store.create_draft("Interrupted")
    untouched = draft_store.create_draft("Untouched")
    for expected, new in (
        (DraftStatus.DRAFT, DraftStatus.PENDING_APPROVAL),
        (DraftStatus.PENDING_APPROVAL, DraftStatus.APPROVED),
        (DraftStatus.APPROVED, DraftStatus.PUBLISHING),
    ):
        draft_store.transition(interrupted["id"], expected, new)

    assert draft_store.fail_interrupted_publishes() == 1
    assert draft_store.fail_interrupted_publishes() == 0
    assert draft_store.get_draft(interrupted["id"])["status"] == "failed"
    assert draft_store.get_draft(untouched["id"])["status"] == "draft"
