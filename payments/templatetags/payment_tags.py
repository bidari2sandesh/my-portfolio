from decimal import Decimal, InvalidOperation

from django import template


register = template.Library()


@register.filter
def money(value):
    try:
        amount = Decimal(value)
    except (InvalidOperation, TypeError, ValueError):
        amount = Decimal("0.00")
    return f"{amount:,.2f}"


@register.filter
def status_class(value):
    return {
        "paid": "status-paid",
        "partial": "status-partial",
        "unpaid": "status-unpaid",
        "overdue": "status-overdue",
    }.get(value, "status-unpaid")


@register.filter
def direction_class(value):
    return {
        "income": "timeline-income",
        "expense": "timeline-expense",
    }.get(value, "")


@register.filter
def sub(value, arg):
    try:
        return Decimal(value) - Decimal(arg)
    except (InvalidOperation, TypeError, ValueError):
        return Decimal("0.00")
