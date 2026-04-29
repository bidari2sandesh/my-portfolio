from django.db.models.signals import post_save
from django.dispatch import receiver

from studio.models import Booking

from .models import EventGalleryAccess


@receiver(post_save, sender=Booking)
def ensure_event_gallery_access(sender, instance, **kwargs):
    EventGalleryAccess.objects.get_or_create(event=instance)
