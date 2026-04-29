from pathlib import Path
from urllib.parse import urlparse

from django.conf import settings
from django.http import FileResponse, Http404


IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp", ".gif"}


def file_name(value, fallback: str = "download") -> str:
    name = Path(getattr(value, "name", "")).name
    return name or fallback


def build_field_file_response(field_file, *, as_attachment: bool = False, filename: str | None = None):
    if not field_file:
        raise Http404("File not found.")
    field_file.open("rb")
    response = FileResponse(
        field_file.file,
        as_attachment=as_attachment,
        filename=filename or file_name(field_file),
    )
    response["Cache-Control"] = "no-store, private"
    return response


def build_storage_file_response(storage, name: str, *, as_attachment: bool = False, filename: str | None = None):
    if not storage or not name or not storage.exists(name):
        raise Http404("File not found.")
    file_handle = storage.open(name, "rb")
    response = FileResponse(
        file_handle,
        as_attachment=as_attachment,
        filename=filename or Path(name).name,
    )
    response["Cache-Control"] = "no-store, private"
    return response


def is_image_name(name: str) -> bool:
    return Path(name).suffix.lower() in IMAGE_SUFFIXES


def resolve_local_media_name(value) -> str:
    if not value:
        return ""
    raw_value = getattr(value, "name", value)
    if not raw_value:
        return ""
    parsed = urlparse(str(raw_value))
    candidate = parsed.path or str(raw_value)
    media_prefix = str(getattr(settings, "MEDIA_URL", "/media/")).rstrip("/")
    if candidate.startswith(media_prefix):
        candidate = candidate[len(media_prefix) :]
    return candidate.lstrip("/")
