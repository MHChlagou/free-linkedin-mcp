import asyncio
import re
import time
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any
from urllib.parse import quote, urlsplit

import httpx

from app.config import get_settings
from app.post_content import AttachmentKind, escape_little_text, read_attachment_file
from app.token_store import granted_scopes, load_tokens

USERINFO_URL = "https://api.linkedin.com/v2/userinfo"
POSTS_URL = "https://api.linkedin.com/rest/posts"
IMAGES_URL = "https://api.linkedin.com/rest/images"
DOCUMENTS_URL = "https://api.linkedin.com/rest/documents"
SOCIAL_ACTIONS_URL = "https://api.linkedin.com/rest/socialActions"
REACTIONS_URL = "https://api.linkedin.com/rest/reactions"

POST_PERMISSION = "w_member_social"
SOCIAL_FEED_PERMISSION = "w_member_social_feed"

EXPIRY_MARGIN_SECONDS = 60
REQUEST_TIMEOUT_SECONDS = 30
UPLOAD_TIMEOUT = httpx.Timeout(REQUEST_TIMEOUT_SECONDS, write=300)
MAX_ERROR_DETAIL_CHARACTERS = 300

_POST_URN = re.compile(r"urn:li:(share|ugcPost|activity):\d+")


class LinkedInError(RuntimeError):
    pass


class ReactionType(StrEnum):
    LIKE = "LIKE"
    PRAISE = "PRAISE"
    EMPATHY = "EMPATHY"
    INTEREST = "INTEREST"
    APPRECIATION = "APPRECIATION"
    ENTERTAINMENT = "ENTERTAINMENT"


def _is_api_version_configured() -> bool:
    return re.fullmatch(r"\d{6}", get_settings().linkedin_api_version) is not None


def _is_expired(tokens: dict[str, Any]) -> bool:
    expires_at = int(tokens.get("expires_at", 0))
    return bool(expires_at) and expires_at <= int(time.time()) + EXPIRY_MARGIN_SECONDS


def _access_token() -> tuple[str, dict[str, Any]]:
    tokens = load_tokens()
    if not tokens or not tokens.get("access_token"):
        raise LinkedInError("LinkedIn is not connected. Visit /oauth/linkedin/start.")
    if _is_expired(tokens):
        raise LinkedInError(
            "LinkedIn access token is expired or about to expire. "
            "Reconnect at /oauth/linkedin/start."
        )
    return str(tokens["access_token"]), tokens


def _member_urn(tokens: dict[str, Any]) -> str:
    member_id = (tokens.get("userinfo") or {}).get("sub")
    if not member_id:
        raise LinkedInError("LinkedIn member identifier is missing. Reconnect the account.")
    return f"urn:li:person:{member_id}"


def _rest_session() -> tuple[dict[str, str], str]:
    """Return the headers for a versioned REST call and the URN of the connected member."""
    if not _is_api_version_configured():
        raise LinkedInError(
            "Set LINKEDIN_API_VERSION to a currently supported LinkedIn API version "
            "in YYYYMM format."
        )
    access_token, tokens = _access_token()
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json",
        "LinkedIn-Version": get_settings().linkedin_api_version,
        "X-Restli-Protocol-Version": "2.0.0",
    }
    return headers, _member_urn(tokens)


def _error_detail(response: httpx.Response) -> str:
    try:
        message = response.json().get("message", "")
    except (ValueError, AttributeError):
        return ""
    return str(message)[:MAX_ERROR_DETAIL_CHARACTERS]


def _raise_for_error(response: httpx.Response, action: str, permission: str) -> None:
    if not response.is_error:
        return
    if response.status_code == 401:
        raise LinkedInError("LinkedIn rejected the token. Reconnect the account.")
    if response.status_code == 403:
        raise LinkedInError(
            f"LinkedIn denied {action}. Check that the app has the {permission} permission "
            "and that it is listed in LINKEDIN_SCOPES."
        )
    detail = _error_detail(response)
    suffix = f": {detail}" if detail else "."
    raise LinkedInError(f"LinkedIn {action} failed with HTTP {response.status_code}{suffix}")


