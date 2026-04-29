import base64
import binascii
import hashlib
from pathlib import Path

from django.conf import settings
from django.core.files.base import ContentFile
from PIL import Image, UnidentifiedImageError

def max_upload_size():
    return int(getattr(settings, "FACE_DELIVERY_MAX_UPLOAD_BYTES", 12 * 1024 * 1024))


def validate_image_upload(uploaded_file):
    if uploaded_file.size > max_upload_size():
        raise ValueError("Image exceeds the maximum allowed size.")
    try:
        uploaded_file.seek(0)
        Image.open(uploaded_file).verify()
        uploaded_file.seek(0)
    except (UnidentifiedImageError, OSError) as exc:
        raise ValueError("Please upload a valid image file.") from exc


def checksum_file(file_obj):
    hasher = hashlib.sha256()
    for chunk in file_obj.chunks():
        hasher.update(chunk)
    file_obj.seek(0)
    return hasher.hexdigest()


def content_file_from_data_url(data_url, filename_prefix="camera-capture"):
    if not data_url or "," not in data_url:
        raise ValueError("Camera capture data was not provided.")
    header, encoded = data_url.split(",", 1)
    if "image/" not in header:
        raise ValueError("Camera capture format is invalid.")
    extension = header.split("/")[1].split(";")[0]
    try:
        raw_bytes = base64.b64decode(encoded)
    except (binascii.Error, ValueError) as exc:
        raise ValueError("Could not read the camera capture.") from exc
    content = ContentFile(raw_bytes, name=f"{filename_prefix}.{extension}")
    validate_image_upload(content)
    return content


def file_name_from_field(field_file):
    return Path(field_file.name).name if field_file else ""


def image_size(file_field):
    try:
        file_field.seek(0)
        image = Image.open(file_field)
        size = image.size
        file_field.seek(0)
        return size
    except (UnidentifiedImageError, OSError):
        return (0, 0)


def get_client_ip(request):
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")

