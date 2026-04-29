from django.apps import AppConfig


class FaceDeliveryConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "face_delivery"
    verbose_name = "AI Face Delivery"

    def ready(self):
        from . import signals  # noqa: F401
