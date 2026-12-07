from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import oauth

# OAuth route tests do not need to start the FastMCP session manager.
oauth_app = FastAPI()
oauth_app.include_router(oauth.router)


def test_oauth_start_requires_linkedin_credentials(monkeypatch) -> None:
    monkeypatch.setattr(
        oauth,
        "get_settings",
        lambda: type(
            "Settings",
            (),
            {
                "linkedin_client_id": "",
                "linkedin_client_secret": "",
            },
        )(),
    )

    with TestClient(oauth_app) as client:
        response = client.get("/oauth/linkedin/start")

    assert response.status_code == 503


def test_oauth_callback_rejects_unknown_state() -> None:
    with TestClient(oauth_app) as client:
        response = client.get(
            "/oauth/linkedin/callback",
            params={"code": "fake-code", "state": "unknown-state"},
        )

    assert response.status_code == 400

