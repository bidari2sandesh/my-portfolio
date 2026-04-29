from pathlib import Path

from django import template


register = template.Library()


@register.filter
def processing_class(value):
    return {
        "completed": "delivery-completed",
        "processing": "delivery-processing",
        "queued": "delivery-queued",
        "pending": "delivery-pending",
        "failed": "delivery-failed",
    }.get(value, "delivery-pending")


@register.filter
def basename(value):
    if not value:
        return ""
    return Path(str(value)).name
