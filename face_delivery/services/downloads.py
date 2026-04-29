import os
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from django.conf import settings
from django.core.files.base import File
from django.http import FileResponse

from face_delivery.models import DownloadHistory
from face_delivery.services.utils import get_client_ip
from studio.watermark import watermark_media_bytes


def build_zip_download(search, photos, request):
    media_root = Path(settings.MEDIA_ROOT) / "face_delivery" / "downloads" / str(search.event_id)
    media_root.mkdir(parents=True, exist_ok=True)
    archive_path = media_root / f"{search.search_token}.zip"

    with ZipFile(archive_path, "w", compression=ZIP_DEFLATED) as archive:
        for photo in photos:
            content, _content_type, output_name = watermark_media_bytes(
                photo.original_image,
                filename=Path(photo.original_image.name).name,
            )
            archive.writestr(output_name or Path(photo.original_image.name).name, content)

    download = DownloadHistory.objects.create(
        user=search.user,
        event=search.event,
        search=search,
        download_type="zip" if len(photos) > 1 else "single",
        downloaded_photo_count=len(photos),
        requested_ip=get_client_ip(request),
        user_agent=request.META.get("HTTP_USER_AGENT", ""),
    )
    with archive_path.open("rb") as archive_file:
        download.archive_file.save(archive_path.name, File(archive_file), save=True)

    response = FileResponse(open(archive_path, "rb"), as_attachment=True, filename=archive_path.name)
    response["Content-Length"] = os.path.getsize(archive_path)
    return response, download
