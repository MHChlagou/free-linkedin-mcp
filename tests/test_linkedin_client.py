import time

import pytest

from app import linkedin_client
from app.linkedin_client import LinkedInError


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
