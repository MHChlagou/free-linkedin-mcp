from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from app import publishing, tools
from app.linkedin_client import LinkedInError

pytestmark = pytest.mark.usefixtures("draft_database")

POST_TEXT = "A reviewed LinkedIn post"


def _approved_draft_id(text: str = POST_TEXT) -> str:
    draft = tools.create_post_draft.fn(text)
    tools.submit_post_for_approval.fn(draft["id"])
    tools.approve_post.fn(draft["id"], text)
    return draft["id"]


@pytest.fixture
def published_posts(monkeypatch: pytest.MonkeyPatch) -> list[dict]:
    posts: list[dict] = []

    async def accepted_publish(
        text: str, visibility: str, attachment: dict | None
    ) -> dict[str, str]:
        posts.append({"text": text, "visibility": visibility, "attachment": attachment})
        return {"status": "published", "linkedin_post_id": "urn:li:share:1"}

    monkeypatch.setattr(publishing, "publish_post", accepted_publish)
    return posts


async def test_failed_publish_can_be_retried(monkeypatch: pytest.MonkeyPatch) -> None:
    draft_id = _approved_draft_id()

    async def rejected_publish(
        text: str, visibility: str, attachment: dict | None
    ) -> dict[str, str]:
        raise LinkedInError("LinkedIn post creation failed with HTTP 500.")

    monkeypatch.setattr(publishing, "publish_post", rejected_publish)
    with pytest.raises(LinkedInError):
        await tools.publish_approved_post.fn(draft_id)
    failed = tools.get_post_draft.fn(draft_id)
    assert failed["status"] == "failed"
    assert failed["failure_reason"] == "LinkedIn post creation failed with HTTP 500."

    with pytest.raises(ValueError):
        await tools.publish_approved_post.fn(draft_id)

    retried = tools.retry_failed_post.fn(draft_id)
    assert retried["status"] == "approved"
    assert retried["failure_reason"] is None

    async def accepted_publish(
        text: str, visibility: str, attachment: dict | None
    ) -> dict[str, str]:
        return {"status": "published", "linkedin_post_id": "urn:li:share:1"}

    monkeypatch.setattr(publishing, "publish_post", accepted_publish)
    published = await tools.publish_approved_post.fn(draft_id)
    assert published["status"] == "published"
    assert published["linkedin_post_id"] == "urn:li:share:1"


def test_retry_rejects_a_draft_that_has_not_failed() -> None:
    draft_id = _approved_draft_id()

    with pytest.raises(ValueError):
        tools.retry_failed_post.fn(draft_id)


def test_drafts_can_be_listed_by_status() -> None:
    approved_id = _approved_draft_id()
    draft = tools.create_post_draft.fn("Not submitted yet")

    assert [item["id"] for item in tools.list_post_drafts.fn()] == [approved_id, draft["id"]]
    assert [item["id"] for item in tools.list_post_drafts.fn("approved")] == [approved_id]


async def test_edited_draft_needs_a_new_approval_before_publishing(
    published_posts: list[dict],
) -> None:
    draft_id = _approved_draft_id()

    edited = tools.update_post_draft.fn(draft_id, text="Edited after approval")
    assert edited["status"] == "draft"

    with pytest.raises(ValueError, match="not been approved"):
        await tools.publish_approved_post.fn(draft_id)
    assert published_posts == []

    tools.submit_post_for_approval.fn(draft_id)
    with pytest.raises(ValueError, match="exactly match"):
        tools.approve_post.fn(draft_id, POST_TEXT)
    tools.approve_post.fn(draft_id, "Edited after approval")
    await tools.publish_approved_post.fn(draft_id)

    assert [post["text"] for post in published_posts] == ["Edited after approval"]


def test_rejected_draft_returns_to_draft() -> None:
    draft = tools.create_post_draft.fn(POST_TEXT)
    tools.submit_post_for_approval.fn(draft["id"])

    assert tools.reject_post.fn(draft["id"])["status"] == "draft"
    assert tools.get_pending_posts.fn() == []
    with pytest.raises(ValueError):
        tools.reject_post.fn(draft["id"])


def test_draft_can_be_discarded() -> None:
    draft = tools.create_post_draft.fn(POST_TEXT)

    assert tools.discard_post_draft.fn(draft["id"]) == {"id": draft["id"], "is_discarded": True}
    assert tools.list_post_drafts.fn() == []


async def test_visibility_and_link_are_published_with_the_text(
    published_posts: list[dict],
) -> None:
    draft = tools.create_post_draft.fn(POST_TEXT, "CONNECTIONS")
    tools.attach_link_to_draft.fn(draft["id"], "https://example.com/post", "A title")
    tools.submit_post_for_approval.fn(draft["id"])
    tools.approve_post.fn(draft["id"], POST_TEXT)

    await tools.publish_approved_post.fn(draft["id"])

    assert published_posts == [
        {
            "text": POST_TEXT,
            "visibility": "CONNECTIONS",
            "attachment": {
                "kind": "link",
                "url": "https://example.com/post",
                "title": "A title",
                "description": "",
            },
        }
    ]


