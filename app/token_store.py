import base64
import hashlib
import json
import os
from pathlib import Path
from typing import Any

from cryptography.fernet import Fernet, InvalidToken

from app.config import get_settings


class TokenStoreError(RuntimeError):
    pass


def _cipher() -> Fernet:
    secret = get_settings().app_secret_key
    if len(secret) < 32:
        raise TokenStoreError("APP_SECRET_KEY must contain at least 32 characters.")
    key = base64.urlsafe_b64encode(hashlib.sha256(secret.encode("utf-8")).digest())
    return Fernet(key)


def _path() -> Path:
    return Path(get_settings().token_store_path)


def save_tokens(tokens: dict[str, Any]) -> None:
    path = _path()
    path.parent.mkdir(parents=True, exist_ok=True)
    encrypted = _cipher().encrypt(json.dumps(tokens).encode("utf-8"))
    temporary_path = path.with_suffix(path.suffix + ".tmp")
    file_descriptor = os.open(temporary_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        with os.fdopen(file_descriptor, "wb") as token_file:
            token_file.write(encrypted)
            token_file.flush()
            os.fsync(token_file.fileno())
        os.replace(temporary_path, path)
        os.chmod(path, 0o600)
    finally:
        if temporary_path.exists():
            temporary_path.unlink()


def load_tokens() -> dict[str, Any] | None:
    path = _path()
    if not path.exists():
        return None
    try:
        decrypted = _cipher().decrypt(path.read_bytes())
        value = json.loads(decrypted)
    except (InvalidToken, json.JSONDecodeError, OSError) as exc:
        raise TokenStoreError("Stored LinkedIn credentials cannot be decrypted.") from exc
    if not isinstance(value, dict):
        raise TokenStoreError("Stored LinkedIn credentials have an invalid format.")
    return value


def granted_scopes(tokens: dict[str, Any]) -> list[str] | None:
    """Return the scopes LinkedIn reported for the token, or None if it reported none."""
    scope = tokens.get("scope")
    if not isinstance(scope, str):
        return None
    return scope.replace(",", " ").split()


def delete_tokens() -> None:
    path = _path()
    if path.exists():
        path.unlink()
