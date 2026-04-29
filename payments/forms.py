from django import forms

from studio.models import Booking, User

from .models import (
    EXPENSE_CATEGORY_CHOICES,
    EXPENSE_ENTRY_TYPE_CHOICES,
    PAYMENT_STATUS_CHOICES,
    ClientPayment,
    EventPaymentSummary,
    ExpenseItem,
    ExpensePayment,
    StaffAssignment,
    StaffPayment,
)
from .permissions import can_override_overpayment


class StyledFormMixin:
    def _apply_styles(self):
        for _, field in self.fields.items():
            if isinstance(field.widget, forms.CheckboxInput):
                field.widget.attrs.update({"class": "form-check-input"})
            elif isinstance(field.widget, forms.SelectMultiple):
                field.widget.attrs.update({"class": "form-select", "size": 8})
            else:
                field.widget.attrs.update({"class": "form-control"})

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_styles()


class PaymentManagedFormMixin:
    parent_field_name = None

    def __init__(self, *args, user=None, parent_object=None, **kwargs):
        self.user = user
        self.parent_object = parent_object
        super().__init__(*args, **kwargs)
        if self.parent_object and self.parent_field_name:
            setattr(self.instance, self.parent_field_name, self.parent_object)
        self._configure_parent_field()
        self._configure_override_fields()

    def _configure_parent_field(self):
        if self.parent_field_name and self.parent_field_name in self.fields and self.parent_object:
            self.fields.pop(self.parent_field_name)

    def _configure_override_fields(self):
        if "override_note" in self.fields:
            self.fields["override_note"].required = False
        if not can_override_overpayment(self.user):
            self.fields.pop("overpayment_override", None)
            self.fields.pop("override_note", None)


class EventPaymentSummaryForm(StyledFormMixin, forms.ModelForm):
    def __init__(self, *args, user=None, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)

    class Meta:
        model = EventPaymentSummary
        fields = ["package_amount", "discount_amount", "due_date", "allow_overpayment", "note"]
        widgets = {
            "due_date": forms.DateInput(attrs={"type": "date"}),
            "note": forms.Textarea(attrs={"rows": 3}),
        }


class ClientPaymentForm(PaymentManagedFormMixin, StyledFormMixin, forms.ModelForm):
    parent_field_name = "event_summary"

    class Meta:
        model = ClientPayment
        fields = [
            "event_summary",
            "amount",
            "payment_date",
            "payment_method",
            "reference_number",
            "is_advance",
            "proof_file",
            "overpayment_override",
            "override_note",
            "note",
        ]
        widgets = {
            "payment_date": forms.DateInput(attrs={"type": "date"}),
            "note": forms.Textarea(attrs={"rows": 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if "event_summary" in self.fields:
            self.fields["event_summary"].queryset = EventPaymentSummary.objects.select_related("event")


class StaffAssignmentForm(PaymentManagedFormMixin, StyledFormMixin, forms.ModelForm):
    parent_field_name = "event"

    class Meta:
        model = StaffAssignment
        fields = [
            "event",
            "staff_member",
            "freelancer_name",
            "freelancer_contact",
            "role",
            "agreed_amount",
            "due_date",
            "allow_overpayment",
            "note",
        ]
        widgets = {
            "due_date": forms.DateInput(attrs={"type": "date"}),
            "note": forms.Textarea(attrs={"rows": 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if "event" in self.fields:
            self.fields["event"].queryset = Booking.objects.all()
        self.fields["staff_member"].queryset = User.objects.filter(is_active=True).select_related("role")


class StaffPaymentForm(PaymentManagedFormMixin, StyledFormMixin, forms.ModelForm):
    parent_field_name = "assignment"

    class Meta:
        model = StaffPayment
        fields = [
            "assignment",
            "amount",
            "payment_date",
            "payment_method",
            "reference_number",
            "is_advance",
            "proof_file",
            "overpayment_override",
            "override_note",
            "note",
        ]
        widgets = {
            "payment_date": forms.DateInput(attrs={"type": "date"}),
            "note": forms.Textarea(attrs={"rows": 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if "assignment" in self.fields:
            self.fields["assignment"].queryset = StaffAssignment.objects.select_related("event", "staff_member")


class ExpenseItemForm(PaymentManagedFormMixin, StyledFormMixin, forms.ModelForm):
    parent_field_name = "event"

    class Meta:
        model = ExpenseItem
        fields = [
            "event",
            "entry_type",
            "category",
            "item_name",
            "vendor_name",
            "amount",
            "incurred_on",
            "due_date",
            "allow_overpayment",
            "receipt_file",
            "note",
        ]
        widgets = {
            "incurred_on": forms.DateInput(attrs={"type": "date"}),
            "due_date": forms.DateInput(attrs={"type": "date"}),
            "note": forms.Textarea(attrs={"rows": 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if "event" in self.fields:
            self.fields["event"].queryset = Booking.objects.all()


class ExpensePaymentForm(PaymentManagedFormMixin, StyledFormMixin, forms.ModelForm):
    parent_field_name = "item"

    class Meta:
        model = ExpensePayment
        fields = [
            "item",
            "amount",
            "payment_date",
            "payment_method",
            "reference_number",
            "proof_file",
            "overpayment_override",
            "override_note",
            "note",
        ]
        widgets = {
            "payment_date": forms.DateInput(attrs={"type": "date"}),
            "note": forms.Textarea(attrs={"rows": 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if "item" in self.fields:
            self.fields["item"].queryset = ExpenseItem.objects.select_related("event")


class PaymentFilterForm(StyledFormMixin, forms.Form):
    query = forms.CharField(required=False, label="Search")
    event = forms.ModelChoiceField(queryset=Booking.objects.none(), required=False)
    payment_status = forms.ChoiceField(
        choices=[("", "All statuses")] + PAYMENT_STATUS_CHOICES,
        required=False,
    )
    date_from = forms.DateField(required=False, widget=forms.DateInput(attrs={"type": "date"}))
    date_to = forms.DateField(required=False, widget=forms.DateInput(attrs={"type": "date"}))

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["event"].queryset = Booking.objects.all()


class LedgerFilterForm(PaymentFilterForm):
    transaction_type = forms.ChoiceField(
        choices=[("", "All transactions"), ("income", "Income"), ("expense", "Expense")],
        required=False,
    )
    source_type = forms.ChoiceField(
        choices=[
            ("", "All sources"),
            ("client_payment", "Client Payments"),
            ("staff_payment", "Staff Payments"),
            ("expense_payment", "Expenses"),
            ("rental_payment", "Rentals"),
        ],
        required=False,
    )


class ExpenseCategoryDisplayForm(StyledFormMixin, forms.Form):
    entry_type = forms.ChoiceField(choices=EXPENSE_ENTRY_TYPE_CHOICES, required=False)
    category = forms.ChoiceField(choices=[("", "All categories")] + EXPENSE_CATEGORY_CHOICES, required=False)
