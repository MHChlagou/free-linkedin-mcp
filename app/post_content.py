import hashlib
import re
from enum import StrEnum
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from app.config import get_settings

MAX_POST_CHARACTERS = 3000
MAX_IMAGE_ALT_TEXT_CHARACTERS = 4086
MAX_DOCUMENT_BYTES = 100 * 1024 * 1024
IMAGE_SUFFIXES = frozenset({".jpg", ".jpeg", ".png", ".gif"})
DOCUMENT_SUFFIXES = frozenset({".pdf", ".ppt", ".pptx", ".doc", ".docx"})

# Reserved characters of LinkedIn's little text format. A "#" that starts a word is a
# hashtag element and stays as written.
_RESERVED_CHARACTERS = re.compile(r"[|{}@\[\]()<>\\*_~]|#(?!\w)")


class PostVisibility(StrEnum):
    PUBLIC = "PUBLIC"
    CONNECTIONS = "CONNECTIONS"


class AttachmentKind(StrEnum):
    LINK = "link"
    IMAGE = "image"
    DOCUMENT = "document"


def validate_post_text(text: str) -> None:
    if not text.strip():
        raise ValueError("A post draft cannot be empty.")
    if len(text) > MAX_POST_CHARACTERS:
        raise ValueError(
            f"A post can contain at most {MAX_POST_CHARACTERS} characters; "
            f"this one has {len(text)}."
        )


def escape_little_text(text: str) -> str:
    """Escape plain text for the Posts API commentary field."""
    return _RESERVED_CHARACTERS.sub(lambda match: "\\" + match.group(0), text)


def build_link_attachment(url: str, title: str, description: str = "") -> dict[str, Any]:
    parts = urlsplit(url.strip())
    if parts.scheme not in {"http", "https"} or not parts.netloc:
        raise ValueError("The link must be a full http or https URL.")
    if not title.strip():
        raise ValueError("A link needs a title. LinkedIn does not read it from the page.")
    return {
        "kind": AttachmentKind.LINK.value,
        "url": url.strip(),
        "title": title.strip(),
        "description": description.strip(),
    }


def build_image_attachment(file_name: str, alt_text: str = "") -> dict[str, Any]:
    if len(alt_text) > MAX_IMAGE_ALT_TEXT_CHARACTERS:
        raise ValueError(
            f"Image alt text can contain at most {MAX_IMAGE_ALT_TEXT_CHARACTERS} characters."
        )
    path = resolve_media_file(file_name, IMAGE_SUFFIXES)
    return {
        "kind": AttachmentKind.IMAGE.value,
        "file_name": file_name,
        "sha256": file_sha256(path),
        "alt_text": alt_text.strip(),
    }


def build_document_attachment(file_name: str, title: str) -> dict[str, Any]:
    if not title.strip():
        raise ValueError("A document needs a title.")
    path = resolve_media_file(file_name, DOCUMENT_SUFFIXES)
    size_bytes = path.stat().st_size
    if size_bytes > MAX_DOCUMENT_BYTES:
        raise ValueError("LinkedIn accepts documents of at most 100 MB.")
    return {
        "kind": AttachmentKind.DOCUMENT.value,
        "file_name": file_name,
        "sha256": file_sha256(path),
        "title": title.strip(),
    }


def resolve_media_file(file_name: str, allowed_suffixes: frozenset[str]) -> Path:
    """Return the path of a file in the media directory, refusing anything outside it."""
    media_dir = Path(get_settings().media_dir).resolve()
    path = (media_dir / file_name).resolve()
    if not path.is_relative_to(media_dir):
        raise ValueError("Attachments must be files inside the media directory.")
    if path.suffix.lower() not in allowed_suffixes:
        allowed = ", ".join(sorted(allowed_suffixes))
        raise ValueError(f"Unsupported file type. Allowed types: {allowed}.")
    if not path.is_file():
        raise ValueError(f"No file named {file_name} in the media directory ({media_dir}).")
    return path


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as media_file:
        for chunk in iter(lambda: media_file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_attachment_file(attachment: dict[str, Any]) -> bytes:
    """Read an attached file, refusing it if it changed after it was attached."""
    suffixes = (
        IMAGE_SUFFIXES if attachment["kind"] == AttachmentKind.IMAGE else DOCUMENT_SUFFIXES
    )
    content = resolve_media_file(attachment["file_name"], suffixes).read_bytes()
    if hashlib.sha256(content).hexdigest() != attachment["sha256"]:
        raise ValueError(
            "The attached file changed after it was attached. Attach it again and "
            "have the draft approved again."
        )
    return content
