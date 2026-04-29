from decimal import Decimal

from django.conf import settings
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import ObjectDoesNotExist, ValidationError
from django.core.validators import FileExtensionValidator, MinValueValidator
from django.db import models
from django.db.models import Sum
from django.utils import timezone

from studio.models import TimeStampedModel


ZERO = Decimal("0.00")

PAYMENT_STATUS_CHOICES = [
    ("unpaid", "Unpaid"),
    ("partial", "Partial"),
    ("paid", "Paid"),
    ("overdue", "Overdue"),
]

PAYMENT_METHOD_CHOICES = [
    ("cash", "Cash"),
    ("bank_transfer", "Bank Transfer"),
    ("card", "Card"),
    ("online", "Online"),
]

STAFF_ROLE_CHOICES = [
    ("photographer", "Photographer"),
    ("videographer", "Videographer"),
    ("editor", "Editor"),
    ("coordinator", "Coordinator"),
    ("helper", "Helper"),
    ("freelancer", "Freelancer"),
    ("other", "Other"),
]

EXPENSE_ENTRY_TYPE_CHOICES = [
    ("expense", "Expense"),
    ("rental", "Rental"),
]

EXPENSE_CATEGORY_CHOICES = [
    ("travel", "Travel"),
    ("food", "Food"),
    ("equipment_transport", "Equipment Transport"),
    ("editing_cost", "Editing Cost"),
    ("helper_cost", "Helper Cost"),
    ("miscellaneous", "Miscellaneous"),
    ("camera_rental", "Camera Rental"),
    ("lens_rental", "Lens Rental"),
    ("light_rental", "Light Rental"),
    ("decoration_rental", "Decoration Rental"),
    ("album_material_cost", "Album Material Cost"),
    ("frame_cost", "Frame Cost"),
    ("other_rental", "Other Rented Equipment"),
]

EXPENSE_CATEGORY_GROUPS = {
    "expense": {
        "travel",
        "food",
        "equipment_transport",
        "editing_cost",
        "helper_cost",
        "miscellaneous",
    },
    "rental": {
        "camera_rental",
        "lens_rental",
        "light_rental",
        "decoration_rental",
        "album_material_cost",
        "frame_cost",
        "other_rental",
    },
}

TRANSACTION_TYPE_CHOICES = [
    ("income", "Income"),
    ("expense", "Expense"),
]

LEDGER_SOURCE_CHOICES = [
    ("client_payment", "Client Payment"),
    ("staff_payment", "Staff Payment"),
    ("expense_payment", "Expense Payment"),
    ("rental_payment", "Rental Payment"),
]

PROOF_VALIDATORS = [
    FileExtensionValidator(allowed_extensions=["jpg", "jpeg", "png", "pdf", "webp"])
]


def payment_proof_upload_to(instance, filename):
    return f"payments/proofs/{filename}"


def payment_receipt_upload_to(instance, filename):
    return f"payments/receipts/{filename}"


def today_local():
    return timezone.localdate()


def decimal_or_zero(value):
    return value if value is not None else ZERO


