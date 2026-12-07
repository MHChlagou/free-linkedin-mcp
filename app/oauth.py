import secrets
import time
from typing import Any
from urllib.parse import urlencode

import httpx
from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import JSONResponse, RedirectResponse

from app.config import get_settings
from app.token_store import save_tokens

router = APIRouter(prefix="/oauth/linkedin", tags=["linkedin-oauth"])
_pending_states: dict[str, float] = {}

AUTHORIZATION_URL = "https://www.linkedin.com/oauth/v2/authorization"
TOKEN_URL = "https://www.linkedin.com/oauth/v2/accessToken"
USERINFO_URL = "https://api.linkedin.com/v2/userinfo"


def _granted_scopes(token_data: dict[str, Any]) -> list[str] | None:
    scope = token_data.get("scope")
    if not isinstance(scope, str):
        return None
    return scope.replace(",", " ").split()


@router.get("/start")
async def start_linkedin_authorization() -> RedirectResponse:
    settings = get_settings()
    if not settings.linkedin_client_id or not settings.linkedin_client_secret:
        raise HTTPException(
            status_code=503,
            detail="Configure LINKEDIN_CLIENT_ID and LINKEDIN_CLIENT_SECRET first.",
        )
    if len(settings.app_secret_key) < 32:
        raise HTTPException(
            status_code=503,
            detail="Set APP_SECRET_KEY to a random value of at least 32 characters.",
        )

    now = time.time()
    for pending_state, expiry in list(_pending_states.items()):
        if expiry < now:
            del _pending_states[pending_state]

    state = secrets.token_urlsafe(32)
    _pending_states[state] = now + 600
    parameters = {
        "response_type": "code",
        "client_id": settings.linkedin_client_id,
        "redirect_uri": settings.linkedin_redirect_uri,
        "state": state,
        "scope": " ".join(settings.scopes),
    }
    response = RedirectResponse(
        f"{AUTHORIZATION_URL}?{urlencode(parameters)}",
        status_code=302,
    )
    response.set_cookie(
        "linkedin_oauth_state",
        state,
        max_age=600,
        path="/oauth/linkedin",
        secure=settings.linkedin_redirect_uri.startswith("https://"),
        httponly=True,
        samesite="lax",
    )
    return response


@router.get("/callback")
async def linkedin_callback(
    request: Request,
    code: str | None = Query(default=None),
    state: str | None = Query(default=None),
    error: str | None = Query(default=None),
    error_description: str | None = Query(default=None),
) -> JSONResponse:
    if error:
        raise HTTPException(
            status_code=400,
            detail=f"LinkedIn authorization failed: {error_description or error}",
        )
    if not code or not state:
        raise HTTPException(status_code=400, detail="Missing OAuth code or state.")

    cookie_state = request.cookies.get("linkedin_oauth_state")
    if not cookie_state or not secrets.compare_digest(cookie_state, state):
        raise HTTPException(status_code=400, detail="OAuth state cookie validation failed.")

    expires_at = _pending_states.pop(state, None)
    if expires_at is None or expires_at < time.time():
        raise HTTPException(status_code=400, detail="Invalid or expired OAuth state.")

    settings = get_settings()
    token_payload = {
        "grant_type": "authorization_code",
        "code": code,
        "redirect_uri": settings.linkedin_redirect_uri,
        "client_id": settings.linkedin_client_id,
        "client_secret": settings.linkedin_client_secret,
    }

    async with httpx.AsyncClient(timeout=20) as client:
        token_response = await client.post(TOKEN_URL, data=token_payload)
        if token_response.is_error:
            raise HTTPException(
                status_code=502,
                detail=(
                    "LinkedIn token exchange failed. Check the app credentials "
                    "and redirect URI."
                ),
            )
        token_data = token_response.json()
        access_token = token_data.get("access_token")
        if not access_token:
            raise HTTPException(status_code=502, detail="LinkedIn did not return an access token.")

        userinfo_response = await client.get(
            USERINFO_URL,
            headers={"Authorization": f"Bearer {access_token}"},
        )
        if userinfo_response.is_error:
            raise HTTPException(
                status_code=502,
                detail="Access token received, but LinkedIn profile lookup failed.",
            )
        userinfo = userinfo_response.json()

    token_data["expires_at"] = int(time.time()) + int(token_data.get("expires_in", 0))
    token_data["userinfo"] = userinfo
    save_tokens(token_data)

    response = JSONResponse(
        {
            "status": "connected",
            "name": userinfo.get("name"),
            "email": userinfo.get("email"),
            "member_id": userinfo.get("sub"),
            "requested_scopes": settings.scopes,
            "granted_scopes": _granted_scopes(token_data),
            "message": (
                "LinkedIn OAuth completed. Credentials were stored encrypted on this machine."
            ),
        }
    )
    response.delete_cookie("linkedin_oauth_state", path="/oauth/linkedin")
    return response
