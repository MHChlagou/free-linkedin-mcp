from enum import StrEnum


class DraftStatus(StrEnum):
    DRAFT = "draft"
    PENDING_APPROVAL = "pending_approval"
    APPROVED = "approved"
    SCHEDULED = "scheduled"
    PUBLISHING = "publishing"
    PUBLISHED = "published"
    FAILED = "failed"
    DELETED = "deleted"


ALLOWED_TRANSITIONS: dict[DraftStatus, frozenset[DraftStatus]] = {
    DraftStatus.DRAFT: frozenset({DraftStatus.PENDING_APPROVAL}),
    DraftStatus.PENDING_APPROVAL: frozenset({DraftStatus.APPROVED, DraftStatus.DRAFT}),
    DraftStatus.APPROVED: frozenset(
        {DraftStatus.PUBLISHING, DraftStatus.SCHEDULED, DraftStatus.DRAFT}
    ),
    DraftStatus.SCHEDULED: frozenset(
        {
            DraftStatus.PUBLISHING,
            DraftStatus.APPROVED,
            DraftStatus.FAILED,
            DraftStatus.DRAFT,
        }
    ),
    DraftStatus.PUBLISHING: frozenset({DraftStatus.PUBLISHED, DraftStatus.FAILED}),
    DraftStatus.PUBLISHED: frozenset({DraftStatus.DELETED}),
    DraftStatus.FAILED: frozenset({DraftStatus.APPROVED, DraftStatus.DRAFT}),
    DraftStatus.DELETED: frozenset(),
}

# A draft that is being sent, or that records a post already sent to LinkedIn, is kept as is.
LOCKED_STATUSES = frozenset({DraftStatus.PUBLISHING, DraftStatus.PUBLISHED})


def can_transition(current: DraftStatus, new: DraftStatus) -> bool:
    return new in ALLOWED_TRANSITIONS[current]


def can_edit(status: DraftStatus) -> bool:
    """An edit always returns the draft to DRAFT, so it follows the same rules."""
    return status is DraftStatus.DRAFT or can_transition(status, DraftStatus.DRAFT)


def can_discard(status: DraftStatus) -> bool:
    return status not in LOCKED_STATUSES
