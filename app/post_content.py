import hashlib
import re
from collections.abc import Sequence
from enum import StrEnum
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from app.config import get_settings

MAX_POST_CHARACTERS = 3000
MAX_IMAGE_ALT_TEXT_CHARACTERS = 4086
MIN_IMAGES_IN_MULTI_IMAGE_POST = 2
MAX_IMAGES_IN_MULTI_IMAGE_POST = 20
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
    IMAGES = "images"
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


def build_link_attachment(
    url: str, title: str, description: str = "", thumbnail_file_name: str = ""
) -> dict[str, Any]:
    parts = urlsplit(url.strip())
    if parts.scheme not in {"http", "https"} or not parts.netloc:
        raise ValueError("The link must be a full http or https URL.")
    if not title.strip():
        raise ValueError("A link needs a title. LinkedIn does not read it from the page.")
    attachment: dict[str, Any] = {
        "kind": AttachmentKind.LINK.value,
        "url": url.strip(),
        "title": title.strip(),
        "description": description.strip(),
    }
    if thumbnail_file_name:
        thumbnail_path = resolve_media_file(thumbnail_file_name, IMAGE_SUFFIXES)
        attachment["thumbnail"] = {
            "file_name": thumbnail_file_name,
            "sha256": file_sha256(thumbnail_path),
        }
    return attachment


def _image_file(file_name: str, alt_text: str) -> dict[str, str]:
    if len(alt_text) > MAX_IMAGE_ALT_TEXT_CHARACTERS:
        raise ValueError(
            f"Image alt text can contain at most {MAX_IMAGE_ALT_TEXT_CHARACTERS} characters."
        )
    path = resolve_media_file(file_name, IMAGE_SUFFIXES)
    return {"file_name": file_name, "sha256": file_sha256(path), "alt_text": alt_text.strip()}


def build_image_attachment(file_name: str, alt_text: str = "") -> dict[str, Any]:
    return {"kind": AttachmentKind.IMAGE.value, **_image_file(file_name, alt_text)}


def build_images_attachment(images: Sequence[tuple[str, str]]) -> dict[str, Any]:
    """Build a multi-image attachment from (file name, alt text) pairs, in display order."""
    if not MIN_IMAGES_IN_MULTI_IMAGE_POST <= len(images) <= MAX_IMAGES_IN_MULTI_IMAGE_POST:
        raise ValueError(
            f"A multi-image post needs {MIN_IMAGES_IN_MULTI_IMAGE_POST} to "
            f"{MAX_IMAGES_IN_MULTI_IMAGE_POST} images; {len(images)} were given. "
            "Attach a single image with attach_image_to_draft."
        )
    return {
        "kind": AttachmentKind.IMAGES.value,
        "images": [_image_file(file_name, alt_text) for file_name, alt_text in images],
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


def read_attachment_file(media: dict[str, Any]) -> bytes:
    """Read an attached file, refusing it if it changed after it was attached.

    Takes a document attachment, or any recorded image: a single-image attachment, one
    image of a multi-image attachment or a link thumbnail.
    """
    suffixes = (
        DOCUMENT_SUFFIXES if media.get("kind") == AttachmentKind.DOCUMENT else IMAGE_SUFFIXES
    )
    content = resolve_media_file(media["file_name"], suffixes).read_bytes()
    if hashlib.sha256(content).hexdigest() != media["sha256"]:
        raise ValueError(
            "The attached file changed after it was attached. Attach it again and "
            "have the draft approved again."
        )
    return content
