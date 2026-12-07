from types import SimpleNamespace

import pytest

from app import draft_store, tools
from app.linkedin_client import LinkedInError

POST_TEXT = "A reviewed LinkedIn post"


@pytest.fixture(autouse=True)
def temporary_database(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        draft_store,
        "get_settings",
        lambda: SimpleNamespace(database_path=str(tmp_path / "drafts.sqlite3")),
    )


def _approved_draft_id() -> str:
    draft = tools.create_post_draft.fn(POST_TEXT)
    tools.submit_post_for_approval.fn(draft["id"])
    tools.approve_post.fn(draft["id"], POST_TEXT)
    return draft["id"]


async def test_failed_publish_can_be_retried(monkeypatch: pytest.MonkeyPatch) -> None:
    draft_id = _approved_draft_id()

    async def rejected_publish(text: str) -> dict[str, str]:
        raise LinkedInError("LinkedIn post creation failed with HTTP 500.")

    monkeypatch.setattr(tools, "publish_text_post", rejected_publish)
    with pytest.raises(LinkedInError):
        await tools.publish_approved_post.fn(draft_id)
    assert tools.get_post_draft.fn(draft_id)["status"] == "failed"

    with pytest.raises(ValueError):
        await tools.publish_approved_post.fn(draft_id)

    assert tools.retry_failed_post.fn(draft_id)["status"] == "approved"

    async def accepted_publish(text: str) -> dict[str, str]:
        return {"status": "published", "linkedin_post_id": "urn:li:share:1"}

    monkeypatch.setattr(tools, "publish_text_post", accepted_publish)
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
