from io import BytesIO
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from django.http import HttpResponse
from PIL import Image, ImageDraw, ImageFont


try:
    RESAMPLE = Image.Resampling.LANCZOS
except AttributeError:
    RESAMPLE = Image.LANCZOS


def _read_file_bytes(file_field):
    if not file_field:
        return b""
    file_field.open("rb")
    try:
        return file_field.read()
    finally:
        file_field.close()


def _source_filename(source):
    if isinstance(source, str):
        parsed = urlparse(source)
        name = Path(parsed.path).name
        return name or "watermarked-image"
    return Path(getattr(source, "name", "")).name


def _read_source_bytes(source):
    if isinstance(source, str):
        request = Request(source, headers={"User-Agent": "Mozilla/5.0"})
        with urlopen(request, timeout=15) as response:
            return response.read(), response.headers.get_content_type()
    return _read_file_bytes(source), None


def _normalize_format(image_format, filename):
    format_name = (image_format or "").upper()
    if format_name in {"JPG", "JPEG"}:
        return "JPEG"
    if format_name == "PNG":
        return "PNG"
    if format_name == "WEBP":
        return "WEBP"

    suffix = Path(filename or "").suffix.lower()
    if suffix in {".jpg", ".jpeg"}:
        return "JPEG"
    if suffix == ".png":
        return "PNG"
    if suffix == ".webp":
        return "WEBP"
    return "JPEG"


def _load_font(size):
    for font_name in ("DejaVuSans-Bold.ttf", "arialbd.ttf", "DejaVuSans.ttf", "arial.ttf"):
        try:
            return ImageFont.truetype(font_name, size=size)
        except OSError:
            continue
    return ImageFont.load_default()


def _fit_font(text, max_width, starting_size):
    draw = ImageDraw.Draw(Image.new("RGBA", (10, 10), (0, 0, 0, 0)))
    for size in range(starting_size, 11, -2):
        font = _load_font(size)
        width = draw.textbbox((0, 0), text, font=font)[2]
        if width <= max_width:
            return font
    return _load_font(12)


def _truncate_text(text, font, max_width):
    draw = ImageDraw.Draw(Image.new("RGBA", (10, 10), (0, 0, 0, 0)))
    current = text
    while current:
        width = draw.textbbox((0, 0), current, font=font)[2]
        if width <= max_width:
            return current
        current = current[:-4].rstrip()
        if current:
            current = f"{current}..."
    return ""


def get_website_settings():
    from .models import WebsiteSetting

    return WebsiteSetting.objects.order_by("pk").first()


def clear_website_settings_cache():
    return None


def resolve_watermark_logo(settings_obj):
    if not settings_obj:
        return None
    return settings_obj.watermark_logo or settings_obj.logo


def resolve_watermark_text(settings_obj):
    if not settings_obj or not settings_obj.show_copyright_text:
        return ""
    custom_text = (settings_obj.watermark_text or "").strip()
    if custom_text:
        return custom_text
    site_name = (settings_obj.website_name or "").strip()
    if site_name:
        return f"Copyright {site_name}. All rights reserved."
    return "Copyright protected."


def watermark_is_active(settings_obj=None):
    settings_obj = settings_obj or get_website_settings()
    if not settings_obj or not settings_obj.enable_photo_watermark:
        return False
    return bool(resolve_watermark_logo(settings_obj) or resolve_watermark_text(settings_obj))


def _load_logo(logo_field, max_width, max_height, opacity):
    if not logo_field:
        return None

    raw_bytes = _read_file_bytes(logo_field)
    if not raw_bytes:
        return None

    with Image.open(BytesIO(raw_bytes)) as logo_image:
        logo = logo_image.convert("RGBA")

    logo.thumbnail((max_width, max_height), RESAMPLE)

    if opacity < 100:
        alpha = logo.getchannel("A")
        alpha = alpha.point(lambda value: int(value * (opacity / 100)))
        logo.putalpha(alpha)

    return logo


