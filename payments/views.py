import csv

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Prefetch, Sum
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.views.generic import CreateView, DetailView, ListView, TemplateView, UpdateView, View

from studio.models import Booking

from .forms import (
    ClientPaymentForm,
    EventPaymentSummaryForm,
    ExpenseItemForm,
    ExpensePaymentForm,
    LedgerFilterForm,
    PaymentFilterForm,
    StaffAssignmentForm,
    StaffPaymentForm,
)
from .models import (
    ClientPayment,
    EventPaymentSummary,
    ExpenseItem,
    ExpensePayment,
    StaffAssignment,
    StaffPayment,
)
from .permissions import PaymentAccessMixin, PaymentWriteAccessMixin, can_manage_payments
from .reporting import (
    filtered_event_summaries,
    filtered_ledger_entries,
    get_dashboard_alerts,
    get_dashboard_metrics,
    get_due_reports,
    refresh_dynamic_statuses,
)


def get_cleaned_form_data(form):
    return form.cleaned_data if form.is_valid() else {}


def get_event_summary(event_id):
    booking = get_object_or_404(Booking, pk=event_id)
    summary, _ = EventPaymentSummary.objects.get_or_create(event=booking)
    summary.recalculate(commit=True)
    return summary


def build_event_timeline(summary):
    timeline = []

    for payment in summary.client_payments.all():
        timeline.append(
            {
                "date": payment.payment_date,
                "created_at": payment.created_at,
                "kind": "Client Payment",
                "direction": "income",
                "amount": payment.amount,
                "label": f"{payment.client_name} payment",
                "method": payment.get_payment_method_display(),
                "reference": payment.reference_number,
                "note": payment.note,
                "actor": payment.received_by.display_name if payment.received_by else "-",
            }
        )

    for payment in StaffPayment.objects.filter(assignment__event=summary.event).select_related(
        "assignment",
        "assignment__staff_member",
        "paid_by",
    ):
        timeline.append(
            {
                "date": payment.payment_date,
                "created_at": payment.created_at,
                "kind": "Staff Payout",
                "direction": "expense",
                "amount": payment.amount,
                "label": payment.assignment.payee_name,
                "method": payment.get_payment_method_display(),
                "reference": payment.reference_number,
                "note": payment.note,
                "actor": payment.paid_by.display_name if payment.paid_by else "-",
            }
        )

    for payment in ExpensePayment.objects.filter(item__event=summary.event).select_related(
        "item",
        "paid_by",
    ):
        timeline.append(
            {
                "date": payment.payment_date,
                "created_at": payment.created_at,
                "kind": payment.item.get_entry_type_display(),
                "direction": "expense",
                "amount": payment.amount,
                "label": payment.item.item_name,
                "method": payment.get_payment_method_display(),
                "reference": payment.reference_number,
                "note": payment.note,
                "actor": payment.paid_by.display_name if payment.paid_by else "-",
            }
        )

    return sorted(timeline, key=lambda item: (item["date"], item["created_at"]), reverse=True)


class DashboardFormMixin:
    template_name = "dashboard/common/form.html"
    title = ""
    success_message = ""

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["title"] = self.title
        return context

    def form_valid(self, form):
        response = super().form_valid(form)
        if self.success_message:
            messages.success(self.request, self.success_message)
        return response


class EventParentFormMixin(DashboardFormMixin):
    parent_object = None
    parent_field_name = ""

    def dispatch(self, request, *args, **kwargs):
        self.parent_object = self.get_parent_object()
        return super().dispatch(request, *args, **kwargs)

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["parent_object"] = self.parent_object
        return kwargs

    def form_valid(self, form):
        if self.parent_field_name:
            setattr(form.instance, self.parent_field_name, self.parent_object)
        return super().form_valid(form)

    def get_success_url(self):
        return reverse("payments:event_detail", kwargs={"event_id": self.get_success_event_id()})

    def get_success_event_id(self):
        if isinstance(self.parent_object, Booking):
            return self.parent_object.pk
        return self.parent_object.event_id


class DeleteObjectView(PaymentWriteAccessMixin, View):
    model = None
    success_message = "Record deleted."

    def post(self, request, *args, **kwargs):
        instance = get_object_or_404(self.model, pk=kwargs["pk"])
        event_id = self.get_event_id(instance)
        instance.delete()
        messages.success(request, self.success_message)
        return redirect("payments:event_detail", event_id=event_id)

    def get_event_id(self, instance):
        raise NotImplementedError


class PaymentsDashboardView(PaymentAccessMixin, TemplateView):
    template_name = "dashboard/payments/dashboard.html"

    def get_context_data(self, **kwargs):
        refresh_dynamic_statuses()
        context = super().get_context_data(**kwargs)
        filter_form = PaymentFilterForm(self.request.GET or None)
        data = get_cleaned_form_data(filter_form)
        context["filter_form"] = filter_form
        context["summary_list"] = filtered_event_summaries(data)[:8]
        context.update(get_dashboard_metrics(data))
        context.update(get_dashboard_alerts())
        return context


