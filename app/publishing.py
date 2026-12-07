import asyncio
import logging
from datetime import UTC, datetime, timedelta
from typing import Any

from app.approval import DraftStatus
from app.draft_store import get_draft, list_drafts, transition
from app.linkedin_client import publish_post

logger = logging.getLogger(__name__)

SCHEDULER_POLL_SECONDS = 30
SCHEDULE_GRACE = timedelta(minutes=15)
MISSED_SCHEDULE_REASON = (
    "The scheduled time passed while the server was not running. "
    "Retry the post to publish it now."
)


def parse_schedule_time(publish_at: str, now: datetime | None = None) -> datetime:
    """Parse an ISO 8601 time with a UTC offset and return it in UTC."""
    try:
        scheduled_at = datetime.fromisoformat(publish_at)
    except ValueError as exc:
        raise ValueError(
            "Give the time in ISO 8601 format with a UTC offset, "
            "for example 2027-01-15T09:30:00+01:00."
        ) from exc
    if scheduled_at.tzinfo is None:
        raise ValueError("The scheduled time needs a UTC offset, for example +01:00 or Z.")
    scheduled_at = scheduled_at.astimezone(UTC)
    if scheduled_at <= (now or datetime.now(UTC)):
        raise ValueError("The scheduled time must be in the future.")
    return scheduled_at


async def publish_draft(draft_id: str, expected_status: DraftStatus) -> dict[str, Any]:
    """Publish an approved or scheduled draft and record the outcome on it."""
    draft = get_draft(draft_id)
    if draft["approved_text"] != draft["text"]:
        raise ValueError("The exact draft text has not been approved.")
    transition(draft_id, expected_status, DraftStatus.PUBLISHING)
    try:
        result = await publish_post(
            draft["approved_text"], draft["visibility"], draft["attachment"]
        )
    except Exception as exc:
        # Broad on purpose: whatever went wrong, the draft must not stay in publishing.
        transition(
            draft_id,
            DraftStatus.PUBLISHING,
            DraftStatus.FAILED,
            failure_reason=str(exc) or type(exc).__name__,
        )
        logger.warning(
            "Publish failed", extra={"draft_id": draft_id, "error_type": type(exc).__name__}
        )
        raise
    published = transition(
        draft_id,
        DraftStatus.PUBLISHING,
        DraftStatus.PUBLISHED,
        linkedin_post_id=result.get("linkedin_post_id"),
    )
    logger.info(
        "Post published",
        extra={"draft_id": draft_id, "linkedin_post_id": result.get("linkedin_post_id")},
    )
    return published


async def publish_due_drafts(now: datetime | None = None) -> None:
    """Publish scheduled drafts whose time has come. Long overdue ones are failed instead."""
    current_time = now or datetime.now(UTC)
    for draft in list_drafts(DraftStatus.SCHEDULED):
        scheduled_at = datetime.fromisoformat(draft["scheduled_at"])
        if scheduled_at > current_time:
            continue
        try:
            if current_time - scheduled_at > SCHEDULE_GRACE:
                transition(
                    draft["id"],
                    DraftStatus.SCHEDULED,
                    DraftStatus.FAILED,
                    failure_reason=MISSED_SCHEDULE_REASON,
                )
                logger.warning("Scheduled publish was missed", extra={"draft_id": draft["id"]})
            else:
                await publish_draft(draft["id"], DraftStatus.SCHEDULED)
        except Exception:
            # Broad on purpose: one draft that fails, or that was changed since it was
            # listed, must not stop the others. publish_draft stores the failure reason.
            logger.error(
                "Scheduled publish failed", extra={"draft_id": draft["id"]}, exc_info=True
            )


async def run_scheduler() -> None:
    while True:
        try:
            await publish_due_drafts()
        except Exception:
            # Broad on purpose: the loop has to survive a pass that fails.
            logger.error("Scheduled publishing pass failed", exc_info=True)
        await asyncio.sleep(SCHEDULER_POLL_SECONDS)