def _watermark_position(position, canvas_size, panel_size, margin):
    canvas_width, canvas_height = canvas_size
    panel_width, panel_height = panel_size

    if position == "bottom_left":
        return margin, canvas_height - panel_height - margin
    if position == "top_right":
        return canvas_width - panel_width - margin, margin
    if position == "top_left":
        return margin, margin
    if position == "center":
        return max((canvas_width - panel_width) // 2, margin), max((canvas_height - panel_height) // 2, margin)
    return canvas_width - panel_width - margin, canvas_height - panel_height - margin


def _build_watermark_panel(image_size, settings_obj):
    image_width, image_height = image_size
    opacity = max(10, min(int(settings_obj.watermark_opacity or 36), 100))
    margin = max(14, min(image_width, image_height) // 30)
    inner_padding = max(12, min(image_width, image_height) // 70)
    gap = max(10, min(image_width, image_height) // 80)
    max_text_width = max(220, int(image_width * 0.42))
    starting_font_size = max(16, min(image_width, image_height) // 18)

    logo = _load_logo(
        resolve_watermark_logo(settings_obj),
        max_width=max(56, int(image_width * 0.16)),
        max_height=max(36, int(image_height * 0.09)),
        opacity=opacity,
    )
    text = resolve_watermark_text(settings_obj)

    text_font = _fit_font(text, max_text_width, starting_font_size) if text else None
    if text_font and text:
        text = _truncate_text(text, text_font, max_text_width)

    draw = ImageDraw.Draw(Image.new("RGBA", (10, 10), (0, 0, 0, 0)))
    text_bbox = draw.textbbox((0, 0), text, font=text_font) if text and text_font else (0, 0, 0, 0)
    text_width = max(0, text_bbox[2] - text_bbox[0])
    text_height = max(0, text_bbox[3] - text_bbox[1])

    if not logo and not text:
        return None

    content_width = text_width + (logo.width + gap if logo and text else logo.width if logo else 0)
    content_height = max(text_height, logo.height if logo else 0)
    panel_width = content_width + (inner_padding * 2)
    panel_height = content_height + (inner_padding * 2)

    panel = Image.new("RGBA", (panel_width, panel_height), (0, 0, 0, 0))
    panel_draw = ImageDraw.Draw(panel)
    background_alpha = max(55, int(165 * (opacity / 100)))
    outline_alpha = max(24, int(80 * (opacity / 100)))
    text_alpha = max(120, int(255 * (opacity / 100)))

    panel_draw.rounded_rectangle(
        (0, 0, panel_width, panel_height),
        radius=max(14, panel_height // 3),
        fill=(12, 18, 28, background_alpha),
        outline=(255, 255, 255, outline_alpha),
        width=1,
    )

    cursor_x = inner_padding
    if logo:
        panel.alpha_composite(logo, (cursor_x, max((panel_height - logo.height) // 2, inner_padding)))
        cursor_x += logo.width + gap

    if text and text_font:
        panel_draw.text(
            (cursor_x, max((panel_height - text_height) // 2 - text_bbox[1], inner_padding // 2)),
            text,
            font=text_font,
            fill=(255, 255, 255, text_alpha),
        )

    position = _watermark_position(
        settings_obj.watermark_position,
        image_size,
        panel.size,
        margin,
    )
    return panel, position


def watermark_media_bytes(source, *, filename=None, settings_obj=None):
    raw_bytes, detected_content_type = _read_source_bytes(source)
    if not raw_bytes:
        return b"", "application/octet-stream", filename or ""

    settings_obj = settings_obj or get_website_settings()
    output_name = filename or _source_filename(source)

    with Image.open(BytesIO(raw_bytes)) as source_image:
        source_format = _normalize_format(source_image.format, output_name)
        if not watermark_is_active(settings_obj):
            content_type = detected_content_type or Image.MIME.get(source_format, "application/octet-stream")
            return raw_bytes, content_type, output_name

        base = source_image.convert("RGBA")

    panel_data = _build_watermark_panel(base.size, settings_obj)
    if panel_data:
        panel, position = panel_data
        overlay = Image.new("RGBA", base.size, (0, 0, 0, 0))
        overlay.alpha_composite(panel, position)
        base = Image.alpha_composite(base, overlay)

    output = BytesIO()
    save_kwargs = {}
    if source_format == "JPEG":
        render_image = base.convert("RGB")
        save_kwargs.update({"quality": 92, "optimize": True})
    elif source_format == "WEBP":
        render_image = base
        save_kwargs.update({"quality": 92, "method": 6})
    else:
        render_image = base
        save_kwargs.update({"optimize": True})

    render_image.save(output, format=source_format, **save_kwargs)
    content_type = Image.MIME.get(source_format, "application/octet-stream")
    return output.getvalue(), content_type, output_name


def build_watermarked_image_response(source, *, as_attachment=False, filename=None, settings_obj=None):
    content, content_type, output_name = watermark_media_bytes(
        source,
        filename=filename,
        settings_obj=settings_obj,
    )
    response = HttpResponse(content, content_type=content_type)
    response["Cache-Control"] = "no-store, max-age=0"
    if output_name:
        disposition = "attachment" if as_attachment else "inline"
        response["Content-Disposition"] = f'{disposition}; filename="{output_name}"'
    return response
