from app.approval import DraftStatus, can_discard, can_edit, can_transition


def test_draft_requires_submission_before_approval() -> None:
    assert can_transition(DraftStatus.DRAFT, DraftStatus.PENDING_APPROVAL)
    assert not can_transition(DraftStatus.DRAFT, DraftStatus.APPROVED)


def test_publishing_requires_approval() -> None:
    assert can_transition(DraftStatus.APPROVED, DraftStatus.PUBLISHING)
    assert can_transition(DraftStatus.SCHEDULED, DraftStatus.PUBLISHING)
    assert not can_transition(DraftStatus.DRAFT, DraftStatus.PUBLISHING)
    assert not can_transition(DraftStatus.PENDING_APPROVAL, DraftStatus.PUBLISHING)


def test_only_an_approved_draft_can_be_scheduled() -> None:
    assert can_transition(DraftStatus.APPROVED, DraftStatus.SCHEDULED)
    assert not can_transition(DraftStatus.DRAFT, DraftStatus.SCHEDULED)
    assert not can_transition(DraftStatus.PENDING_APPROVAL, DraftStatus.SCHEDULED)
    assert not can_transition(DraftStatus.FAILED, DraftStatus.SCHEDULED)


def test_failed_draft_returns_to_approved_before_republishing() -> None:
    assert can_transition(DraftStatus.FAILED, DraftStatus.APPROVED)
    assert not can_transition(DraftStatus.FAILED, DraftStatus.PUBLISHING)


def test_published_draft_can_only_become_deleted() -> None:
    allowed = [status for status in DraftStatus if can_transition(DraftStatus.PUBLISHED, status)]

    assert allowed == [DraftStatus.DELETED]
    assert not any(can_transition(DraftStatus.DELETED, status) for status in DraftStatus)


def test_sent_or_in_flight_drafts_cannot_be_edited_or_discarded() -> None:
    for status in (DraftStatus.PUBLISHING, DraftStatus.PUBLISHED):
        assert not can_edit(status)
        assert not can_discard(status)

    assert not can_edit(DraftStatus.DELETED)
    assert can_discard(DraftStatus.DELETED)
    for status in (
        DraftStatus.DRAFT,
        DraftStatus.PENDING_APPROVAL,
        DraftStatus.APPROVED,
        DraftStatus.SCHEDULED,
        DraftStatus.FAILED,
    ):
        assert can_edit(status)
        assert can_discard(status)
