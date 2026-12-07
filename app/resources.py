from typing import Any

from app.draft_store import get_draft, list_drafts
from app.mcp import mcp


@mcp.resource("freein://drafts", mime_type="application/json")
def all_drafts() -> list[dict[str, Any]]:
    """Every saved post draft with its status, oldest first."""
    return list_drafts()


@mcp.resource("freein://drafts/{draft_id}", mime_type="application/json")
def one_draft(draft_id: str) -> dict[str, Any]:
    """One saved post draft with its status."""
    return get_draft(draft_id)


@mcp.prompt
def write_linkedin_post(topic: str, tone: str = "professional") -> str:
    """Draft a LinkedIn post and take it through review without publishing it."""
    return (
        f"Write a LinkedIn post about: {topic}\n"
        f"Tone: {tone}\n\n"
        "Keep it under 3000 characters and write plain text; hashtags such as #topic are "
        "fine. Save it with create_post_draft, then call submit_post_for_approval and show "
        "me the exact text, the visibility and any attachment. Do not call approve_post, "
        "publish_approved_post or schedule_approved_post until I have confirmed that exact "
        "text in this conversation."
    )
