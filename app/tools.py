import logging
from typing import Any

from pydantic import BaseModel

from app.approval import DraftStatus
from app.draft_store import (
    create_draft,
    delete_draft,
    get_draft,
    list_drafts,
    list_pending_drafts,
    set_draft_attachment,
    transition,
    update_draft_content,
)
from app.linkedin_client import (
    LinkedInError,
    ReactionType,
    connection_status,
    create_comment,
    create_reaction,
    delete_post,
    get_profile,
)
from app.mcp import mcp
from app.post_content import (
    PostVisibility,
    build_document_attachment,
    build_image_attachment,
    build_images_attachment,
    build_link_attachment,
)
from app.publishing import parse_schedule_time, publish_draft
from app.token_store import delete_tokens

logger = logging.getLogger(__name__)


@mcp.tool
async def get_my_profile() -> dict[str, Any]:
    """Read the LinkedIn profile fields exposed by the granted OpenID Connect permissions."""
    return await get_profile()


@mcp.tool
def get_connection_status() -> dict[str, Any]:
    """Report whether LinkedIn is connected, when the token expires and the granted scopes."""
    return connection_status()


@mcp.tool
def disconnect_linkedin() -> dict[str, str]:
    """Delete the LinkedIn credentials stored on this machine. Only when the user asks.

    This does not revoke the token at LinkedIn. Reconnect at /oauth/linkedin/start.
    """
    delete_tokens()
    logger.info("LinkedIn credentials removed")
    return {"status": "not_connected"}


@mcp.tool
def create_post_draft(
    text: str, visibility: PostVisibility = PostVisibility.PUBLIC
) -> dict[str, Any]:
    """Create and persist a LinkedIn post draft. This never publishes the post."""
    return create_draft(text, visibility)


@mcp.tool
def update_post_draft(
    draft_id: str,
    text: str | None = None,
    visibility: PostVisibility | None = None,
) -> dict[str, Any]:
    """Change a draft's text or visibility. The draft returns to draft and needs a new approval."""
    return update_draft_content(draft_id, text=text, visibility=visibility)


@mcp.tool
def attach_link_to_draft(
    draft_id: str,
    url: str,
    title: str,
    description: str = "",
    thumbnail_file_name: str = "",
) -> dict[str, Any]:
    """Attach a link to a draft, replacing any attachment. The draft needs a new approval.

    LinkedIn does not read the page, so the title and description shown come from here.
    The optional thumbnail is a JPG, PNG or GIF from the server's media directory.
    """
    return set_draft_attachment(
        draft_id, build_link_attachment(url, title, description, thumbnail_file_name)
    )


@mcp.tool
def attach_image_to_draft(draft_id: str, file_name: str, alt_text: str = "") -> dict[str, Any]:
    """Attach a JPG, PNG or GIF from the server's media directory, replacing any attachment.

    The draft needs a new approval.
    """
    return set_draft_attachment(draft_id, build_image_attachment(file_name, alt_text))


class ImageFile(BaseModel):
    file_name: str
    alt_text: str = ""


@mcp.tool
def attach_images_to_draft(draft_id: str, images: list[ImageFile]) -> dict[str, Any]:
    """Attach 2 to 20 JPG, PNG or GIF files from the server's media directory.

    They are shown in the given order and replace any attachment. The draft needs a new
    approval.
    """
    return set_draft_attachment(
        draft_id,
        build_images_attachment([(image.file_name, image.alt_text) for image in images]),
    )


@mcp.tool
def attach_document_to_draft(draft_id: str, file_name: str, title: str) -> dict[str, Any]:
    """Attach a PDF, PPT(X) or DOC(X) from the server's media directory, replacing any attachment.

    The draft needs a new approval.
    """
    return set_draft_attachment(draft_id, build_document_attachment(file_name, title))


@mcp.tool
def remove_draft_attachment(draft_id: str) -> dict[str, Any]:
    """Remove a draft's link, images or document. The draft needs a new approval."""
    return set_draft_attachment(draft_id, None)


@mcp.tool
def discard_post_draft(draft_id: str) -> dict[str, Any]:
    """Permanently delete a draft that is not published. Only when the user asks."""
    delete_draft(draft_id)
    return {"id": draft_id, "is_discarded": True}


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
def reject_post(draft_id: str) -> dict[str, Any]:
    """Return a draft waiting for review to draft when the user does not approve it."""
    return transition(draft_id, DraftStatus.PENDING_APPROVAL, DraftStatus.DRAFT)


@mcp.tool
def approve_post(draft_id: str, exact_text_reviewed: str) -> dict[str, Any]:
    """Approve only after the user explicitly confirms this exact post text in the conversation.

    Show the user the visibility and any attachment as well; they are published with the text.
    """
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
    return await publish_draft(draft_id, DraftStatus.APPROVED)


@mcp.tool
def schedule_approved_post(draft_id: str, publish_at: str) -> dict[str, Any]:
    """Schedule an approved draft. Never call without the user confirming the exact time.

    publish_at is ISO 8601 with a UTC offset, for example 2027-01-15T09:30:00+01:00. The
    server must be running at that time; a post missed by more than 15 minutes is marked
    failed instead of being published late.
    """
    scheduled_at = parse_schedule_time(publish_at)
    return transition(
        draft_id,
        DraftStatus.APPROVED,
        DraftStatus.SCHEDULED,
        scheduled_at=scheduled_at.isoformat(),
    )


@mcp.tool
def cancel_scheduled_post(draft_id: str) -> dict[str, Any]:
    """Cancel a scheduled publish. The draft stays approved."""
    return transition(draft_id, DraftStatus.SCHEDULED, DraftStatus.APPROVED)


@mcp.tool
def retry_failed_post(draft_id: str) -> dict[str, Any]:
    """Return a failed draft to approved so it can be published again.

    A publish can fail after LinkedIn accepted the post. Confirm with the user that the
    post is not already on LinkedIn before calling this.
    """
    return transition(draft_id, DraftStatus.FAILED, DraftStatus.APPROVED)


@mcp.tool
async def delete_published_post(draft_id: str) -> dict[str, Any]:
    """Delete from LinkedIn a post published from this draft. Only when the user asks."""
    draft = get_draft(draft_id)
    if draft["status"] != DraftStatus.PUBLISHED:
        raise ValueError("Only a published draft has a LinkedIn post to delete.")
    if not draft["linkedin_post_id"]:
        raise LinkedInError("LinkedIn did not return an ID for this post. Delete it on LinkedIn.")
    await delete_post(draft["linkedin_post_id"])
    logger.info(
        "Post deleted",
        extra={"draft_id": draft_id, "linkedin_post_id": draft["linkedin_post_id"]},
    )
    return transition(draft_id, DraftStatus.PUBLISHED, DraftStatus.DELETED)


@mcp.tool
async def comment_on_post(post_urn: str, exact_text_confirmed: str) -> dict[str, str]:
    """Comment on a LinkedIn post as the user. The comment is public and sent immediately.

    Never call unless the user confirmed this exact text for this post. post_urn looks
    like urn:li:share:123. Needs the w_member_social_feed permission.
    """
    return await create_comment(post_urn, exact_text_confirmed)


@mcp.tool
async def react_to_post(
    post_urn: str, reaction_type: ReactionType = ReactionType.LIKE
) -> dict[str, str]:
    """React to a LinkedIn post as the user. Only when the user asks for it.

    LIKE is Like, PRAISE is Celebrate, EMPATHY is Love, INTEREST is Insightful,
    APPRECIATION is Support and ENTERTAINMENT is Funny. Needs w_member_social_feed.
    """
    return await create_reaction(post_urn, reaction_type)
