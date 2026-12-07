from typing import Any

from app.approval import DraftStatus
from app.draft_store import (
    create_draft,
    get_draft,
    list_drafts,
    list_pending_drafts,
    transition,
)
from app.linkedin_client import get_profile, publish_text_post
from app.mcp import mcp


@mcp.tool
async def get_my_profile() -> dict[str, Any]:
    """Read the LinkedIn profile fields exposed by the granted OpenID Connect permissions."""
    return await get_profile()


@mcp.tool
def create_post_draft(text: str) -> dict[str, Any]:
    """Create and persist a LinkedIn post draft. This never publishes the post."""
    return create_draft(text)


@mcp.tool
def get_post_draft(draft_id: str) -> dict[str, Any]:
    """Retrieve a saved draft and its current approval status."""
    return get_draft(draft_id)


@mcp.tool
def get_pending_posts() -> list[dict[str, Any]]:
    """List drafts waiting for the user's review."""
    return list_pending_drafts()


@mcp.tool
def list_post_drafts(status: DraftStatus | None = None) -> list[dict[str, Any]]:
    """List saved drafts, oldest first. Pass a status to list only drafts in that state."""
    return list_drafts(status)


@mcp.tool
def submit_post_for_approval(draft_id: str) -> dict[str, Any]:
    """Submit a draft for human review. This does not approve or publish it."""
    return transition(draft_id, DraftStatus.DRAFT, DraftStatus.PENDING_APPROVAL)


@mcp.tool
def approve_post(draft_id: str, exact_text_reviewed: str) -> dict[str, Any]:
    """Approve only after the user explicitly confirms this exact post text in the conversation."""
    draft = get_draft(draft_id)
    if draft["text"] != exact_text_reviewed:
        raise ValueError("The approved text must exactly match the reviewed draft.")
    return transition(
        draft_id,
        DraftStatus.PENDING_APPROVAL,
        DraftStatus.APPROVED,
        approved_text=exact_text_reviewed,
    )


@mcp.tool
async def publish_approved_post(draft_id: str) -> dict[str, Any]:
    """Publish a previously approved exact draft. Never call without explicit user confirmation."""
    draft = get_draft(draft_id)
    if draft["approved_text"] != draft["text"]:
        raise ValueError("The exact draft text has not been approved.")
    transition(draft_id, DraftStatus.APPROVED, DraftStatus.PUBLISHING)
    try:
        result = await publish_text_post(draft["approved_text"])
    except Exception:
        transition(draft_id, DraftStatus.PUBLISHING, DraftStatus.FAILED)
        raise
    return transition(
        draft_id,
        DraftStatus.PUBLISHING,
        DraftStatus.PUBLISHED,
        linkedin_post_id=result.get("linkedin_post_id"),
    )


@mcp.tool
def retry_failed_post(draft_id: str) -> dict[str, Any]:
    """Return a failed draft to approved so it can be published again.

    A publish can fail after LinkedIn accepted the post. Confirm with the user that the
    post is not already on LinkedIn before calling this.
    """
    return transition(draft_id, DraftStatus.FAILED, DraftStatus.APPROVED)
