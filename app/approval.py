from enum import StrEnum


class DraftStatus(StrEnum):
    DRAFT = "draft"
    PENDING_APPROVAL = "pending_approval"
    APPROVED = "approved"
    PUBLISHING = "publishing"
    PUBLISHED = "published"
    FAILED = "failed"


ALLOWED_TRANSITIONS: dict[DraftStatus, frozenset[DraftStatus]] = {
    DraftStatus.DRAFT: frozenset({DraftStatus.PENDING_APPROVAL}),
    DraftStatus.PENDING_APPROVAL: frozenset({DraftStatus.APPROVED}),
    DraftStatus.APPROVED: frozenset({DraftStatus.PUBLISHING}),
    DraftStatus.PUBLISHING: frozenset({DraftStatus.PUBLISHED, DraftStatus.FAILED}),
    DraftStatus.PUBLISHED: frozenset(),
    DraftStatus.FAILED: frozenset({DraftStatus.APPROVED}),
}


def can_transition(current: DraftStatus, new: DraftStatus) -> bool:
    return new in ALLOWED_TRANSITIONS[current]
