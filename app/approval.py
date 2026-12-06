from dataclasses import dataclass
from enum import StrEnum
from uuid import UUID, uuid4


class DraftStatus(StrEnum):
    DRAFT = "draft"
    PENDING_APPROVAL = "pending_approval"
    APPROVED = "approved"
    PUBLISHED = "published"
    FAILED = "failed"


@dataclass(slots=True)
class PostDraft:
    text: str
    status: DraftStatus = DraftStatus.DRAFT
    id: UUID | None = None
    approved_text: str | None = None

    def __post_init__(self) -> None:
        if self.id is None:
            self.id = uuid4()
        if not self.text.strip():
            raise ValueError("A post draft cannot be empty.")

    def submit_for_approval(self) -> None:
        if self.status is not DraftStatus.DRAFT:
            raise ValueError("Only draft posts can be submitted for approval.")
        self.status = DraftStatus.PENDING_APPROVAL

    def approve(self, exact_text: str) -> None:
        if self.status is not DraftStatus.PENDING_APPROVAL:
            raise ValueError("Only pending posts can be approved.")
        if exact_text != self.text:
            raise ValueError("The approved text must exactly match the reviewed draft.")
        self.approved_text = exact_text
        self.status = DraftStatus.APPROVED

    def mark_published(self) -> None:
        if self.status is not DraftStatus.APPROVED or self.approved_text != self.text:
            raise ValueError("Only the exact approved draft can be published.")
        self.status = DraftStatus.PUBLISHED
