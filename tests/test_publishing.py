import asyncio
import logging
from datetime import UTC, datetime, timedelta

import pytest

from app import draft_store, publishing
from app.approval import DraftStatus
from app.linkedin_client import LinkedInError

pytestmark = pytest.mark.usefixtures("draft_database")

NOW = datetime(2027, 1, 15, 12, 0, tzinfo=UTC)


def _scheduled_draft_id(scheduled_at: datetime, text: str = "Scheduled post") -> str:
    draft = draft_store.create_draft(text)
    draft_store.transition(draft["id"], DraftStatus.DRAFT, DraftStatus.PENDING_APPROVAL)
    draft_store.transition(
        draft["id"], DraftStatus.PENDING_APPROVAL, DraftStatus.APPROVED, approved_text=text
    )
    draft_store.transition(
        draft["id"],
        DraftStatus.APPROVED,
        DraftStatus.SCHEDULED,
        scheduled_at=scheduled_at.isoformat(),
    )
    return draft["id"]


@pytest.fixture
def published_texts(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    texts: list[str] = []

    async def accepted_publish(
        text: str, visibility: str, attachment: dict | None
    ) -> dict[str, str]:
        texts.append(text)
        return {"status": "published", "linkedin_post_id": f"urn:li:share:{len(texts)}"}

    monkeypatch.setattr(publishing, "publish_post", accepted_publish)
    return texts


def test_schedule_time_is_converted_to_utc() -> None:
    parsed = publishing.parse_schedule_time("2027-01-15T14:30:00+01:00", NOW)

    assert parsed == datetime(2027, 1, 15, 13, 30, tzinfo=UTC)
    assert publishing.parse_schedule_time("2027-01-15T13:30:00Z", NOW) == parsed


def test_schedule_time_must_be_valid_aware_and_in_the_future() -> None:
    with pytest.raises(ValueError, match="ISO 8601"):
        publishing.parse_schedule_time("tomorrow morning", NOW)
    with pytest.raises(ValueError, match="UTC offset"):
        publishing.parse_schedule_time("2027-01-15T14:30:00", NOW)
    with pytest.raises(ValueError, match="future"):
        publishing.parse_schedule_time("2027-01-15T12:00:00+00:00", NOW)


async def test_due_draft_is_published_and_later_ones_wait(published_texts: list[str]) -> None:
    due_id = _scheduled_draft_id(NOW - timedelta(minutes=1), "Due")
    later_id = _scheduled_draft_id(NOW + timedelta(hours=1), "Later")

    await publishing.publish_due_drafts(NOW)

    assert published_texts == ["Due"]
    due = draft_store.get_draft(due_id)
    assert due["status"] == "published"
    assert due["linkedin_post_id"] == "urn:li:share:1"
    assert draft_store.get_draft(later_id)["status"] == "scheduled"


async def test_nothing_happens_without_scheduled_drafts(published_texts: list[str]) -> None:
    draft_store.create_draft("Not scheduled")

    await publishing.publish_due_drafts(NOW)

    assert published_texts == []


async def test_long_overdue_draft_is_failed_instead_of_published_late(
    published_texts: list[str],
) -> None:
    missed_id = _scheduled_draft_id(NOW - publishing.SCHEDULE_GRACE - timedelta(seconds=1))

    await publishing.publish_due_drafts(NOW)

    missed = draft_store.get_draft(missed_id)
    assert published_texts == []
    assert missed["status"] == "failed"
    assert missed["failure_reason"] == publishing.MISSED_SCHEDULE_REASON


async def test_failed_scheduled_publish_does_not_stop_the_next_one(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    rejected_id = _scheduled_draft_id(NOW - timedelta(minutes=2), "Rejected")
    accepted_id = _scheduled_draft_id(NOW - timedelta(minutes=1), "Accepted")

    async def selective_publish(
        text: str, visibility: str, attachment: dict | None
    ) -> dict[str, str]:
        if text == "Rejected":
            raise LinkedInError("LinkedIn post creation failed with HTTP 500.")
        return {"status": "published", "linkedin_post_id": "urn:li:share:2"}

    monkeypatch.setattr(publishing, "publish_post", selective_publish)

    await publishing.publish_due_drafts(NOW)

    rejected = draft_store.get_draft(rejected_id)
    assert rejected["status"] == "failed"
    assert rejected["failure_reason"] == "LinkedIn post creation failed with HTTP 500."
    assert draft_store.get_draft(accepted_id)["status"] == "published"


async def test_failure_without_a_message_records_the_error_type(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    draft_id = _scheduled_draft_id(NOW + timedelta(hours=1))

    async def timed_out_publish(
        text: str, visibility: str, attachment: dict | None
    ) -> dict[str, str]:
        raise TimeoutError

    monkeypatch.setattr(publishing, "publish_post", timed_out_publish)

    with pytest.raises(TimeoutError):
        await publishing.publish_draft(draft_id, DraftStatus.SCHEDULED)

    assert draft_store.get_draft(draft_id)["failure_reason"] == "TimeoutError"


async def test_published_post_is_logged_with_its_identifiers(
    published_texts: list[str], caplog: pytest.LogCaptureFixture
) -> None:
    draft_id = _scheduled_draft_id(NOW + timedelta(hours=1), "Text that stays out of the log")

    with caplog.at_level(logging.INFO, logger="app.publishing"):
        await publishing.publish_draft(draft_id, DraftStatus.SCHEDULED)

    (record,) = caplog.records
    assert record.getMessage() == "Post published"
    assert record.draft_id == draft_id
    assert record.linkedin_post_id == "urn:li:share:1"
    assert "Text that stays out of the log" not in caplog.text


async def test_failed_publish_is_logged_without_the_error_message(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    draft_id = _scheduled_draft_id(NOW + timedelta(hours=1))

    async def refused_publish(
        text: str, visibility: str, attachment: dict | None
    ) -> dict[str, str]:
        raise LinkedInError("LinkedIn rejected the token. Reconnect the account.")

    monkeypatch.setattr(publishing, "publish_post", refused_publish)

    with caplog.at_level(logging.INFO, logger="app.publishing"), pytest.raises(LinkedInError):
        await publishing.publish_draft(draft_id, DraftStatus.SCHEDULED)

    (record,) = caplog.records
    assert record.levelno == logging.WARNING
    assert record.draft_id == draft_id
    assert record.error_type == "LinkedInError"


async def test_unapproved_draft_is_never_published(published_texts: list[str]) -> None:
    draft = draft_store.create_draft("Not reviewed")

    with pytest.raises(ValueError, match="not been approved"):
        await publishing.publish_draft(draft["id"], DraftStatus.APPROVED)

    assert published_texts == []
    assert draft_store.get_draft(draft["id"])["status"] == "draft"


async def test_draft_changed_during_a_pass_does_not_stop_the_next_one(
    monkeypatch: pytest.MonkeyPatch, published_texts: list[str]
) -> None:
    cancelled_id = _scheduled_draft_id(NOW - timedelta(hours=2), "Cancelled meanwhile")
    _scheduled_draft_id(NOW - timedelta(minutes=1), "Still due")
    listed = draft_store.list_drafts(DraftStatus.SCHEDULED)
    draft_store.transition(cancelled_id, DraftStatus.SCHEDULED, DraftStatus.APPROVED)
    monkeypatch.setattr(publishing, "list_drafts", lambda status: listed)

    await publishing.publish_due_drafts(NOW)

    assert published_texts == ["Still due"]
    assert draft_store.get_draft(cancelled_id)["status"] == "approved"


async def test_scheduler_keeps_running_after_a_failed_pass(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    passes: list[int] = []
    second_pass = asyncio.Event()

    async def flaky_pass() -> None:
        passes.append(len(passes))
        if len(passes) == 1:
            raise RuntimeError("database is locked")
        second_pass.set()

    monkeypatch.setattr(publishing, "publish_due_drafts", flaky_pass)
    monkeypatch.setattr(publishing, "SCHEDULER_POLL_SECONDS", 0)

    scheduler = asyncio.create_task(publishing.run_scheduler())
    try:
        await asyncio.wait_for(second_pass.wait(), timeout=5)
    finally:
        scheduler.cancel()
    with pytest.raises(asyncio.CancelledError):
        await scheduler

    assert len(passes) >= 2
