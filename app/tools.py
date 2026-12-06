from app.approval import PostDraft
from app.mcp import mcp

_drafts: dict[str, PostDraft] = {}


@mcp.tool
def create_post_draft(text: str) -> dict[str, str]:
    """Create a local LinkedIn post draft. This does not publish anything."""
    draft = PostDraft(text=text)
    _drafts[str(draft.id)] = draft
    return {"draft_id": str(draft.id), "status": draft.status.value, "text": draft.text}


@mcp.tool
def submit_post_for_approval(draft_id: str) -> dict[str, str]:
    """Move a draft to pending approval. This does not publish anything."""
    draft = _get_draft(draft_id)
    draft.submit_for_approval()
    return {"draft_id": draft_id, "status": draft.status.value, "text": draft.text}


@mcp.tool
def approve_post(draft_id: str, exact_text_reviewed: str) -> dict[str, str]:
    """Approve the exact reviewed text. A separate publish action will be required."""
    draft = _get_draft(draft_id)
    draft.approve(exact_text_reviewed)
    return {"draft_id": draft_id, "status": draft.status.value}


@mcp.tool
def get_post_draft(draft_id: str) -> dict[str, str]:
    """Retrieve a local draft and its current approval status."""
    draft = _get_draft(draft_id)
    return {"draft_id": draft_id, "status": draft.status.value, "text": draft.text}


def _get_draft(draft_id: str) -> PostDraft:
    try:
        return _drafts[draft_id]
    except KeyError as exc:
        raise ValueError("Unknown draft ID.") from exc