class EventPaymentListView(PaymentAccessMixin, ListView):
    template_name = "dashboard/payments/event_list.html"
    context_object_name = "items"
    model = EventPaymentSummary
    paginate_by = 20

    def get_queryset(self):
        refresh_dynamic_statuses()
        self.filter_form = PaymentFilterForm(self.request.GET or None)
        self.filter_data = get_cleaned_form_data(self.filter_form)
        return filtered_event_summaries(self.filter_data)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["filter_form"] = self.filter_form
        context.update(get_dashboard_metrics(self.filter_data))
        return context


class EventPaymentDetailView(PaymentAccessMixin, TemplateView):
    template_name = "dashboard/payments/event_detail.html"

    def dispatch(self, request, *args, **kwargs):
        refresh_dynamic_statuses()
        self.summary = get_event_summary(kwargs["event_id"])
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        event = self.summary.event
        client_payments = self.summary.client_payments.select_related("received_by").all()
        staff_assignments = event.staff_assignments.select_related("staff_member").prefetch_related(
            Prefetch("payments", queryset=StaffPayment.objects.select_related("paid_by"))
        )
        expense_items = event.expense_items.prefetch_related(
            Prefetch("payments", queryset=ExpensePayment.objects.select_related("paid_by"))
        )
        vendor_due_total = (
            event.expense_items.aggregate(total=Sum("due_amount"))["total"] or 0
        )
        context.update(
            {
                "summary": self.summary,
                "event": event,
                "client_payments": client_payments,
                "staff_assignments": staff_assignments,
                "expense_items": expense_items,
                "ledger_entries": event.transactions.select_related("created_by").all()[:20],
                "timeline_items": build_event_timeline(self.summary),
                "vendor_due_total": vendor_due_total,
            }
        )
        return context


class EventPaymentSummaryUpdateView(PaymentWriteAccessMixin, DashboardFormMixin, UpdateView):
    form_class = EventPaymentSummaryForm
    title = "Update Event Finance Setup"
    success_message = "Event payment setup updated."

    def get_object(self):
        return get_event_summary(self.kwargs["event_id"])

    def get_success_url(self):
        return reverse("payments:event_detail", kwargs={"event_id": self.object.event_id})


class ClientPaymentCreateView(PaymentWriteAccessMixin, EventParentFormMixin, CreateView):
    form_class = ClientPaymentForm
    model = ClientPayment
    title = "Add Client Payment"
    success_message = "Client payment added."
    parent_field_name = "event_summary"

    def get_parent_object(self):
        return get_event_summary(self.kwargs["event_id"])

    def form_valid(self, form):
        form.instance.received_by = self.request.user
        return super().form_valid(form)


class ClientPaymentUpdateView(PaymentWriteAccessMixin, DashboardFormMixin, UpdateView):
    form_class = ClientPaymentForm
    model = ClientPayment
    title = "Edit Client Payment"
    success_message = "Client payment updated."

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["parent_object"] = self.get_object().event_summary
        return kwargs

    def get_success_url(self):
        return reverse("payments:event_detail", kwargs={"event_id": self.object.event_summary.event_id})


class ClientPaymentDeleteView(DeleteObjectView):
    model = ClientPayment
    success_message = "Client payment deleted."

    def get_event_id(self, instance):
        return instance.event_summary.event_id


class ClientPaymentReceiptView(PaymentAccessMixin, DetailView):
    template_name = "dashboard/payments/client_payment_receipt.html"
    context_object_name = "payment"
    model = ClientPayment


class StaffAssignmentCreateView(PaymentWriteAccessMixin, EventParentFormMixin, CreateView):
    form_class = StaffAssignmentForm
    model = StaffAssignment
    title = "Assign Staff or Freelancer"
    success_message = "Staff/freelancer assignment added."
    parent_field_name = "event"

    def get_parent_object(self):
        return get_object_or_404(Booking, pk=self.kwargs["event_id"])


class StaffAssignmentUpdateView(PaymentWriteAccessMixin, DashboardFormMixin, UpdateView):
    form_class = StaffAssignmentForm
    model = StaffAssignment
    title = "Edit Staff or Freelancer Assignment"
    success_message = "Staff/freelancer assignment updated."

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["parent_object"] = self.get_object().event
        return kwargs

    def get_success_url(self):
        return reverse("payments:event_detail", kwargs={"event_id": self.object.event_id})


class StaffAssignmentDeleteView(DeleteObjectView):
    model = StaffAssignment
    success_message = "Assignment deleted."

    def get_event_id(self, instance):
        return instance.event_id


