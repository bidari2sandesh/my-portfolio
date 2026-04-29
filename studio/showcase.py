from pathlib import Path
from urllib.parse import parse_qs, urlparse

from django.core.exceptions import ValidationError
from PIL import Image, UnidentifiedImageError


MAX_SHOWCASE_IMAGE_BYTES = 10 * 1024 * 1024
MAX_SHOWCASE_VIDEO_BYTES = 250 * 1024 * 1024
VIDEO_EXTENSIONS = {"mp4", "mov", "webm", "m4v"}


def validate_image_upload(uploaded_file):
    if not uploaded_file:
        return
    if getattr(uploaded_file, "size", 0) > MAX_SHOWCASE_IMAGE_BYTES:
        raise ValidationError("Images must be 10 MB or smaller.")
    try:
        if hasattr(uploaded_file, "seek"):
            uploaded_file.seek(0)
        Image.open(uploaded_file).verify()
        if hasattr(uploaded_file, "seek"):
            uploaded_file.seek(0)
    except (UnidentifiedImageError, OSError) as exc:
        raise ValidationError("Please upload a valid image file.") from exc


def validate_video_upload(uploaded_file):
    if not uploaded_file:
        return
    if getattr(uploaded_file, "size", 0) > MAX_SHOWCASE_VIDEO_BYTES:
        raise ValidationError("Video files must be 250 MB or smaller.")
    extension = Path(getattr(uploaded_file, "name", "")).suffix.lower().lstrip(".")
    if extension not in VIDEO_EXTENSIONS:
        raise ValidationError("Supported video formats are mp4, mov, webm, and m4v.")


def _youtube_video_id(url):
    parsed = urlparse(url)
    if parsed.netloc in {"youtu.be", "www.youtu.be"}:
        return parsed.path.strip("/")
    if "youtube" in parsed.netloc:
        if parsed.path.startswith("/embed/"):
            return parsed.path.split("/embed/")[-1]
        return parse_qs(parsed.query).get("v", [""])[0]
    return ""


def _vimeo_video_id(url):
    parsed = urlparse(url)
    if "vimeo" not in parsed.netloc:
        return ""
    parts = [part for part in parsed.path.split("/") if part]
    return parts[-1] if parts else ""


def build_film_player(video_item):
    if getattr(video_item, "video_file", None):
        return {"kind": "video", "src": video_item.media_link}
    source_url = video_item.video_url
    if not source_url:
        return {"kind": "empty", "src": ""}
    if video_item.platform == "youtube":
        video_id = _youtube_video_id(source_url)
        return {"kind": "iframe", "src": f"https://www.youtube.com/embed/{video_id}?autoplay=1&rel=0"} if video_id else {"kind": "empty", "src": ""}
    if video_item.platform == "vimeo":
        video_id = _vimeo_video_id(source_url)
        return {"kind": "iframe", "src": f"https://player.vimeo.com/video/{video_id}?autoplay=1"} if video_id else {"kind": "empty", "src": ""}
    return {"kind": "video", "src": source_url}


def gallery_assets_for_item(item):
    assets = []
    for asset in item.assets.filter(is_visible=True).order_by("sort_order", "created_at"):
        preview_url = asset.preview_url
        source_url = asset.source_url
        if not preview_url and not source_url:
            continue
        assets.append(
            {
                "kind": "video" if asset.is_video else "image",
                "title": asset.title or item.title,
                "caption": asset.caption,
                "preview_url": preview_url or source_url,
                "source_url": source_url or preview_url,
            }
        )

    if assets:
        return assets

    if item.image or item.image_url:
        assets.append(
            {
                "kind": "image",
                "title": item.title,
                "caption": item.description,
                "preview_url": item.media_link,
                "source_url": item.media_link,
            }
        )
    elif item.video_url:
        assets.append(
            {
                "kind": "video",
                "title": item.title,
                "caption": item.description,
                "preview_url": item.media_link,
                "source_url": item.video_url,
            }
        )
    return assets