def test_attaching_a_file_resets_the_approval(media_dir: Path) -> None:
    (media_dir / "photo.png").write_bytes(b"image")
    (media_dir / "deck.pdf").write_bytes(b"pdf")
    draft_id = _approved_draft_id()

    with_image = tools.attach_image_to_draft.fn(draft_id, "photo.png", "Alt text")
    assert with_image["status"] == "draft"
    assert with_image["attachment"]["kind"] == "image"

    with_document = tools.attach_document_to_draft.fn(draft_id, "deck.pdf", "Deck")
    assert with_document["attachment"]["kind"] == "document"
    assert with_document["attachment"]["title"] == "Deck"

    assert tools.remove_draft_attachment.fn(draft_id)["attachment"] is None
    with pytest.raises(ValueError, match="inside the media directory"):
        tools.attach_image_to_draft.fn(draft_id, "../photo.png")


def test_attaching_images_or_a_link_thumbnail_resets_the_approval(media_dir: Path) -> None:
    (media_dir / "one.png").write_bytes(b"first")
    (media_dir / "two.png").write_bytes(b"second")
    draft_id = _approved_draft_id()

    with_images = tools.attach_images_to_draft.fn(
        draft_id,
        [
            tools.ImageFile(file_name="one.png", alt_text="First"),
            tools.ImageFile(file_name="two.png"),
        ],
    )
    assert with_images["status"] == "draft"
    assert with_images["attachment"]["kind"] == "images"
    assert [image["alt_text"] for image in with_images["attachment"]["images"]] == ["First", ""]
    assert tools.get_post_draft.fn(draft_id)["attachment"] == with_images["attachment"]

    with pytest.raises(ValueError, match="2 to 20 images"):
        tools.attach_images_to_draft.fn(draft_id, [tools.ImageFile(file_name="one.png")])

    tools.submit_post_for_approval.fn(draft_id)
    tools.approve_post.fn(draft_id, POST_TEXT)
    with_link = tools.attach_link_to_draft.fn(
        draft_id, "https://example.com/post", "A title", "", "one.png"
    )
    assert with_link["status"] == "draft"
    assert with_link["attachment"]["thumbnail"]["file_name"] == "one.png"


async def test_images_tool_accepts_the_arguments_a_client_sends(media_dir: Path) -> None:
    (media_dir / "one.png").write_bytes(b"first")
    (media_dir / "two.png").write_bytes(b"second")
    draft = tools.create_post_draft.fn(POST_TEXT)

    result = await tools.attach_images_to_draft.run(
        {
            "draft_id": draft["id"],
            "images": [{"file_name": "one.png", "alt_text": "First"}, {"file_name": "two.png"}],
        }
    )

    attachment = result.structured_content["attachment"]
    assert [image["file_name"] for image in attachment["images"]] == ["one.png", "two.png"]


def test_approved_draft_can_be_scheduled_and_cancelled() -> None:
    draft_id = _approved_draft_id()
    publish_at = datetime.now(UTC) + timedelta(days=1)

    scheduled = tools.schedule_approved_post.fn(draft_id, publish_at.isoformat())
    assert scheduled["status"] == "scheduled"
    assert datetime.fromisoformat(scheduled["scheduled_at"]) == publish_at

    cancelled = tools.cancel_scheduled_post.fn(draft_id)
    assert cancelled["status"] == "approved"
    assert cancelled["scheduled_at"] is None


def test_scheduling_needs_an_approved_draft_and_a_future_time() -> None:
    unapproved = tools.create_post_draft.fn(POST_TEXT)
    tomorrow = (datetime.now(UTC) + timedelta(days=1)).isoformat()
    yesterday = (datetime.now(UTC) - timedelta(days=1)).isoformat()

    with pytest.raises(ValueError, match="Invalid draft transition"):
        tools.schedule_approved_post.fn(unapproved["id"], tomorrow)
    with pytest.raises(ValueError, match="future"):
        tools.schedule_approved_post.fn(_approved_draft_id(), yesterday)


async def test_published_post_can_be_deleted_from_linkedin(
    monkeypatch: pytest.MonkeyPatch, published_posts: list[dict]
) -> None:
    deleted_urns: list[str] = []

    async def accepted_delete(post_urn: str) -> None:
        deleted_urns.append(post_urn)

    monkeypatch.setattr(tools, "delete_post", accepted_delete)
    draft_id = _approved_draft_id()

    with pytest.raises(ValueError, match="Only a published draft"):
        await tools.delete_published_post.fn(draft_id)

    await tools.publish_approved_post.fn(draft_id)
    deleted = await tools.delete_published_post.fn(draft_id)

    assert deleted_urns == ["urn:li:share:1"]
    assert deleted["status"] == "deleted"
    with pytest.raises(ValueError, match="Only a published draft"):
        await tools.delete_published_post.fn(draft_id)


async def test_post_stays_published_when_linkedin_refuses_the_deletion(
    monkeypatch: pytest.MonkeyPatch, published_posts: list[dict]
) -> None:
    async def refused_delete(post_urn: str) -> None:
        raise LinkedInError("LinkedIn post deletion failed with HTTP 500.")

    monkeypatch.setattr(tools, "delete_post", refused_delete)
    draft_id = _approved_draft_id()
    await tools.publish_approved_post.fn(draft_id)

    with pytest.raises(LinkedInError):
        await tools.delete_published_post.fn(draft_id)

    assert tools.get_post_draft.fn(draft_id)["status"] == "published"


def test_disconnect_deletes_the_stored_credentials(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[str] = []
    monkeypatch.setattr(tools, "delete_tokens", lambda: calls.append("deleted"))

    assert tools.disconnect_linkedin.fn() == {"status": "not_connected"}
    assert calls == ["deleted"]
