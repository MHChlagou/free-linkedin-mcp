import pytest

from app.approval import DraftStatus, PostDraft


def test_draft_requires_submission_before_approval() -> None:
    draft = PostDraft("Hello LinkedIn")
    with pytest.raises(ValueError):
        draft.approve("Hello LinkedIn")


def test_approval_requires_exact_reviewed_text() -> None:
    draft = PostDraft("Hello LinkedIn")
    draft.submit_for_approval()

    with pytest.raises(ValueError):
        draft.approve("Hello LinkedIn!")


def test_published_state_requires_approval() -> None:
    draft = PostDraft("Hello LinkedIn")
    draft.submit_for_approval()
    draft.approve("Hello LinkedIn")
    draft.mark_published()

    assert draft.status is DraftStatus.PUBLISHED


def test_empty_draft_is_rejected() -> None:
    with pytest.raises(ValueError):
        PostDraft("   ")