class StaffPaymentCreateView(PaymentWriteAccessMixin, EventParentFormMixin, CreateView):
    form_class = StaffPaymentForm
    model = StaffPayment
    title = "Add Staff Payment"
    success_message = "Staff payment added."
    parent_field_name = "assignment"

    def get_parent_object(self):
        return get_object_or_404(
            StaffAssignment.objects.select_related("event", "staff_member"),
            pk=self.kwargs["assignment_id"],
        )

    def form_valid(self, form):
        form.instance.paid_by = self.request.user
        return super().form_valid(form)


class StaffPaymentUpdateView(PaymentWriteAccessMixin, DashboardFormMixin, UpdateView):
    form_class = StaffPaymentForm
    model = StaffPayment
    title = "Edit Staff Payment"
    success_message = "Staff payment updated."

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["parent_object"] = self.get_object().assignment
        return kwargs

    def get_success_url(self):
        return reverse("payments:event_detail", kwargs={"event_id": self.object.assignment.event_id})


class StaffPaymentDeleteView(DeleteObjectView):
    model = StaffPayment
    success_message = "Staff payment deleted."

    def get_event_id(self, instance):
        return instance.assignment.event_id


class StaffPaymentVoucherView(LoginRequiredMixin, DetailView):
    template_name = "dashboard/payments/staff_payment_voucher.html"
    context_object_name = "payment"
    model = StaffPayment

    def dispatch(self, request, *args, **kwargs):
        payment = self.get_object()
        allowed = can_manage_payments(request.user) or payment.assignment.staff_member_id == request.user.id
        if not allowed:
            messages.error(request, "You do not have permission to view this voucher.")
            return redirect("studio:dashboard")
        return super().dispatch(request, *args, **kwargs)


class ExpenseItemCreateView(PaymentWriteAccessMixin, EventParentFormMixin, CreateView):
    form_class = ExpenseItemForm
    model = ExpenseItem
    title = "Add Expense or Rental"
    success_message = "Expense/rental item added."
    parent_field_name = "event"

    def get_parent_object(self):
        return get_object_or_404(Booking, pk=self.kwargs["event_id"])

    def form_valid(self, form):
        form.instance.created_by = self.request.user
        return super().form_valid(form)


class ExpenseItemUpdateView(PaymentWriteAccessMixin, DashboardFormMixin, UpdateView):
    form_class = ExpenseItemForm
    model = ExpenseItem
    title = "Edit Expense or Rental"
    success_message = "Expense/rental item updated."

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["parent_object"] = self.get_object().event
        return kwargs

    def get_success_url(self):
        return reverse("payments:event_detail", kwargs={"event_id": self.object.event_id})


class ExpenseItemDeleteView(DeleteObjectView):
    model = ExpenseItem
    success_message = "Expense/rental item deleted."

    def get_event_id(self, instance):
        return instance.event_id


class ExpensePaymentCreateView(PaymentWriteAccessMixin, EventParentFormMixin, CreateView):
    form_class = ExpensePaymentForm
    model = ExpensePayment
    title = "Add Expense or Rental Payment"
    success_message = "Expense/rental payment added."
    parent_field_name = "item"

    def get_parent_object(self):
        return get_object_or_404(
            ExpenseItem.objects.select_related("event"),
            pk=self.kwargs["item_id"],
        )

    def form_valid(self, form):
        form.instance.paid_by = self.request.user
        return super().form_valid(form)


class ExpensePaymentUpdateView(PaymentWriteAccessMixin, DashboardFormMixin, UpdateView):
    form_class = ExpensePaymentForm
    model = ExpensePayment
    title = "Edit Expense or Rental Payment"
    success_message = "Expense/rental payment updated."

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["parent_object"] = self.get_object().item
        return kwargs

    def get_success_url(self):
        return reverse("payments:event_detail", kwargs={"event_id": self.object.item.event_id})


class ExpensePaymentDeleteView(DeleteObjectView):
    model = ExpensePayment
    success_message = "Expense/rental payment deleted."

    def get_event_id(self, instance):
        return instance.item.event_id


class LedgerListView(PaymentAccessMixin, ListView):
    template_name = "dashboard/payments/ledger.html"
    context_object_name = "items"
    paginate_by = 30

    def get_queryset(self):
        refresh_dynamic_statuses()
        self.filter_form = LedgerFilterForm(self.request.GET or None)
        self.filter_data = get_cleaned_form_data(self.filter_form)
        return filtered_ledger_entries(self.filter_data)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["filter_form"] = self.filter_form
        return context


class PaymentReportsView(PaymentAccessMixin, TemplateView):
    template_name = "dashboard/payments/reports.html"

    def get_context_data(self, **kwargs):
        refresh_dynamic_statuses()
        context = super().get_context_data(**kwargs)
        filter_form = PaymentFilterForm(self.request.GET or None)
        data = get_cleaned_form_data(filter_form)
        context["filter_form"] = filter_form
        context.update(get_dashboard_metrics(data))
        context.update(get_due_reports(data))
        return context


