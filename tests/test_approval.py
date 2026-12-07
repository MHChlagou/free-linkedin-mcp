from app.approval import DraftStatus, can_transition


def test_draft_requires_submission_before_approval() -> None:
    assert can_transition(DraftStatus.DRAFT, DraftStatus.PENDING_APPROVAL)
    assert not can_transition(DraftStatus.DRAFT, DraftStatus.APPROVED)


def test_publishing_requires_approval() -> None:
    assert can_transition(DraftStatus.APPROVED, DraftStatus.PUBLISHING)
    assert not can_transition(DraftStatus.DRAFT, DraftStatus.PUBLISHING)
    assert not can_transition(DraftStatus.PENDING_APPROVAL, DraftStatus.PUBLISHING)


def test_failed_draft_returns_to_approved_before_republishing() -> None:
    assert can_transition(DraftStatus.FAILED, DraftStatus.APPROVED)
    assert not can_transition(DraftStatus.FAILED, DraftStatus.PUBLISHING)


def test_published_draft_is_terminal() -> None:
    assert not any(can_transition(DraftStatus.PUBLISHED, status) for status in DraftStatus)
