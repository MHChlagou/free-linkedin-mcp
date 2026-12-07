import json
import sqlite3
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

from app.approval import DraftStatus, can_discard, can_edit, can_transition
from app.config import get_settings
from app.post_content import PostVisibility, validate_post_text

INTERRUPTED_PUBLISH_REASON = (
    "Publishing was interrupted by a server stop. Check LinkedIn before retrying."
)

# Columns added after the first release. Existing databases get them on first connection.
_COLUMN_MIGRATIONS = {
    "visibility": "ALTER TABLE post_drafts ADD COLUMN visibility TEXT NOT NULL DEFAULT 'PUBLIC'",
    "attachment": "ALTER TABLE post_drafts ADD COLUMN attachment TEXT",
    "scheduled_at": "ALTER TABLE post_drafts ADD COLUMN scheduled_at TEXT",
    "failure_reason": "ALTER TABLE post_drafts ADD COLUMN failure_reason TEXT",
}


def _ensure_schema(connection: sqlite3.Connection) -> None:
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS post_drafts (
            id TEXT PRIMARY KEY,
            text TEXT NOT NULL,
            status TEXT NOT NULL,
            approved_text TEXT,
            linkedin_post_id TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            visibility TEXT NOT NULL DEFAULT 'PUBLIC',
            attachment TEXT,
            scheduled_at TEXT,
            failure_reason TEXT
        )
        """
    )
    existing_columns = {
        row["name"] for row in connection.execute("PRAGMA table_info(post_drafts)")
    }
    for column, statement in _COLUMN_MIGRATIONS.items():
        if column not in existing_columns:
            connection.execute(statement)


@contextmanager
def _connect() -> Iterator[sqlite3.Connection]:
    path = Path(get_settings().database_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path, timeout=10)
    connection.row_factory = sqlite3.Row
    try:
        connection.execute("PRAGMA busy_timeout = 10000")
        _ensure_schema(connection)
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def check_database() -> None:
    """Raise sqlite3.Error or OSError if the draft database cannot be opened and read."""
    with _connect() as connection:
        connection.execute("SELECT 1 FROM post_drafts LIMIT 1")


def _to_draft(row: sqlite3.Row) -> dict[str, Any]:
    draft = dict(row)
    if draft["attachment"] is not None:
        draft["attachment"] = json.loads(draft["attachment"])
    return draft


def create_draft(
    text: str, visibility: PostVisibility = PostVisibility.PUBLIC
) -> dict[str, Any]:
    validate_post_text(text)
    draft_id = str(uuid4())
    now = datetime.now(UTC).isoformat()
    with _connect() as connection:
        connection.execute(
            """
            INSERT INTO post_drafts
                (id, text, status, visibility, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (draft_id, text, DraftStatus.DRAFT, visibility, now, now),
        )
    return get_draft(draft_id)


def get_draft(draft_id: str) -> dict[str, Any]:
    with _connect() as connection:
        row = connection.execute(
            "SELECT * FROM post_drafts WHERE id = ?",
            (draft_id,),
        ).fetchone()
    if row is None:
        raise ValueError("Unknown draft ID.")
    return _to_draft(row)


def list_drafts(status: DraftStatus | None = None) -> list[dict[str, Any]]:
    with _connect() as connection:
        if status is None:
            rows = connection.execute(
                "SELECT * FROM post_drafts ORDER BY created_at",
            ).fetchall()
        else:
            rows = connection.execute(
                "SELECT * FROM post_drafts WHERE status = ? ORDER BY created_at",
                (status,),
            ).fetchall()
    return [_to_draft(row) for row in rows]


def list_pending_drafts() -> list[dict[str, Any]]:
    return list_drafts(DraftStatus.PENDING_APPROVAL)


