from face_delivery.services.utils import file_name_from_field
from studio.watermark import build_watermarked_image_response


def build_photo_response(photo, *, as_attachment=False):
    return build_watermarked_image_response(
        photo.original_image,
        as_attachment=as_attachment,
        filename=file_name_from_field(photo.original_image),
    )
