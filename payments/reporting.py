from decimal import Decimal

from django.db.models import Q, Sum
from django.db.models.functions import TruncMonth

from studio.models import Booking

from .models import EventPaymentSummary, ExpenseItem, StaffAssignment, TransactionLedger


ZERO = Decimal("0.00")


def decimal_or_zero(value):
    return value if value is not None else ZERO


def ensure_event_summaries():
    missing_ids = list(
        Booking.objects.filter(payment_summary__isnull=True).values_list("id", flat=True)
    )
    if missing_ids:
        EventPaymentSummary.objects.bulk_create(
            [EventPaymentSummary(event_id=booking_id) for booking_id in missing_ids],
            ignore_conflicts=True,
        )


def refresh_dynamic_statuses():
    ensure_event_summaries()
    for summary in EventPaymentSummary.objects.exclude(payment_status="paid"):
        summary.recalculate(commit=True)
    for assignment in StaffAssignment.objects.exclude(payment_status="paid"):
        assignment.recalculate(commit=True)
    for item in ExpenseItem.objects.exclude(payment_status="paid"):
        item.recalculate(commit=True)


def filtered_event_summaries(data):
    ensure_event_summaries()
    queryset = EventPaymentSummary.objects.select_related("event", "event__assigned_staff")
    query = (data.get("query") or "").strip()
    event = data.get("event")
    payment_status = data.get("payment_status")
    date_from = data.get("date_from")
    date_to = data.get("date_to")

    if query:
        queryset = queryset.filter(
            Q(event__client_name__icontains=query)
            | Q(event__email__icontains=query)
            | Q(event__phone__icontains=query)
            | Q(event__location__icontains=query)
            | Q(event__message__icontains=query)
        )
    if event:
        queryset = queryset.filter(event=event)
    if payment_status:
        queryset = queryset.filter(payment_status=payment_status)
    if date_from:
        queryset = queryset.filter(event__event_date__gte=date_from)
    if date_to:
        queryset = queryset.filter(event__event_date__lte=date_to)
    return queryset.order_by("event__event_date", "event__client_name")


def filtered_staff_assignments(data):
    queryset = StaffAssignment.objects.select_related("event", "staff_member")
    query = (data.get("query") or "").strip()
    event = data.get("event")
    payment_status = data.get("payment_status")
    date_from = data.get("date_from")
    date_to = data.get("date_to")

    if query:
        queryset = queryset.filter(
            Q(event__client_name__icontains=query)
            | Q(staff_member__full_name__icontains=query)
            | Q(staff_member__username__icontains=query)
            | Q(freelancer_name__icontains=query)
        )
    if event:
        queryset = queryset.filter(event=event)
    if payment_status:
        queryset = queryset.filter(payment_status=payment_status)
    if date_from:
        queryset = queryset.filter(event__event_date__gte=date_from)
    if date_to:
        queryset = queryset.filter(event__event_date__lte=date_to)
    return queryset.order_by("event__event_date", "role")


def filtered_expense_items(data, entry_type=None):
    queryset = ExpenseItem.objects.select_related("event", "created_by")
    query = (data.get("query") or "").strip()
    event = data.get("event")
    payment_status = data.get("payment_status")
    date_from = data.get("date_from")
    date_to = data.get("date_to")

    if entry_type:
        queryset = queryset.filter(entry_type=entry_type)
    if query:
        queryset = queryset.filter(
            Q(event__client_name__icontains=query)
            | Q(item_name__icontains=query)
            | Q(vendor_name__icontains=query)
            | Q(note__icontains=query)
        )
    if event:
        queryset = queryset.filter(event=event)
    if payment_status:
        queryset = queryset.filter(payment_status=payment_status)
    if date_from:
        queryset = queryset.filter(incurred_on__gte=date_from)
    if date_to:
        queryset = queryset.filter(incurred_on__lte=date_to)
    return queryset.order_by("event__event_date", "entry_type", "item_name")


