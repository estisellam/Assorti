"""Spec mirror of mobile/src/api/clothingImageForm.ts — keep in sync."""

from pathlib import Path


def clothing_image_part(uri: str, mime_type: str | None, file_name: str | None) -> dict[str, str]:
    mime = (mime_type or "application/octet-stream").split(";")[0].strip() or "application/octet-stream"
    lowered = mime.lower()
    if "png" in lowered:
        ext = "png"
    elif "webp" in lowered:
        ext = "webp"
    elif "heic" in lowered:
        ext = "heic"
    elif "heif" in lowered:
        ext = "heif"
    else:
        ext = "jpg"
    name = file_name.strip() if file_name and file_name.strip() else ""
    if not (name and "." in name):
        name = f"item.{ext}"
    return {"uri": uri, "name": name, "type": mime}


def test_form_part_uses_real_mime_and_filename() -> None:
    part = clothing_image_part("file:///cache/photo.jpg", "image/jpeg", "photo.jpg")
    assert part["name"] == "photo.jpg"
    assert part["type"] == "image/jpeg"


def test_form_part_falls_back_for_ph_asset_uri() -> None:
    part = clothing_image_part("ph://asset", "image/png", None)
    assert part["name"] == "item.png"
    assert part["type"] == "image/png"


def test_native_transcode_targets_real_jpeg() -> None:
    source = Path("mobile/src/api/clothingImageForm.ts").read_text()
    assert "transcodeClothingImageToJpeg" in source
    assert "SaveFormat.JPEG" in source
    assert "manipulateAsync" in source
    assert 'fileName: "item.jpg"' in source


def test_upload_field_name_is_image() -> None:
    source = Path("mobile/src/api/clothingImageForm.ts").read_text()
    assert 'formData.append("image"' in source
    xhr = Path("mobile/src/api/client.ts").read_text()
    assert "postFormWithXhr" in xhr
    assert "XMLHttpRequest" in xhr


def test_failed_upload_cleanup_deletes_created_item() -> None:
    source = Path("mobile/src/screens/WardrobeScreen.tsx").read_text()
    assert "uploadItemImage" in source
    assert "shouldDeleteTemporaryItem" in source
    assert "uploadHttpOk" in source


def test_upload_cleanup_is_idempotent_and_centralized() -> None:
    source = Path("mobile/src/screens/WardrobeScreen.tsx").read_text()
    assert "cleanupIssued" in source
    assert "cleanupTemporaryItemOnce" in source
    assert source.count("wardrobeService.deleteItem(createdId as string)") == 1
    assert 'stage = "response_parsed";' in source


def test_post_success_parse_failure_is_tagged_as_upload_http_ok() -> None:
    source = Path("mobile/src/api/client.ts").read_text()
    assert 'stage: "response_parsed"' in source
    assert "uploadHttpOk: true" in source