def _require_linkedin_upload_url(upload_url: str) -> None:
    """The upload carries the access token, so it must only go to LinkedIn over TLS."""
    parts = urlsplit(upload_url)
    host = parts.hostname or ""
    if parts.scheme != "https" or not (host == "linkedin.com" or host.endswith(".linkedin.com")):
        raise LinkedInError("LinkedIn returned an upload location outside linkedin.com.")


def _require_post_urn(post_urn: str) -> None:
    if not _POST_URN.fullmatch(post_urn):
        raise LinkedInError(
            "Expected a LinkedIn post URN such as urn:li:share:123 or urn:li:ugcPost:123."
        )


def connection_status() -> dict[str, Any]:
    tokens = load_tokens()
    if not tokens or not tokens.get("access_token"):
        return {"status": "not_connected", "next_step": "Visit /oauth/linkedin/start."}
    expires_at = int(tokens.get("expires_at", 0))
    seconds_left = expires_at - int(time.time())
    return {
        "status": "expired" if _is_expired(tokens) else "connected",
        "expires_at": datetime.fromtimestamp(expires_at, UTC).isoformat() if expires_at else None,
        "days_until_expiry": max(0, seconds_left // 86400) if expires_at else None,
        "member_name": (tokens.get("userinfo") or {}).get("name"),
        "granted_scopes": granted_scopes(tokens),
        "is_api_version_configured": _is_api_version_configured(),
    }


async def get_profile() -> dict[str, Any]:
    access_token, _ = _access_token()
    async with httpx.AsyncClient(timeout=20) as client:
        response = await client.get(
            USERINFO_URL,
            headers={"Authorization": f"Bearer {access_token}"},
        )
    if response.status_code == 401:
        raise LinkedInError("LinkedIn rejected the token. Reconnect the account.")
    if response.is_error:
        raise LinkedInError("LinkedIn profile request failed.")
    return response.json()


async def _upload_media(
    client: httpx.AsyncClient,
    headers: dict[str, str],
    owner_urn: str,
    media: dict[str, Any],
) -> str:
    """Upload a document attachment or a recorded image and return its LinkedIn URN."""
    is_document = media.get("kind") == AttachmentKind.DOCUMENT
    upload_api_url = DOCUMENTS_URL if is_document else IMAGES_URL
    urn_field = "document" if is_document else "image"
    content = await asyncio.to_thread(read_attachment_file, media)

    response = await client.post(
        f"{upload_api_url}?action=initializeUpload",
        json={"initializeUploadRequest": {"owner": owner_urn}},
        headers=headers,
    )
    _raise_for_error(response, f"{urn_field} upload", POST_PERMISSION)
    upload = response.json().get("value") or {}
    upload_url = upload.get("uploadUrl")
    media_urn = upload.get(urn_field)
    if not upload_url or not media_urn:
        raise LinkedInError(f"LinkedIn did not return an upload location for the {urn_field}.")
    _require_linkedin_upload_url(upload_url)

    upload_response = await client.put(
        upload_url,
        content=content,
        headers={"Authorization": headers["Authorization"]},
        timeout=UPLOAD_TIMEOUT,
    )
    _raise_for_error(upload_response, f"{urn_field} upload", POST_PERMISSION)
    return str(media_urn)


async def _uploaded_image(
    client: httpx.AsyncClient,
    headers: dict[str, str],
    author_urn: str,
    image: dict[str, Any],
) -> dict[str, str]:
    uploaded = {"id": await _upload_media(client, headers, author_urn, image)}
    if image["alt_text"]:
        uploaded["altText"] = image["alt_text"]
    return uploaded


async def _post_content(
    client: httpx.AsyncClient,
    headers: dict[str, str],
    author_urn: str,
    attachment: dict[str, Any] | None,
) -> dict[str, Any] | None:
    if attachment is None:
        return None
    if attachment["kind"] == AttachmentKind.LINK:
        article = {"source": attachment["url"], "title": attachment["title"]}
        if attachment["description"]:
            article["description"] = attachment["description"]
        thumbnail = attachment.get("thumbnail")
        if thumbnail:
            article["thumbnail"] = await _upload_media(client, headers, author_urn, thumbnail)
        return {"article": article}
    if attachment["kind"] == AttachmentKind.IMAGES:
        # One after the other, so the images keep their order and one failure stops the rest.
        images = [
            await _uploaded_image(client, headers, author_urn, image)
            for image in attachment["images"]
        ]
        return {"multiImage": {"images": images}}
    if attachment["kind"] == AttachmentKind.IMAGE:
        return {"media": await _uploaded_image(client, headers, author_urn, attachment)}

    document_urn = await _upload_media(client, headers, author_urn, attachment)
    return {"media": {"id": document_urn, "title": attachment["title"]}}


async def publish_post(
    text: str,
    visibility: str = "PUBLIC",
    attachment: dict[str, Any] | None = None,
) -> dict[str, str]:
    headers, author_urn = _rest_session()
    if not text.strip():
        raise LinkedInError("Post text cannot be empty.")

    payload: dict[str, Any] = {
        "author": author_urn,
        "commentary": escape_little_text(text),
        "visibility": visibility,
        "distribution": {
            "feedDistribution": "MAIN_FEED",
            "targetEntities": [],
            "thirdPartyDistributionChannels": [],
        },
        "lifecycleState": "PUBLISHED",
        "isReshareDisabledByAuthor": False,
    }
    async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT_SECONDS) as client:
        content = await _post_content(client, headers, author_urn, attachment)
        if content is not None:
            payload["content"] = content
        response = await client.post(POSTS_URL, json=payload, headers=headers)
    _raise_for_error(response, "post creation", POST_PERMISSION)

    post_id = response.headers.get("x-restli-id", "")
    if not post_id and response.content:
        try:
            post_id = str(response.json().get("id", ""))
        except ValueError:
            post_id = ""
    return {"status": "published", "linkedin_post_id": post_id}


