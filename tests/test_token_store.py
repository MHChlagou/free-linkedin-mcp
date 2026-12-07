from types import SimpleNamespace

import pytest

from app import token_store


def test_tokens_are_encrypted_at_rest(
    tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    token_path = tmp_path / "tokens.enc"
    monkeypatch.setattr(
        token_store,
        "get_settings",
        lambda: SimpleNamespace(
            app_secret_key="test-secret-key-with-at-least-thirty-two-characters",
            token_store_path=str(token_path),
        ),
    )

    token_store.save_tokens({"access_token": "do-not-store-this-in-plain-text"})
    stored_bytes = token_path.read_bytes()

    assert b"do-not-store-this-in-plain-text" not in stored_bytes
    assert token_store.load_tokens() == {
        "access_token": "do-not-store-this-in-plain-text"
    }


def test_token_store_rejects_short_encryption_key(
    tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        token_store,
        "get_settings",
        lambda: SimpleNamespace(
            app_secret_key="short",
            token_store_path=str(tmp_path / "tokens.enc"),
        ),
    )

    with pytest.raises(token_store.TokenStoreError):
        token_store.save_tokens({"access_token": "secret"})


def test_granted_scopes_come_from_the_token_response() -> None:
    assert token_store.granted_scopes({"scope": "email,openid,profile"}) == [
        "email",
        "openid",
        "profile",
    ]
    assert token_store.granted_scopes({"scope": "openid profile"}) == ["openid", "profile"]
    assert token_store.granted_scopes({"scope": ""}) == []


def test_granted_scopes_are_unknown_when_linkedin_omits_them() -> None:
    assert token_store.granted_scopes({"access_token": "fake-token"}) is None
