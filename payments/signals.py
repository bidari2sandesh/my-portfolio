from django.db.models.signals import post_save
from django.dispatch import receiver

from studio.models import Booking

from .models import EventPaymentSummary


@receiver(post_save, sender=Booking)
def ensure_payment_summary(sender, instance, **kwargs):
    summary, _ = EventPaymentSummary.objects.get_or_create(event=instance)
    summary.recalculate(commit=True)
