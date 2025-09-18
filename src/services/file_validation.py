from __future__ import annotations

from typing import Tuple

from fastapi import UploadFile


def _read_head(file: UploadFile, length: int = 512) -> bytes:
    pos = file.file.tell()
    try:
        file.file.seek(0)
        head = file.file.read(length)
    finally:
        file.file.seek(pos)
    return head


def detect_mime_ext(file: UploadFile) -> Tuple[str, str]:
    """Best-effort MIME and extension detection using magic signatures.

    Supported:
    - PDF (%PDF-)
    - PNG (89 50 4E 47 0D 0A 1A 0A)
    - JPEG (FF D8 FF ...)
    - HEIC/HEIF (ISO BMFF 'ftyp' with brand heic/heif/heix/hevc/mif1)
    """
    head = _read_head(file)
    # PDF
    if head.startswith(b"%PDF-"):
        return "application/pdf", "pdf"
    # PNG
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png", "png"
    # JPEG
    if len(head) >= 3 and head[0:3] == b"\xFF\xD8\xFF":
        return "image/jpeg", "jpg"
    # HEIC/HEIF family (ISO BMFF)
    if len(head) >= 12 and head[4:8] == b"ftyp":
        brand = head[8:12]
        if brand in (b"heic", b"heif", b"heix", b"hevc", b"mif1", b"heis"):
            return "image/heic", "heic"

    # Fallback to declared content type minimally
    # This is not trusted for allow decision, but provides a value.
    ctype = file.content_type or "application/octet-stream"
    return ctype, "bin"


def ensure_allowed(file: UploadFile, allowed_mimes: set[str]) -> str:
    """Validate by signature and return a safe extension to use for storage.

    Raises ValueError if not allowed.
    """
    mime, ext = detect_mime_ext(file)
    if mime not in allowed_mimes or ext == "bin":
        raise ValueError(f"Unsupported file type: {mime}")
    return ext