class EventPaymentSummary(TimeStampedModel):
    event = models.OneToOneField(
        "studio.Booking",
        on_delete=models.CASCADE,
        related_name="payment_summary",
    )
    package_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=ZERO,
        validators=[MinValueValidator(ZERO)],
    )
    discount_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=ZERO,
        validators=[MinValueValidator(ZERO)],
    )
    final_payable_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=ZERO,
        editable=False,
    )
    total_received = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=ZERO,
        editable=False,
    )
    advance_received = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=ZERO,
        editable=False,
    )
    remaining_due = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=ZERO,
        editable=False,
    )
    payment_status = models.CharField(
        max_length=20,
        choices=PAYMENT_STATUS_CHOICES,
        default="unpaid",
    )
    due_date = models.DateField(blank=True, null=True)
    allow_overpayment = models.BooleanField(default=False)
    note = models.TextField(blank=True)

    class Meta:
        ordering = ["event__event_date", "event__client_name"]
        verbose_name = "Event Payment Summary"
        verbose_name_plural = "Event Payment Summaries"

    def __str__(self):
        return f"{self.event.client_name} - {self.event.event_date}"

    @property
    def client_name(self):
        return self.event.client_name

    @property
    def effective_due_date(self):
        return self.due_date or self.event.event_date

    @property
    def overpaid_amount(self):
        if self.total_received > self.final_payable_amount:
            return self.total_received - self.final_payable_amount
        return ZERO

    @property
    def total_staff_payable(self):
        return decimal_or_zero(self.event.staff_assignments.aggregate(total=Sum("agreed_amount"))["total"])

    @property
    def total_staff_paid(self):
        return decimal_or_zero(self.event.staff_assignments.aggregate(total=Sum("total_paid"))["total"])

    @property
    def total_expense_amount(self):
        return decimal_or_zero(
            self.event.expense_items.filter(entry_type="expense").aggregate(total=Sum("amount"))["total"]
        )

    @property
    def total_expense_paid(self):
        return decimal_or_zero(
            self.event.expense_items.filter(entry_type="expense").aggregate(total=Sum("paid_amount"))["total"]
        )

    @property
    def total_rental_amount(self):
        return decimal_or_zero(
            self.event.expense_items.filter(entry_type="rental").aggregate(total=Sum("amount"))["total"]
        )

    @property
    def total_rental_paid(self):
        return decimal_or_zero(
            self.event.expense_items.filter(entry_type="rental").aggregate(total=Sum("paid_amount"))["total"]
        )

    @property
    def total_outgoing_committed(self):
        return self.total_staff_payable + self.total_expense_amount + self.total_rental_amount

    @property
    def total_outgoing_paid(self):
        return self.total_staff_paid + self.total_expense_paid + self.total_rental_paid

    @property
    def gross_income(self):
        return self.final_payable_amount

    @property
    def cash_balance(self):
        return self.total_received - self.total_outgoing_paid

    @property
    def estimated_profit(self):
        return self.final_payable_amount - self.total_outgoing_committed

    def clean(self):
        super().clean()
        if self.discount_amount > self.package_amount:
            raise ValidationError({"discount_amount": "Discount cannot exceed the package amount."})

    def compute_final_payable(self):
        value = self.package_amount - self.discount_amount
        return value if value > ZERO else ZERO

    def resolve_status(self, remaining_due, total_received):
        if remaining_due <= ZERO:
            return "paid"
        if self.effective_due_date and self.effective_due_date < today_local():
            return "overdue"
        if total_received > ZERO:
            return "partial"
        return "unpaid"

    def recalculate(self, commit=True):
        totals = self.client_payments.aggregate(
            total=Sum("amount"),
            advance=Sum("amount", filter=models.Q(is_advance=True)),
        )
        final_payable = self.compute_final_payable()
        total_received = decimal_or_zero(totals["total"])
        advance_received = decimal_or_zero(totals["advance"])
        remaining_due = final_payable - total_received
        if remaining_due < ZERO:
            remaining_due = ZERO
        payment_status = self.resolve_status(remaining_due, total_received)

        self.final_payable_amount = final_payable
        self.total_received = total_received
        self.advance_received = advance_received
        self.remaining_due = remaining_due
        self.payment_status = payment_status

        if commit and self.pk:
            type(self).objects.filter(pk=self.pk).update(
                final_payable_amount=final_payable,
                total_received=total_received,
                advance_received=advance_received,
                remaining_due=remaining_due,
                payment_status=payment_status,
                updated_at=timezone.now(),
            )
        return self

    def save(self, *args, **kwargs):
        self.full_clean()
        self.final_payable_amount = self.compute_final_payable()
        super().save(*args, **kwargs)
        self.recalculate(commit=True)