def _edit(
    draft_id: str,
    change: Callable[[sqlite3.Row], tuple[str, str, str | None]],
) -> dict[str, Any]:
    """Apply a content change. Any edit returns the draft to DRAFT and clears its approval."""
    now = datetime.now(UTC).isoformat()
    with _connect() as connection:
        # Take the write lock before reading, so two edits cannot overwrite each other.
        connection.execute("BEGIN IMMEDIATE")
        row = connection.execute(
            "SELECT * FROM post_drafts WHERE id = ?",
            (draft_id,),
        ).fetchone()
        if row is None:
            raise ValueError("Unknown draft ID.")
        status = DraftStatus(row["status"])
        if not can_edit(status):
            raise ValueError(f"A {status} draft cannot be edited.")
        text, visibility, attachment = change(row)
        cursor = connection.execute(
            """
            UPDATE post_drafts
            SET text = ?, visibility = ?, attachment = ?, status = ?, approved_text = NULL,
                scheduled_at = NULL, failure_reason = NULL, updated_at = ?
            WHERE id = ? AND status = ?
            """,
            (text, visibility, attachment, DraftStatus.DRAFT, now, draft_id, status),
        )
        if cursor.rowcount != 1:
            raise ValueError("The draft changed while it was being edited. Try again.")
    return get_draft(draft_id)


def update_draft_content(
    draft_id: str,
    *,
    text: str | None = None,
    visibility: PostVisibility | None = None,
) -> dict[str, Any]:
    if text is None and visibility is None:
        raise ValueError("Provide new text, a new visibility, or both.")
    if text is not None:
        validate_post_text(text)
    return _edit(
        draft_id,
        lambda row: (
            row["text"] if text is None else text,
            row["visibility"] if visibility is None else visibility,
            row["attachment"],
        ),
    )


def set_draft_attachment(draft_id: str, attachment: dict[str, Any] | None) -> dict[str, Any]:
    encoded = None if attachment is None else json.dumps(attachment)
    return _edit(draft_id, lambda row: (row["text"], row["visibility"], encoded))


def delete_draft(draft_id: str) -> None:
    with _connect() as connection:
        row = connection.execute(
            "SELECT status FROM post_drafts WHERE id = ?",
            (draft_id,),
        ).fetchone()
        if row is None:
            raise ValueError("Unknown draft ID.")
        status = DraftStatus(row["status"])
        if not can_discard(status):
            raise ValueError(f"A {status} draft cannot be discarded.")
        cursor = connection.execute(
            "DELETE FROM post_drafts WHERE id = ? AND status = ?",
            (draft_id, status),
        )
        if cursor.rowcount != 1:
            raise ValueError("The draft changed while it was being discarded. Try again.")


def fail_interrupted_publishes() -> int:
    """Mark drafts left in publishing by a stopped process as failed. Returns the count."""
    now = datetime.now(UTC).isoformat()
    with _connect() as connection:
        cursor = connection.execute(
            """
            UPDATE post_drafts
            SET status = ?, failure_reason = ?, updated_at = ?
            WHERE status = ?
            """,
            (DraftStatus.FAILED, INTERRUPTED_PUBLISH_REASON, now, DraftStatus.PUBLISHING),
        )
        return cursor.rowcount


def transition(
    draft_id: str,
    expected_status: DraftStatus,
    new_status: DraftStatus,
    *,
    approved_text: str | None = None,
    linkedin_post_id: str | None = None,
    scheduled_at: str | None = None,
    failure_reason: str | None = None,
) -> dict[str, Any]:
    """Move a draft between statuses. The schedule and failure reason are replaced each time."""
    if not can_transition(expected_status, new_status):
        raise ValueError(f"Invalid draft transition from {expected_status} to {new_status}.")
    now = datetime.now(UTC).isoformat()
    with _connect() as connection:
        cursor = connection.execute(
            """
            UPDATE post_drafts
            SET status = ?, approved_text = COALESCE(?, approved_text),
                linkedin_post_id = COALESCE(?, linkedin_post_id),
                scheduled_at = ?, failure_reason = ?, updated_at = ?
            WHERE id = ? AND status = ?
            """,
            (
                new_status,
                approved_text,
                linkedin_post_id,
                scheduled_at,
                failure_reason,
                now,
                draft_id,
                expected_status,
            ),
        )
        if cursor.rowcount != 1:
            current = connection.execute(
                "SELECT status FROM post_drafts WHERE id = ?",
                (draft_id,),
            ).fetchone()
            if current is None:
                raise ValueError("Unknown draft ID.")
            raise ValueError(
                f"Invalid draft transition from {current['status']} to {new_status}."
            )
    return get_draft(draft_id)