async def delete_post(post_urn: str) -> None:
    _require_post_urn(post_urn)
    headers, _ = _rest_session()
    async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT_SECONDS) as client:
        response = await client.delete(
            f"{POSTS_URL}/{quote(post_urn, safe='')}",
            headers={**headers, "X-RestLi-Method": "DELETE"},
        )
    _raise_for_error(response, "post deletion", POST_PERMISSION)


async def create_comment(post_urn: str, text: str) -> dict[str, str]:
    _require_post_urn(post_urn)
    if not text.strip():
        raise LinkedInError("Comment text cannot be empty.")
    headers, actor_urn = _rest_session()
    async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT_SECONDS) as client:
        response = await client.post(
            f"{SOCIAL_ACTIONS_URL}/{quote(post_urn, safe='')}/comments",
            json={"actor": actor_urn, "object": post_urn, "message": {"text": text}},
            headers=headers,
        )
    _raise_for_error(response, "comment creation", SOCIAL_FEED_PERMISSION)
    return {"status": "commented", "comment_id": response.headers.get("x-restli-id", "")}


async def create_reaction(post_urn: str, reaction_type: ReactionType) -> dict[str, str]:
    _require_post_urn(post_urn)
    headers, actor_urn = _rest_session()
    async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT_SECONDS) as client:
        response = await client.post(
            f"{REACTIONS_URL}?actor={quote(actor_urn, safe='')}",
            json={"root": post_urn, "reactionType": reaction_type.value},
            headers=headers,
        )
    _raise_for_error(response, "reaction creation", SOCIAL_FEED_PERMISSION)
    return {"status": "reacted", "reaction_type": reaction_type.value}