class AbstractPaymentRecord(TimeStampedModel):
    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    payment_date = models.DateField(default=today_local)
    payment_method = models.CharField(
        max_length=20,
        choices=PAYMENT_METHOD_CHOICES,
        default="cash",
    )
    reference_number = models.CharField(max_length=120, blank=True)
    note = models.TextField(blank=True)
    proof_file = models.FileField(
        upload_to=payment_proof_upload_to,
        blank=True,
        null=True,
        validators=PROOF_VALIDATORS,
    )
    overpayment_override = models.BooleanField(default=False)
    override_note = models.CharField(max_length=255, blank=True)

    class Meta:
        abstract = True
        ordering = ["-payment_date", "-created_at"]

    def get_parent_total(self):
        raise NotImplementedError

    def get_parent_allow_overpayment(self):
        raise NotImplementedError

    def get_sibling_queryset(self):
        raise NotImplementedError

    def sync_parent(self):
        raise NotImplementedError

    def get_ledger_source_type(self):
        raise NotImplementedError

    def get_ledger_transaction_type(self):
        raise NotImplementedError

    def get_event(self):
        raise NotImplementedError

    def get_actor(self):
        raise NotImplementedError

    def validate_overpayment(self):
        try:
            sibling_queryset = self.get_sibling_queryset()
            parent_total = self.get_parent_total()
            parent_allow_overpayment = self.get_parent_allow_overpayment()
        except (AttributeError, ObjectDoesNotExist):
            return

        other_total = decimal_or_zero(sibling_queryset.exclude(pk=self.pk).aggregate(total=Sum("amount"))["total"])
        remaining_before_current = parent_total - other_total
        if remaining_before_current < ZERO:
            remaining_before_current = ZERO

        if self.amount > remaining_before_current and not (parent_allow_overpayment or self.overpayment_override):
            raise ValidationError(
                {"amount": f"Amount exceeds the remaining due of {remaining_before_current}."}
            )
        if self.overpayment_override and not self.override_note.strip():
            raise ValidationError({"override_note": "Please record why overpayment was allowed."})

    def clean(self):
        super().clean()
        self.validate_overpayment()

    def sync_ledger(self):
        TransactionLedger.sync_from_source(self)

    def delete_ledger(self):
        TransactionLedger.delete_for_source(self)

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)
        self.sync_parent()
        self.sync_ledger()

    def delete(self, *args, **kwargs):
        parent_sync = self.sync_parent
        self.delete_ledger()
        result = super().delete(*args, **kwargs)
        parent_sync()
        return result


class ClientPayment(AbstractPaymentRecord):
    event_summary = models.ForeignKey(
        EventPaymentSummary,
        on_delete=models.CASCADE,
        related_name="client_payments",
    )
    received_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name="client_payments_received",
    )
    is_advance = models.BooleanField(default=False)

    class Meta(AbstractPaymentRecord.Meta):
        verbose_name = "Client Payment"
        verbose_name_plural = "Client Payments"

    def __str__(self):
        return f"{self.event_summary.client_name} - {self.amount}"

    @property
    def event(self):
        return self.event_summary.event

    @property
    def client_name(self):
        return self.event_summary.client_name

    def get_parent_total(self):
        return self.event_summary.final_payable_amount

    def get_parent_allow_overpayment(self):
        return self.event_summary.allow_overpayment

    def get_sibling_queryset(self):
        return self.event_summary.client_payments.all()

    def sync_parent(self):
        self.event_summary.recalculate(commit=True)

    def get_ledger_source_type(self):
        return "client_payment"

    def get_ledger_transaction_type(self):
        return "income"

    def get_event(self):
        return self.event_summary.event

    def get_actor(self):
        return self.received_by


