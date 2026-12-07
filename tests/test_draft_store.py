import sqlite3
from pathlib import Path

import pytest

from app import draft_store
from app.approval import DraftStatus
from app.post_content import PostVisibility

pytestmark = pytest.mark.usefixtures("draft_database")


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


def test_database_check_passes_on_a_new_database_and_fails_on_an_unreadable_one(
    draft_database: Path,
) -> None:
    draft_store.check_database()

    draft_database.write_bytes(b"this is not a SQLite database file, just some bytes")

    with pytest.raises(sqlite3.DatabaseError):
        draft_store.check_database()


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


def _approve(draft_id: str, text: str) -> None:
    draft_store.transition(draft_id, DraftStatus.DRAFT, DraftStatus.PENDING_APPROVAL)
    draft_store.transition(
        draft_id, DraftStatus.PENDING_APPROVAL, DraftStatus.APPROVED, approved_text=text
    )


def test_interrupted_publish_records_why_it_failed() -> None:
    draft = draft_store.create_draft("Interrupted")
    _approve(draft["id"], "Interrupted")
    draft_store.transition(draft["id"], DraftStatus.APPROVED, DraftStatus.PUBLISHING)

    draft_store.fail_interrupted_publishes()

    failed = draft_store.get_draft(draft["id"])
    assert failed["failure_reason"] == draft_store.INTERRUPTED_PUBLISH_REASON

    retried = draft_store.transition(draft["id"], DraftStatus.FAILED, DraftStatus.APPROVED)
    assert retried["failure_reason"] is None


def test_new_draft_defaults_to_public_without_attachment() -> None:
    draft = draft_store.create_draft("Hello")

    assert draft["visibility"] == "PUBLIC"
    assert draft["attachment"] is None
    assert draft["scheduled_at"] is None
    assert draft["failure_reason"] is None


def test_draft_text_is_validated_on_create_and_update() -> None:
    with pytest.raises(ValueError, match="empty"):
        draft_store.create_draft("  ")
    with pytest.raises(ValueError, match="at most 3000"):
        draft_store.create_draft("x" * 3001)

    draft = draft_store.create_draft("Valid")
    with pytest.raises(ValueError, match="empty"):
        draft_store.update_draft_content(draft["id"], text="")
    with pytest.raises(ValueError, match="Provide new text"):
        draft_store.update_draft_content(draft["id"])
    assert draft_store.get_draft(draft["id"])["text"] == "Valid"


def test_editing_an_approved_draft_clears_the_approval() -> None:
    draft = draft_store.create_draft("First version")
    _approve(draft["id"], "First version")
    draft_store.transition(
        draft["id"],
        DraftStatus.APPROVED,
        DraftStatus.SCHEDULED,
        scheduled_at="2099-01-01T00:00:00+00:00",
    )

    edited = draft_store.update_draft_content(draft["id"], text="Second version")

    assert edited["status"] == "draft"
    assert edited["text"] == "Second version"
    assert edited["approved_text"] is None
    assert edited["scheduled_at"] is None
    assert edited["visibility"] == "PUBLIC"


def test_visibility_can_change_without_touching_the_text() -> None:
    draft = draft_store.create_draft("Same text", PostVisibility.PUBLIC)

    edited = draft_store.update_draft_content(
        draft["id"], visibility=PostVisibility.CONNECTIONS
    )

    assert edited["text"] == "Same text"
    assert edited["visibility"] == "CONNECTIONS"


def test_attachment_round_trips_and_resets_the_approval() -> None:
    draft = draft_store.create_draft("With a link")
    _approve(draft["id"], "With a link")
    link = {"kind": "link", "url": "https://example.com", "title": "T", "description": ""}

    attached = draft_store.set_draft_attachment(draft["id"], link)
    assert attached["attachment"] == link
    assert attached["status"] == "draft"
    assert attached["approved_text"] is None

    assert draft_store.set_draft_attachment(draft["id"], None)["attachment"] is None


def test_published_draft_cannot_be_edited_or_discarded() -> None:
    draft = draft_store.create_draft("Sent")
    _approve(draft["id"], "Sent")
    draft_store.transition(draft["id"], DraftStatus.APPROVED, DraftStatus.PUBLISHING)

    with pytest.raises(ValueError, match="publishing draft cannot be edited"):
        draft_store.update_draft_content(draft["id"], text="Changed")
    with pytest.raises(ValueError, match="publishing draft cannot be discarded"):
        draft_store.delete_draft(draft["id"])

    draft_store.transition(draft["id"], DraftStatus.PUBLISHING, DraftStatus.PUBLISHED)
    with pytest.raises(ValueError, match="published draft cannot be edited"):
        draft_store.set_draft_attachment(draft["id"], None)
    with pytest.raises(ValueError, match="published draft cannot be discarded"):
        draft_store.delete_draft(draft["id"])


def test_discarded_draft_is_gone() -> None:
    draft = draft_store.create_draft("Throwaway")

    draft_store.delete_draft(draft["id"])

    assert draft_store.list_drafts() == []
    with pytest.raises(ValueError, match="Unknown draft ID"):
        draft_store.delete_draft(draft["id"])
    with pytest.raises(ValueError, match="Unknown draft ID"):
        draft_store.update_draft_content(draft["id"], text="Too late")


def test_database_from_an_earlier_release_gains_the_new_columns(
    draft_database: Path,
) -> None:
    connection = sqlite3.connect(draft_database)
    connection.execute(
        """
        CREATE TABLE post_drafts (
            id TEXT PRIMARY KEY,
            text TEXT NOT NULL,
            status TEXT NOT NULL,
            approved_text TEXT,
            linkedin_post_id TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
        """
    )
    connection.execute(
        "INSERT INTO post_drafts VALUES (?, ?, ?, ?, ?, ?, ?)",
        ("old-id", "Old draft", "approved", "Old draft", None, "2026-01-01", "2026-01-01"),
    )
    connection.commit()
    connection.close()

    old_draft = draft_store.get_draft("old-id")

    assert old_draft["status"] == "approved"
    assert old_draft["visibility"] == "PUBLIC"
    assert old_draft["attachment"] is None
    assert draft_store.create_draft("New draft")["visibility"] == "PUBLIC"


def test_edit_takes_the_write_lock_before_reading(monkeypatch: pytest.MonkeyPatch) -> None:
    draft = draft_store.create_draft("Original")
    statements: list[str] = []
    real_connect = sqlite3.connect

    def tracing_connect(*args, **kwargs) -> sqlite3.Connection:
        connection = real_connect(*args, **kwargs)
        connection.set_trace_callback(statements.append)
        return connection

    monkeypatch.setattr(draft_store.sqlite3, "connect", tracing_connect)
    draft_store.update_draft_content(draft["id"], text="Changed")

    lock = statements.index("BEGIN IMMEDIATE")
    read = next(i for i, sql in enumerate(statements) if sql.startswith("SELECT * FROM"))
    assert lock < read
