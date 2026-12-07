from pathlib import Path

import pytest

from app import post_content
from app.post_content import (
    MAX_POST_CHARACTERS,
    build_document_attachment,
    build_image_attachment,
    build_images_attachment,
    build_link_attachment,
    escape_little_text,
    read_attachment_file,
    validate_post_text,
)


def test_reserved_characters_are_escaped() -> None:
    assert escape_little_text("Shipped (finally) [v2] *now*") == (
        r"Shipped \(finally\) \[v2\] \*now\*"
    )
    assert escape_little_text(r"a\b {c} <d> e|f g_h ~i @me") == (
        r"a\\b \{c\} \<d\> e\|f g\_h \~i \@me"
    )


def test_hashtags_are_kept_and_other_hash_signs_are_escaped() -> None:
    assert escape_little_text("Learning #python and #AI") == "Learning #python and #AI"
    assert escape_little_text("C# is # 1") == r"C\# is \# 1"


def test_plain_text_is_left_unchanged() -> None:
    assert escape_little_text("") == ""
    assert escape_little_text("Hello, world! 100% done.") == "Hello, world! 100% done."


def test_post_text_must_not_be_empty_or_too_long() -> None:
    validate_post_text("x" * MAX_POST_CHARACTERS)

    with pytest.raises(ValueError, match="empty"):
        validate_post_text("   ")
    with pytest.raises(ValueError, match="at most 3000"):
        validate_post_text("x" * (MAX_POST_CHARACTERS + 1))


def test_link_attachment_needs_a_web_url_and_a_title() -> None:
    assert build_link_attachment(" https://example.com/a ", "Title") == {
        "kind": "link",
        "url": "https://example.com/a",
        "title": "Title",
        "description": "",
    }

    for url in ("example.com", "ftp://example.com/a", "file:///etc/passwd", "https://"):
        with pytest.raises(ValueError, match="http"):
            build_link_attachment(url, "Title")
    with pytest.raises(ValueError, match="title"):
        build_link_attachment("https://example.com", "  ")


def test_link_thumbnail_is_an_image_from_the_media_directory(media_dir: Path) -> None:
    (media_dir / "preview.png").write_bytes(b"thumbnail-bytes")
    (media_dir / "deck.pdf").write_bytes(b"pdf")

    attachment = build_link_attachment("https://example.com/a", "Title", "", "preview.png")

    assert attachment["thumbnail"]["file_name"] == "preview.png"
    assert read_attachment_file(attachment["thumbnail"]) == b"thumbnail-bytes"
    with pytest.raises(ValueError, match="Unsupported file type"):
        build_link_attachment("https://example.com/a", "Title", "", "deck.pdf")
    with pytest.raises(ValueError, match="inside the media directory"):
        build_link_attachment("https://example.com/a", "Title", "", "../preview.png")


def test_changed_link_thumbnail_is_refused(media_dir: Path) -> None:
    (media_dir / "preview.png").write_bytes(b"reviewed")
    attachment = build_link_attachment("https://example.com/a", "Title", "", "preview.png")

    (media_dir / "preview.png").write_bytes(b"swapped")

    with pytest.raises(ValueError, match="changed after it was attached"):
        read_attachment_file(attachment["thumbnail"])


def test_images_attachment_keeps_the_order_and_records_each_hash(media_dir: Path) -> None:
    (media_dir / "one.png").write_bytes(b"first")
    (media_dir / "two.jpg").write_bytes(b"second")

    attachment = build_images_attachment([("two.jpg", " Second "), ("one.png", "")])

    assert attachment["kind"] == "images"
    assert [image["file_name"] for image in attachment["images"]] == ["two.jpg", "one.png"]
    assert [image["alt_text"] for image in attachment["images"]] == ["Second", ""]
    assert [read_attachment_file(image) for image in attachment["images"]] == [
        b"second",
        b"first",
    ]


@pytest.mark.parametrize("image_count", [0, 1, 21])
def test_images_attachment_needs_2_to_20_images(media_dir: Path, image_count: int) -> None:
    (media_dir / "one.png").write_bytes(b"first")

    with pytest.raises(ValueError, match=f"2 to 20 images; {image_count} were given"):
        build_images_attachment([("one.png", "")] * image_count)


def test_images_attachment_accepts_20_images_and_checks_every_file(media_dir: Path) -> None:
    (media_dir / "one.png").write_bytes(b"first")
    (media_dir / "notes.pdf").write_bytes(b"pdf")

    assert len(build_images_attachment([("one.png", "")] * 20)["images"]) == 20
    with pytest.raises(ValueError, match="Unsupported file type"):
        build_images_attachment([("one.png", ""), ("notes.pdf", "")])
    with pytest.raises(ValueError, match="No file named missing.png"):
        build_images_attachment([("one.png", ""), ("missing.png", "")])
    with pytest.raises(ValueError, match="alt text"):
        build_images_attachment([("one.png", ""), ("one.png", "a" * 4087)])


def test_image_attachment_records_the_file_hash(media_dir: Path) -> None:
    (media_dir / "photo.PNG").write_bytes(b"image-bytes")

    attachment = build_image_attachment("photo.PNG", "A photo")

    assert attachment["kind"] == "image"
    assert attachment["alt_text"] == "A photo"
    assert read_attachment_file(attachment) == b"image-bytes"


def test_attachment_must_be_an_allowed_file_inside_the_media_directory(
    media_dir: Path,
) -> None:
    (media_dir.parent / "secret.png").write_bytes(b"outside")
    (media_dir / "notes.txt").write_bytes(b"text")
    (media_dir / "slides.pdf").write_bytes(b"pdf")

    with pytest.raises(ValueError, match="inside the media directory"):
        build_image_attachment("../secret.png")
    with pytest.raises(ValueError, match="inside the media directory"):
        build_image_attachment(str(media_dir.parent / "secret.png"))
    with pytest.raises(ValueError, match="Unsupported file type"):
        build_image_attachment("notes.txt")
    with pytest.raises(ValueError, match="Unsupported file type"):
        build_image_attachment("slides.pdf")
    with pytest.raises(ValueError, match="No file named"):
        build_image_attachment("missing.png")


def test_symlink_out_of_the_media_directory_is_refused(media_dir: Path) -> None:
    outside = media_dir.parent / "outside.png"
    outside.write_bytes(b"outside")
    (media_dir / "link.png").symlink_to(outside)

    with pytest.raises(ValueError, match="inside the media directory"):
        build_image_attachment("link.png")


def test_document_attachment_needs_a_title_and_a_size_within_the_limit(
    media_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (media_dir / "slides.pdf").write_bytes(b"0123456789")

    assert build_document_attachment("slides.pdf", "Slides")["title"] == "Slides"
    with pytest.raises(ValueError, match="title"):
        build_document_attachment("slides.pdf", " ")

    monkeypatch.setattr(post_content, "MAX_DOCUMENT_BYTES", 5)
    with pytest.raises(ValueError, match="100 MB"):
        build_document_attachment("slides.pdf", "Slides")


def test_file_changed_after_attaching_is_refused(media_dir: Path) -> None:
    (media_dir / "photo.png").write_bytes(b"reviewed")
    attachment = build_image_attachment("photo.png")

    (media_dir / "photo.png").write_bytes(b"swapped")

    with pytest.raises(ValueError, match="changed after it was attached"):
        read_attachment_file(attachment)