class StaffAssignment(TimeStampedModel):
    event = models.ForeignKey(
        "studio.Booking",
        on_delete=models.CASCADE,
        related_name="staff_assignments",
    )
    staff_member = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name="payment_assignments",
    )
    freelancer_name = models.CharField(max_length=150, blank=True)
    freelancer_contact = models.CharField(max_length=80, blank=True)
    role = models.CharField(max_length=30, choices=STAFF_ROLE_CHOICES, default="photographer")
    agreed_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(ZERO)],
    )
    advance_given = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=ZERO,
        editable=False,
    )
    total_paid = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=ZERO,
        editable=False,
    )
    remaining_due = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=ZERO,
        editable=False,
    )
    payment_status = models.CharField(
        max_length=20,
        choices=PAYMENT_STATUS_CHOICES,
        default="unpaid",
    )
    due_date = models.DateField(blank=True, null=True)
    allow_overpayment = models.BooleanField(default=False)
    note = models.TextField(blank=True)

    class Meta:
        ordering = ["event__event_date", "role", "freelancer_name", "staff_member__full_name"]
        verbose_name = "Staff / Freelancer Assignment"
        verbose_name_plural = "Staff / Freelancer Assignments"

    def __str__(self):
        return f"{self.payee_name} - {self.get_role_display()}"

    @property
    def payee_name(self):
        if self.staff_member:
            return self.staff_member.display_name
        return self.freelancer_name

    @property
    def effective_due_date(self):
        return self.due_date or self.event.event_date

    def clean(self):
        super().clean()
        freelancer_name = (self.freelancer_name or "").strip()
        if bool(self.staff_member) == bool(freelancer_name):
            raise ValidationError(
                "Select a staff member or enter a freelancer name, but not both."
            )

    def resolve_status(self, remaining_due, total_paid):
        if remaining_due <= ZERO:
            return "paid"
        if self.effective_due_date and self.effective_due_date < today_local():
            return "overdue"
        if total_paid > ZERO:
            return "partial"
        return "unpaid"

    def recalculate(self, commit=True):
        totals = self.payments.aggregate(
            total=Sum("amount"),
            advance=Sum("amount", filter=models.Q(is_advance=True)),
        )
        total_paid = decimal_or_zero(totals["total"])
        advance_given = decimal_or_zero(totals["advance"])
        remaining_due = self.agreed_amount - total_paid
        if remaining_due < ZERO:
            remaining_due = ZERO
        payment_status = self.resolve_status(remaining_due, total_paid)

        self.total_paid = total_paid
        self.advance_given = advance_given
        self.remaining_due = remaining_due
        self.payment_status = payment_status

        if commit and self.pk:
            type(self).objects.filter(pk=self.pk).update(
                total_paid=total_paid,
                advance_given=advance_given,
                remaining_due=remaining_due,
                payment_status=payment_status,
                updated_at=timezone.now(),
            )
        return self

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)
        self.recalculate(commit=True)


class StaffPayment(AbstractPaymentRecord):
    assignment = models.ForeignKey(
        StaffAssignment,
        on_delete=models.CASCADE,
        related_name="payments",
    )
    paid_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name="staff_payments_processed",
    )
    is_advance = models.BooleanField(default=False)

    class Meta(AbstractPaymentRecord.Meta):
        verbose_name = "Staff Payment"
        verbose_name_plural = "Staff Payments"

    def __str__(self):
        return f"{self.assignment.payee_name} - {self.amount}"

    @property
    def event(self):
        return self.assignment.event

    def get_parent_total(self):
        return self.assignment.agreed_amount

    def get_parent_allow_overpayment(self):
        return self.assignment.allow_overpayment

    def get_sibling_queryset(self):
        return self.assignment.payments.all()

    def sync_parent(self):
        self.assignment.recalculate(commit=True)

    def get_ledger_source_type(self):
        return "staff_payment"

    def get_ledger_transaction_type(self):
        return "expense"

    def get_event(self):
        return self.assignment.event

    def get_actor(self):
        return self.paid_by


class ExpenseItem(TimeStampedModel):
    event = models.ForeignKey(
        "studio.Booking",
        on_delete=models.CASCADE,
        related_name="expense_items",
    )
    entry_type = models.CharField(
        max_length=20,
        choices=EXPENSE_ENTRY_TYPE_CHOICES,
        default="expense",
    )
    category = models.CharField(max_length=40, choices=EXPENSE_CATEGORY_CHOICES)
    item_name = models.CharField(max_length=160)
    vendor_name = models.CharField(max_length=150, blank=True)
    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(ZERO)],
    )
    paid_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=ZERO,
        editable=False,
    )
    due_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=ZERO,
        editable=False,
    )
    payment_status = models.CharField(
        max_length=20,
        choices=PAYMENT_STATUS_CHOICES,
        default="unpaid",
    )
    incurred_on = models.DateField(default=today_local)
    due_date = models.DateField(blank=True, null=True)
    allow_overpayment = models.BooleanField(default=False)
    note = models.TextField(blank=True)
    receipt_file = models.FileField(
        upload_to=payment_receipt_upload_to,
        blank=True,
        null=True,
        validators=PROOF_VALIDATORS,
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name="expense_items_created",
    )

    class Meta:
        ordering = ["event__event_date", "entry_type", "category", "item_name"]
        verbose_name = "Expense / Rental Item"
        verbose_name_plural = "Expense / Rental Items"

    def __str__(self):
        return f"{self.item_name} - {self.amount}"

    @property
    def effective_due_date(self):
        return self.due_date or self.incurred_on

    def clean(self):
        super().clean()
        if not self.entry_type or not self.category:
            return
        if self.category not in EXPENSE_CATEGORY_GROUPS.get(self.entry_type, set()):
            raise ValidationError(
                {"category": f"{self.get_entry_type_display()} category is not valid for this entry."}
            )

    def resolve_status(self, due_amount, paid_amount):
        if due_amount <= ZERO:
            return "paid"
        if self.effective_due_date and self.effective_due_date < today_local():
            return "overdue"
        if paid_amount > ZERO:
            return "partial"
        return "unpaid"

    def recalculate(self, commit=True):
        paid_amount = decimal_or_zero(self.payments.aggregate(total=Sum("amount"))["total"])
        due_amount = self.amount - paid_amount
        if due_amount < ZERO:
            due_amount = ZERO
        payment_status = self.resolve_status(due_amount, paid_amount)

        self.paid_amount = paid_amount
        self.due_amount = due_amount
        self.payment_status = payment_status

        if commit and self.pk:
            type(self).objects.filter(pk=self.pk).update(
                paid_amount=paid_amount,
                due_amount=due_amount,
                payment_status=payment_status,
                updated_at=timezone.now(),
            )
        return self

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)
        self.recalculate(commit=True)


