"""Local, text-only document extraction for Ollama chat context."""

from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import BadZipFile, ZipFile


OFFICE_MIME_TYPES = {
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": ".docx",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": ".xlsx",
    "application/vnd.openxmlformats-officedocument.presentationml.presentation": ".pptx",
}


def _decode_context_text(data: bytes) -> str:
    encoding = "utf-16" if data.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig"
    text = data.decode(encoding)
    if any(not char.isprintable() and char not in "\r\n\t" for char in text):
        raise ValueError("unsupported binary context file; no identifiable text or document format")
    return text


def infer_context_mime_type(data: bytes, mime_type: str) -> str:
    """Use declared MIME first, then common image/document signatures and text."""
    mime_type = mime_type.split(";", 1)[0].strip().lower()
    if mime_type and mime_type != "application/octet-stream":
        return mime_type
    for signature, detected in [
        (b"\x89PNG\r\n\x1a\n", "image/png"),
        (b"\xff\xd8\xff", "image/jpeg"),
        (b"GIF87a", "image/gif"),
        (b"GIF89a", "image/gif"),
        (b"BM", "image/bmp"),
        (b"II*\x00", "image/tiff"),
        (b"MM\x00*", "image/tiff"),
        (b"%PDF-", "application/pdf"),
    ]:
        if data.startswith(signature):
            return detected
    if data.startswith(b"RIFF") and data[8:12] == b"WEBP":
        return "image/webp"
    if data.startswith(b"PK"):
        try:
            with ZipFile(BytesIO(data)) as archive:
                names = archive.namelist()
                for prefix, mime in zip(("word/", "xl/", "ppt/"), OFFICE_MIME_TYPES):
                    if any(name.startswith(prefix) for name in names):
                        return mime
        except BadZipFile:
            pass
        return "application/octet-stream"
    try:
        _decode_context_text(data)
        return "text/plain"
    except (UnicodeError, ValueError):
        return "application/octet-stream"


def extract_context_text(data: bytes, mime_type: str) -> str:
    """Extract text without OCR. PDFs require pypdf; Office files use docs extras.

    Raises ValueError for unsupported binary formats or invalid text. Parser and
    dependency errors propagate to the service, which adds the filename.
    """
    if mime_type == "application/pdf":
        from pypdf import PdfReader

        return "\n".join(page.extract_text() or "" for page in PdfReader(BytesIO(data)).pages)
    if mime_type in OFFICE_MIME_TYPES:
        from pydag.services.documents.DocumentTextService import DocumentTextService

        with TemporaryDirectory(prefix="pydag_context_") as folder:
            path = Path(folder) / ("context" + OFFICE_MIME_TYPES[mime_type])
            path.write_bytes(data)
            return DocumentTextService.extract_text(str(path)) or ""
    if mime_type.startswith("text/") or mime_type in {"application/json", "application/xml"}:
        return _decode_context_text(data)
    raise ValueError("unsupported binary context file type: " + mime_type)
