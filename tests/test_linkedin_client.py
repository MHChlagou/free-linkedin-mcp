import json
import time
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest

from app import linkedin_client
from app.linkedin_client import LinkedInError, ReactionType
from app.post_content import (
    build_document_attachment,
    build_image_attachment,
    build_images_attachment,
    build_link_attachment,
)

MEMBER_URN = "urn:li:person:member-1"
UPLOAD_URL = "https://www.linkedin.com/dms-uploads/target"


@pytest.fixture
def connected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        linkedin_client,
        "get_settings",
        lambda: SimpleNamespace(linkedin_api_version="202611"),
    )
    monkeypatch.setattr(
        linkedin_client,
        "load_tokens",
        lambda: {
            "access_token": "fake-access-token",
            "expires_at": int(time.time()) + 10 * 86400 + 600,
            "scope": "openid,profile,w_member_social",
            "userinfo": {"sub": "member-1", "name": "Test Member"},
        },
    )


class FakeLinkedIn:
    """Answers like LinkedIn's API and records what was sent."""

    def __init__(self) -> None:
        self.requests: list[httpx.Request] = []
        self.overrides: dict[tuple[str, str], httpx.Response] = {}

    def respond(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        path = request.url.path
        override = self.overrides.get((request.method, path))
        if override is not None:
            return override
        if request.method == "PUT":
            return httpx.Response(201)
        if request.method == "DELETE":
            return httpx.Response(204)
        if path in {"/rest/images", "/rest/documents"}:
            kind = "image" if path == "/rest/images" else "document"
            return httpx.Response(
                200, json={"value": {"uploadUrl": UPLOAD_URL, kind: f"urn:li:{kind}:9"}}
            )
        if path == "/rest/posts":
            return httpx.Response(201, headers={"x-restli-id": "urn:li:share:77"})
        if path.endswith("/comments"):
            return httpx.Response(201, headers={"x-restli-id": "55"})
        if path == "/rest/reactions":
            return httpx.Response(201)
        return httpx.Response(404)

    def body(self, index: int) -> dict:
        return json.loads(self.requests[index].content)


@pytest.fixture
def linkedin(monkeypatch: pytest.MonkeyPatch, connected: None) -> FakeLinkedIn:
    fake = FakeLinkedIn()
    real_client = httpx.AsyncClient
    monkeypatch.setattr(
        linkedin_client.httpx,
        "AsyncClient",
        lambda **kwargs: real_client(transport=httpx.MockTransport(fake.respond), **kwargs),
    )
    return fake


async def test_profile_lookup_reports_a_rejected_token(linkedin: FakeLinkedIn) -> None:
    linkedin.overrides[("GET", "/v2/userinfo")] = httpx.Response(401)

    with pytest.raises(LinkedInError, match="rejected the token. Reconnect"):
        await linkedin_client.get_profile()


async def test_publishing_reports_a_rejected_token(linkedin: FakeLinkedIn) -> None:
    linkedin.overrides[("POST", "/rest/posts")] = httpx.Response(
        401, json={"message": "The token used in the request has been revoked by the user"}
    )

    with pytest.raises(LinkedInError, match="rejected the token. Reconnect"):
        await linkedin_client.publish_post("Hello")


async def test_profile_lookup_reports_a_missing_connection(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(linkedin_client, "load_tokens", lambda: None)

    with pytest.raises(LinkedInError, match="not connected"):
        await linkedin_client.get_profile()


async def test_profile_lookup_reports_an_expired_token(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        linkedin_client,
        "load_tokens",
        lambda: {"access_token": "expired-token", "expires_at": int(time.time()) - 1},
    )

    with pytest.raises(LinkedInError, match="expired"):
        await linkedin_client.get_profile()


def test_status_when_nothing_is_stored(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(linkedin_client, "load_tokens", lambda: None)

    assert linkedin_client.connection_status()["status"] == "not_connected"


def test_status_of_a_valid_connection(connected: None) -> None:
    status = linkedin_client.connection_status()

    assert status["status"] == "connected"
    assert status["days_until_expiry"] == 10
    assert status["member_name"] == "Test Member"
    assert status["granted_scopes"] == ["openid", "profile", "w_member_social"]
    assert status["is_api_version_configured"] is True
    assert "fake-access-token" not in json.dumps(status)


def test_status_of_an_expired_connection(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        linkedin_client, "get_settings", lambda: SimpleNamespace(linkedin_api_version="")
    )
    monkeypatch.setattr(
        linkedin_client,
        "load_tokens",
        lambda: {"access_token": "old-token", "expires_at": int(time.time()) - 5},
    )

    status = linkedin_client.connection_status()

    assert status["status"] == "expired"
    assert status["days_until_expiry"] == 0
    assert status["granted_scopes"] is None
    assert status["is_api_version_configured"] is False


async def test_text_post_is_escaped_and_sent_as_the_member(linkedin: FakeLinkedIn) -> None:
    result = await linkedin_client.publish_post("Shipped (v2) #launch", "CONNECTIONS")

    assert result == {"status": "published", "linkedin_post_id": "urn:li:share:77"}
    assert len(linkedin.requests) == 1
    request = linkedin.requests[0]
    assert request.headers["LinkedIn-Version"] == "202611"
    assert request.headers["Authorization"] == "Bearer fake-access-token"
    body = linkedin.body(0)
    assert body["author"] == MEMBER_URN
    assert body["commentary"] == r"Shipped \(v2\) #launch"
    assert body["visibility"] == "CONNECTIONS"
    assert "content" not in body


async def test_link_post_sends_an_article(linkedin: FakeLinkedIn) -> None:
    link = {
        "kind": "link",
        "url": "https://example.com/a",
        "title": "A title",
        "description": "",
    }

    await linkedin_client.publish_post("Read this", "PUBLIC", link)

    assert linkedin.body(0)["content"] == {
        "article": {"source": "https://example.com/a", "title": "A title"}
    }


async def test_link_post_uploads_its_thumbnail_as_an_image(
    linkedin: FakeLinkedIn, media_dir: Path
) -> None:
    (media_dir / "preview.png").write_bytes(b"thumbnail-bytes")
    link = build_link_attachment("https://example.com/a", "A title", "About", "preview.png")

    await linkedin_client.publish_post("Read this", "PUBLIC", link)

    initialize, upload, post = linkedin.requests
    assert initialize.url.path == "/rest/images"
    assert upload.content == b"thumbnail-bytes"
    assert json.loads(post.content)["content"] == {
        "article": {
            "source": "https://example.com/a",
            "title": "A title",
            "description": "About",
            "thumbnail": "urn:li:image:9",
        }
    }


async def test_multi_image_post_uploads_every_image_in_order(
    linkedin: FakeLinkedIn, media_dir: Path
) -> None:
    (media_dir / "one.png").write_bytes(b"first")
    (media_dir / "two.png").write_bytes(b"second")
    attachment = build_images_attachment([("two.png", "Second"), ("one.png", "")])

    await linkedin_client.publish_post("Look", "CONNECTIONS", attachment)

    assert [(request.method, request.url.path) for request in linkedin.requests] == [
        ("POST", "/rest/images"),
        ("PUT", "/dms-uploads/target"),
        ("POST", "/rest/images"),
        ("PUT", "/dms-uploads/target"),
        ("POST", "/rest/posts"),
    ]
    assert [linkedin.requests[index].content for index in (1, 3)] == [b"second", b"first"]
    assert linkedin.body(4)["content"] == {
        "multiImage": {
            "images": [
                {"id": "urn:li:image:9", "altText": "Second"},
                {"id": "urn:li:image:9"},
            ]
        }
    }


async def test_multi_image_post_is_not_created_when_an_image_changed(
    linkedin: FakeLinkedIn, media_dir: Path
) -> None:
    (media_dir / "one.png").write_bytes(b"first")
    (media_dir / "two.png").write_bytes(b"second")
    attachment = build_images_attachment([("one.png", ""), ("two.png", "")])
    (media_dir / "two.png").write_bytes(b"swapped")

    with pytest.raises(ValueError, match="changed after it was attached"):
        await linkedin_client.publish_post("Look", "PUBLIC", attachment)

    assert "/rest/posts" not in [request.url.path for request in linkedin.requests]


async def test_image_post_uploads_the_file_first(
    linkedin: FakeLinkedIn, media_dir: Path
) -> None:
    (media_dir / "photo.png").write_bytes(b"image-bytes")
    attachment = build_image_attachment("photo.png", "A photo")

    await linkedin_client.publish_post("Look", "PUBLIC", attachment)

    initialize, upload, post = linkedin.requests
    assert initialize.url.path == "/rest/images"
    assert initialize.url.params["action"] == "initializeUpload"
    assert linkedin.body(0) == {"initializeUploadRequest": {"owner": MEMBER_URN}}
    assert upload.method == "PUT"
    assert str(upload.url) == UPLOAD_URL
    assert upload.content == b"image-bytes"
    assert upload.headers["Authorization"] == "Bearer fake-access-token"
    assert json.loads(post.content)["content"] == {
        "media": {"id": "urn:li:image:9", "altText": "A photo"}
    }


async def test_document_post_uploads_the_file_with_its_title(
    linkedin: FakeLinkedIn, media_dir: Path
) -> None:
    (media_dir / "deck.pdf").write_bytes(b"pdf-bytes")
    attachment = build_document_attachment("deck.pdf", "Deck")

    await linkedin_client.publish_post("Slides", "PUBLIC", attachment)

    assert linkedin.requests[0].url.path == "/rest/documents"
    assert linkedin.body(2)["content"] == {"media": {"id": "urn:li:document:9", "title": "Deck"}}


async def test_nothing_is_posted_when_the_attached_file_changed(
    linkedin: FakeLinkedIn, media_dir: Path
) -> None:
    (media_dir / "photo.png").write_bytes(b"reviewed")
    attachment = build_image_attachment("photo.png")
    (media_dir / "photo.png").write_bytes(b"swapped")

    with pytest.raises(ValueError, match="changed after it was attached"):
        await linkedin_client.publish_post("Look", "PUBLIC", attachment)

    assert linkedin.requests == []


async def test_nothing_is_posted_when_the_upload_fails(
    linkedin: FakeLinkedIn, media_dir: Path
) -> None:
    (media_dir / "photo.png").write_bytes(b"image-bytes")
    attachment = build_image_attachment("photo.png")
    linkedin.overrides[("PUT", "/dms-uploads/target")] = httpx.Response(500)

    with pytest.raises(LinkedInError, match="image upload failed with HTTP 500"):
        await linkedin_client.publish_post("Look", "PUBLIC", attachment)

    assert [request.url.path for request in linkedin.requests] == [
        "/rest/images",
        "/dms-uploads/target",
    ]


@pytest.mark.parametrize(
    "upload_url",
    [
        "https://uploads.example.test/target",
        "http://www.linkedin.com/dms-uploads/target",
        "https://linkedin.com.example.test/target",
        "https://notlinkedin.com/target",
    ],
)
async def test_token_is_never_sent_to_an_upload_location_outside_linkedin(
    linkedin: FakeLinkedIn, media_dir: Path, upload_url: str
) -> None:
    (media_dir / "photo.png").write_bytes(b"image-bytes")
    attachment = build_image_attachment("photo.png")
    linkedin.overrides[("POST", "/rest/images")] = httpx.Response(
        200, json={"value": {"uploadUrl": upload_url, "image": "urn:li:image:9"}}
    )

    with pytest.raises(LinkedInError, match="outside linkedin.com"):
        await linkedin_client.publish_post("Look", "PUBLIC", attachment)

    assert [request.url.path for request in linkedin.requests] == ["/rest/images"]


async def test_denied_post_names_the_missing_permission(linkedin: FakeLinkedIn) -> None:
    linkedin.overrides[("POST", "/rest/posts")] = httpx.Response(403)

    with pytest.raises(LinkedInError, match="w_member_social permission"):
        await linkedin_client.publish_post("Hello")


async def test_rejected_post_reports_what_linkedin_said(linkedin: FakeLinkedIn) -> None:
    linkedin.overrides[("POST", "/rest/posts")] = httpx.Response(
        422, json={"message": "commentary is too long"}
    )

    with pytest.raises(LinkedInError, match="HTTP 422: commentary is too long"):
        await linkedin_client.publish_post("Hello")


async def test_error_without_a_readable_body_still_reports_the_status(
    linkedin: FakeLinkedIn,
) -> None:
    linkedin.overrides[("POST", "/rest/posts")] = httpx.Response(500, content=b"<html>")

    with pytest.raises(LinkedInError, match=r"failed with HTTP 500\.$"):
        await linkedin_client.publish_post("Hello")


async def test_publishing_needs_an_api_version(
    linkedin: FakeLinkedIn, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        linkedin_client, "get_settings", lambda: SimpleNamespace(linkedin_api_version="")
    )

    with pytest.raises(LinkedInError, match="LINKEDIN_API_VERSION"):
        await linkedin_client.publish_post("Hello")

    assert linkedin.requests == []


async def test_post_is_deleted_by_its_encoded_urn(linkedin: FakeLinkedIn) -> None:
    await linkedin_client.delete_post("urn:li:share:77")

    request = linkedin.requests[0]
    assert request.method == "DELETE"
    assert request.url.raw_path == b"/rest/posts/urn%3Ali%3Ashare%3A77"
    assert request.headers["X-RestLi-Method"] == "DELETE"


async def test_comment_is_sent_as_the_member(linkedin: FakeLinkedIn) -> None:
    result = await linkedin_client.create_comment("urn:li:share:77", "Well said (truly)")

    assert result == {"status": "commented", "comment_id": "55"}
    request = linkedin.requests[0]
    assert request.url.raw_path == b"/rest/socialActions/urn%3Ali%3Ashare%3A77/comments"
    assert linkedin.body(0) == {
        "actor": MEMBER_URN,
        "object": "urn:li:share:77",
        "message": {"text": "Well said (truly)"},
    }


async def test_denied_comment_names_the_feed_permission(linkedin: FakeLinkedIn) -> None:
    linkedin.overrides[
        ("POST", "/rest/socialActions/urn:li:share:77/comments")
    ] = httpx.Response(403)

    with pytest.raises(LinkedInError, match="w_member_social_feed"):
        await linkedin_client.create_comment("urn:li:share:77", "Hello")


async def test_reaction_is_sent_with_the_member_as_actor(linkedin: FakeLinkedIn) -> None:
    result = await linkedin_client.create_reaction("urn:li:ugcPost:5", ReactionType.PRAISE)

    assert result == {"status": "reacted", "reaction_type": "PRAISE"}
    request = linkedin.requests[0]
    assert request.url.raw_path == b"/rest/reactions?actor=urn%3Ali%3Aperson%3Amember-1"
    assert linkedin.body(0) == {"root": "urn:li:ugcPost:5", "reactionType": "PRAISE"}


async def test_anything_but_a_post_urn_is_refused_before_calling_linkedin(
    linkedin: FakeLinkedIn,
) -> None:
    for bad_urn in ("", "77", "urn:li:person:1", "urn:li:share:77/../../posts", "urn:li:share:x"):
        with pytest.raises(LinkedInError, match="post URN"):
            await linkedin_client.delete_post(bad_urn)
        with pytest.raises(LinkedInError, match="post URN"):
            await linkedin_client.create_comment(bad_urn, "Hello")
        with pytest.raises(LinkedInError, match="post URN"):
            await linkedin_client.create_reaction(bad_urn, ReactionType.LIKE)

    with pytest.raises(LinkedInError, match="empty"):
        await linkedin_client.create_comment("urn:li:share:77", "  ")
    assert linkedin.requests == []

