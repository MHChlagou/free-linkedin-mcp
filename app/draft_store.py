import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

from app.config import get_settings


@contextmanager
def _connect() -> Iterator[sqlite3.Connection]:
    path = Path(get_settings().database_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path, timeout=10)
    connection.row_factory = sqlite3.Row
    try:
        connection.execute("PRAGMA busy_timeout = 10000")
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS post_drafts (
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
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def create_draft(text: str) -> dict[str, Any]:
    if not text.strip():
        raise ValueError("A post draft cannot be empty.")
    draft_id = str(uuid4())
    now = datetime.now(UTC).isoformat()
    with _connect() as connection:
        connection.execute(
            """
            INSERT INTO post_drafts
                (id, text, status, created_at, updated_at)
            VALUES (?, ?, 'draft', ?, ?)
            """,
            (draft_id, text, now, now),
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
    return dict(row)


def list_pending_drafts() -> list[dict[str, Any]]:
    with _connect() as connection:
        rows = connection.execute(
            "SELECT * FROM post_drafts WHERE status = 'pending_approval' ORDER BY created_at",
        ).fetchall()
    return [dict(row) for row in rows]


def transition(
    draft_id: str,
    expected_status: str,
    new_status: str,
    *,
    approved_text: str | None = None,
    linkedin_post_id: str | None = None,
) -> dict[str, Any]:
    now = datetime.now(UTC).isoformat()
    with _connect() as connection:
        cursor = connection.execute(
            """
            UPDATE post_drafts
            SET status = ?, approved_text = COALESCE(?, approved_text),
                linkedin_post_id = COALESCE(?, linkedin_post_id), updated_at = ?
            WHERE id = ? AND status = ?
            """,
            (new_status, approved_text, linkedin_post_id, now, draft_id, expected_status),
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
