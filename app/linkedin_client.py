import re
import time
from typing import Any

import httpx
from fastapi import HTTPException

from app.config import get_settings
from app.token_store import load_tokens

USERINFO_URL = "https://api.linkedin.com/v2/userinfo"
POSTS_URL = "https://api.linkedin.com/rest/posts"


def _access_token() -> tuple[str, dict[str, Any]]:
    tokens = load_tokens()
    if not tokens or not tokens.get("access_token"):
        raise HTTPException(
            status_code=401,
            detail="LinkedIn is not connected. Visit /oauth/linkedin/start.",
        )
    expires_at = int(tokens.get("expires_at", 0))
    if expires_at and expires_at <= int(time.time()) + 60:
        raise HTTPException(
            status_code=401,
            detail=(
                "LinkedIn access token is expired or about to expire. "
                "Reconnect at /oauth/linkedin/start."
            ),
        )
    return str(tokens["access_token"]), tokens


async def get_profile() -> dict[str, Any]:
    access_token, _ = _access_token()
    async with httpx.AsyncClient(timeout=20) as client:
        response = await client.get(
            USERINFO_URL,
            headers={"Authorization": f"Bearer {access_token}"},
        )
    if response.status_code == 401:
        raise HTTPException(
            status_code=401,
            detail="LinkedIn rejected the token. Reconnect the account.",
        )
    if response.is_error:
        raise HTTPException(status_code=502, detail="LinkedIn profile request failed.")
    return response.json()


async def publish_text_post(text: str) -> dict[str, str]:
    settings = get_settings()
    if not re.fullmatch(r"\d{6}", settings.linkedin_api_version):
        raise HTTPException(
            status_code=503,
            detail=(
                "Set LINKEDIN_API_VERSION to a currently supported LinkedIn API version "
                "in YYYYMM format."
            ),
        )
    access_token, tokens = _access_token()
    userinfo = tokens.get("userinfo") or {}
    member_id = userinfo.get("sub")
    if not member_id:
        raise HTTPException(
            status_code=400,
            detail="LinkedIn member identifier is missing. Reconnect the account.",
        )
    if not text.strip():
        raise HTTPException(status_code=400, detail="Post text cannot be empty.")

    payload = {
        "author": f"urn:li:person:{member_id}",
        "commentary": text,
        "visibility": "PUBLIC",
        "distribution": {
            "feedDistribution": "MAIN_FEED",
            "targetEntities": [],
            "thirdPartyDistributionChannels": [],
        },
        "lifecycleState": "PUBLISHED",
        "isReshareDisabledByAuthor": False,
    }
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json",
        "LinkedIn-Version": settings.linkedin_api_version,
        "X-Restli-Protocol-Version": "2.0.0",
    }
    async with httpx.AsyncClient(timeout=30) as client:
        response = await client.post(POSTS_URL, json=payload, headers=headers)

    if response.status_code == 401:
        raise HTTPException(status_code=401, detail="LinkedIn rejected the publishing token.")
    if response.status_code == 403:
        raise HTTPException(
            status_code=403,
            detail=(
                "LinkedIn denied post creation. Check the w_member_social permission "
                "and app access."
            ),
        )
    if response.is_error:
        raise HTTPException(
            status_code=502,
            detail=f"LinkedIn post creation failed with HTTP {response.status_code}.",
        )

    post_id = response.headers.get("x-restli-id", "")
    if not post_id and response.content:
        try:
            post_id = str(response.json().get("id", ""))
        except ValueError:
            post_id = ""
    return {"status": "published", "linkedin_post_id": post_id}