class ExpensePayment(AbstractPaymentRecord):
    item = models.ForeignKey(
        ExpenseItem,
        on_delete=models.CASCADE,
        related_name="payments",
    )
    paid_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name="expense_payments_processed",
    )

    class Meta(AbstractPaymentRecord.Meta):
        verbose_name = "Expense / Rental Payment"
        verbose_name_plural = "Expense / Rental Payments"

    def __str__(self):
        return f"{self.item.item_name} - {self.amount}"

    @property
    def event(self):
        return self.item.event

    def get_parent_total(self):
        return self.item.amount

    def get_parent_allow_overpayment(self):
        return self.item.allow_overpayment

    def get_sibling_queryset(self):
        return self.item.payments.all()

    def sync_parent(self):
        self.item.recalculate(commit=True)

    def get_ledger_source_type(self):
        if self.item.entry_type == "rental":
            return "rental_payment"
        return "expense_payment"

    def get_ledger_transaction_type(self):
        return "expense"

    def get_event(self):
        return self.item.event

    def get_actor(self):
        return self.paid_by


class TransactionLedger(TimeStampedModel):
    event = models.ForeignKey(
        "studio.Booking",
        on_delete=models.CASCADE,
        related_name="transactions",
    )
    transaction_type = models.CharField(max_length=20, choices=TRANSACTION_TYPE_CHOICES)
    source_type = models.CharField(max_length=30, choices=LEDGER_SOURCE_CHOICES)
    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE)
    related_object_id = models.PositiveBigIntegerField()
    content_object = GenericForeignKey("content_type", "related_object_id")
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    transaction_date = models.DateField(default=today_local)
    payment_method = models.CharField(max_length=20, choices=PAYMENT_METHOD_CHOICES)
    reference_id = models.CharField(max_length=120, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name="payment_ledger_entries",
    )
    note = models.TextField(blank=True)

    class Meta:
        ordering = ["-transaction_date", "-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["content_type", "related_object_id", "source_type"],
                name="unique_payment_ledger_source",
            )
        ]
        indexes = [
            models.Index(fields=["transaction_type", "transaction_date"]),
            models.Index(fields=["source_type", "transaction_date"]),
        ]

    def __str__(self):
        return f"{self.get_transaction_type_display()} - {self.amount}"

    @classmethod
    def sync_from_source(cls, source):
        content_type = ContentType.objects.get_for_model(source.__class__)
        cls.objects.update_or_create(
            content_type=content_type,
            related_object_id=source.pk,
            source_type=source.get_ledger_source_type(),
            defaults={
                "event": source.get_event(),
                "transaction_type": source.get_ledger_transaction_type(),
                "amount": source.amount,
                "transaction_date": source.payment_date,
                "payment_method": source.payment_method,
                "reference_id": source.reference_number,
                "created_by": source.get_actor(),
                "note": source.note,
            },
        )

    @classmethod
    def delete_for_source(cls, source):
        content_type = ContentType.objects.get_for_model(source.__class__)
        cls.objects.filter(
            content_type=content_type,
            related_object_id=source.pk,
            source_type=source.get_ledger_source_type(),
        ).delete()