def filtered_ledger_entries(data):
    queryset = TransactionLedger.objects.select_related("event", "created_by")
    query = (data.get("query") or "").strip()
    event = data.get("event")
    date_from = data.get("date_from")
    date_to = data.get("date_to")
    transaction_type = data.get("transaction_type")
    source_type = data.get("source_type")

    if query:
        queryset = queryset.filter(
            Q(event__client_name__icontains=query)
            | Q(reference_id__icontains=query)
            | Q(note__icontains=query)
            | Q(event__location__icontains=query)
        )
    if event:
        queryset = queryset.filter(event=event)
    if transaction_type:
        queryset = queryset.filter(transaction_type=transaction_type)
    if source_type:
        queryset = queryset.filter(source_type=source_type)
    if date_from:
        queryset = queryset.filter(transaction_date__gte=date_from)
    if date_to:
        queryset = queryset.filter(transaction_date__lte=date_to)
    return queryset.order_by("-transaction_date", "-created_at")


def get_dashboard_metrics(data):
    summaries = list(filtered_event_summaries(data))
    summary_ids = [summary.event_id for summary in summaries]
    staff_qs = filtered_staff_assignments(data).filter(event_id__in=summary_ids)
    expense_qs = filtered_expense_items(data, entry_type="expense").filter(event_id__in=summary_ids)
    rental_qs = filtered_expense_items(data, entry_type="rental").filter(event_id__in=summary_ids)

    total_client_receivable = sum((summary.final_payable_amount for summary in summaries), ZERO)
    total_received_from_clients = sum((summary.total_received for summary in summaries), ZERO)
    total_staff_payable = decimal_or_zero(staff_qs.aggregate(total=Sum("agreed_amount"))["total"])
    total_paid_to_staff = decimal_or_zero(staff_qs.aggregate(total=Sum("total_paid"))["total"])
    total_event_expenses = decimal_or_zero(expense_qs.aggregate(total=Sum("amount"))["total"])
    total_rental_cost = decimal_or_zero(rental_qs.aggregate(total=Sum("amount"))["total"])
    total_profit_estimate = sum((summary.estimated_profit for summary in summaries), ZERO)

    return {
        "total_client_receivable": total_client_receivable,
        "total_received_from_clients": total_received_from_clients,
        "total_staff_payable": total_staff_payable,
        "total_paid_to_staff": total_paid_to_staff,
        "total_event_expenses": total_event_expenses,
        "total_rental_cost": total_rental_cost,
        "total_profit_estimate": total_profit_estimate,
    }


def get_due_reports(data):
    return {
        "client_due_report": filtered_event_summaries(data).filter(remaining_due__gt=ZERO),
        "staff_due_report": filtered_staff_assignments(data).filter(remaining_due__gt=ZERO),
        "payment_history_report": filtered_ledger_entries(data),
        "event_profit_report": filtered_event_summaries(data),
        "monthly_income_vs_expense": filtered_ledger_entries(data)
        .annotate(month=TruncMonth("transaction_date"))
        .values("month")
        .annotate(
            income=Sum("amount", filter=Q(transaction_type="income")),
            expense=Sum("amount", filter=Q(transaction_type="expense")),
        )
        .order_by("month"),
    }


def get_dashboard_alerts():
    ensure_event_summaries()
    overdue_client_dues = EventPaymentSummary.objects.select_related("event").filter(
        payment_status="overdue",
        remaining_due__gt=ZERO,
    )[:5]
    unpaid_staff_dues = StaffAssignment.objects.select_related("event", "staff_member").filter(
        remaining_due__gt=ZERO,
    )[:5]
    pending_rentals = ExpenseItem.objects.select_related("event").filter(
        entry_type="rental",
        due_amount__gt=ZERO,
    )[:5]
    recent_transactions = TransactionLedger.objects.select_related("event", "created_by")[:10]
    return {
        "overdue_client_dues": overdue_client_dues,
        "unpaid_staff_dues": unpaid_staff_dues,
        "pending_rentals": pending_rentals,
        "recent_transactions": recent_transactions,
    }