class PaymentReportExportView(PaymentAccessMixin, View):
    report_titles = {
        "client-due": "client_due_report",
        "staff-due": "staff_due_report",
        "payment-history": "payment_history_report",
        "event-profit": "event_profit_report",
        "monthly-income-expense": "monthly_income_vs_expense",
    }

    def get(self, request, *args, **kwargs):
        refresh_dynamic_statuses()
        filter_form = PaymentFilterForm(request.GET or None)
        data = get_cleaned_form_data(filter_form)
        reports = get_due_reports(data)
        report_key = kwargs["report_key"]
        report_name = self.report_titles.get(report_key)
        if not report_name:
            messages.error(request, "Report export is not available.")
            return redirect("payments:reports")

        response = HttpResponse(content_type="text/csv")
        response["Content-Disposition"] = f'attachment; filename="{report_key}.csv"'
        writer = csv.writer(response)

        if report_key == "client-due":
            writer.writerow(
                ["Event ID", "Client", "Event Type", "Event Date", "Payable", "Received", "Due", "Status"]
            )
            for row in reports[report_name]:
                writer.writerow(
                    [
                        row.event_id,
                        row.client_name,
                        row.event.get_event_type_display(),
                        row.event.event_date,
                        row.final_payable_amount,
                        row.total_received,
                        row.remaining_due,
                        row.get_payment_status_display(),
                    ]
                )
        elif report_key == "staff-due":
            writer.writerow(
                ["Event ID", "Client", "Event Date", "Payee", "Role", "Agreed", "Paid", "Due", "Status"]
            )
            for row in reports[report_name]:
                writer.writerow(
                    [
                        row.event_id,
                        row.event.client_name,
                        row.event.event_date,
                        row.payee_name,
                        row.get_role_display(),
                        row.agreed_amount,
                        row.total_paid,
                        row.remaining_due,
                        row.get_payment_status_display(),
                    ]
                )
        elif report_key == "payment-history":
            writer.writerow(
                [
                    "Date",
                    "Event ID",
                    "Client",
                    "Transaction Type",
                    "Source Type",
                    "Amount",
                    "Method",
                    "Reference",
                    "Created By",
                ]
            )
            for row in reports[report_name]:
                writer.writerow(
                    [
                        row.transaction_date,
                        row.event_id,
                        row.event.client_name,
                        row.get_transaction_type_display(),
                        row.get_source_type_display(),
                        row.amount,
                        row.get_payment_method_display(),
                        row.reference_id,
                        row.created_by.display_name if row.created_by else "-",
                    ]
                )
        elif report_key == "event-profit":
            writer.writerow(
                [
                    "Event ID",
                    "Client",
                    "Event Date",
                    "Gross Income",
                    "Outgoing",
                    "Estimated Profit",
                    "Client Due",
                    "Staff Due",
                    "Vendor Due",
                ]
            )
            for row in reports[report_name]:
                vendor_due = row.event.expense_items.aggregate(total=Sum("due_amount"))["total"] or 0
                writer.writerow(
                    [
                        row.event_id,
                        row.client_name,
                        row.event.event_date,
                        row.gross_income,
                        row.total_outgoing_committed,
                        row.estimated_profit,
                        row.remaining_due,
                        row.total_staff_payable - row.total_staff_paid,
                        vendor_due,
                    ]
                )
        else:
            writer.writerow(["Month", "Income", "Expense", "Net"])
            for row in reports[report_name]:
                income = row["income"] or 0
                expense = row["expense"] or 0
                writer.writerow([row["month"].date(), income, expense, income - expense])

        return response


class PrintablePaymentReportView(PaymentAccessMixin, TemplateView):
    template_name = "dashboard/payments/printable_report.html"

    def get_context_data(self, **kwargs):
        refresh_dynamic_statuses()
        context = super().get_context_data(**kwargs)
        filter_form = PaymentFilterForm(self.request.GET or None)
        data = get_cleaned_form_data(filter_form)
        context["filter_form"] = filter_form
        context.update(get_dashboard_metrics(data))
        context.update(get_due_reports(data))
        return context


class MyPaymentRecordsView(LoginRequiredMixin, TemplateView):
    template_name = "dashboard/payments/my_records.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        assignments = (
            StaffAssignment.objects.filter(staff_member=self.request.user)
            .select_related("event")
            .prefetch_related(
                Prefetch("payments", queryset=StaffPayment.objects.select_related("paid_by"))
            )
        )
        payments = StaffPayment.objects.filter(assignment__staff_member=self.request.user).select_related(
            "assignment",
            "assignment__event",
            "paid_by",
        )
        context["assignments"] = assignments
        context["payments"] = payments
        return context
