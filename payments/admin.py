from django.contrib import admin

from .models import (
    ClientPayment,
    EventPaymentSummary,
    ExpenseItem,
    ExpensePayment,
    StaffAssignment,
    StaffPayment,
    TransactionLedger,
)


class ClientPaymentInline(admin.TabularInline):
    model = ClientPayment
    extra = 0
    fields = ("amount", "payment_date", "payment_method", "reference_number", "is_advance", "received_by")


class StaffPaymentInline(admin.TabularInline):
    model = StaffPayment
    extra = 0
    fields = ("amount", "payment_date", "payment_method", "reference_number", "is_advance", "paid_by")


class ExpensePaymentInline(admin.TabularInline):
    model = ExpensePayment
    extra = 0
    fields = ("amount", "payment_date", "payment_method", "reference_number", "paid_by")


@admin.register(EventPaymentSummary)
class EventPaymentSummaryAdmin(admin.ModelAdmin):
    list_display = (
        "event",
        "package_amount",
        "final_payable_amount",
        "total_received",
        "remaining_due",
        "payment_status",
    )
    list_filter = ("payment_status", "event__event_type")
    search_fields = ("event__client_name", "event__email", "event__phone", "event__location")
    inlines = [ClientPaymentInline]


@admin.register(StaffAssignment)
class StaffAssignmentAdmin(admin.ModelAdmin):
    list_display = ("event", "payee_name", "role", "agreed_amount", "total_paid", "remaining_due", "payment_status")
    list_filter = ("role", "payment_status")
    search_fields = ("event__client_name", "freelancer_name", "staff_member__full_name", "staff_member__username")
    inlines = [StaffPaymentInline]


@admin.register(ExpenseItem)
class ExpenseItemAdmin(admin.ModelAdmin):
    list_display = ("item_name", "entry_type", "event", "vendor_name", "amount", "due_amount", "payment_status")
    list_filter = ("entry_type", "payment_status", "category")
    search_fields = ("item_name", "vendor_name", "event__client_name", "note")
    inlines = [ExpensePaymentInline]


@admin.register(TransactionLedger)
class TransactionLedgerAdmin(admin.ModelAdmin):
    list_display = ("transaction_date", "event", "source_type", "transaction_type", "amount", "payment_method")
    list_filter = ("transaction_type", "source_type", "payment_method")
    search_fields = ("event__client_name", "reference_id", "note")


@admin.register(ClientPayment)
class ClientPaymentAdmin(admin.ModelAdmin):
    list_display = ("event_summary", "amount", "payment_date", "payment_method", "received_by", "is_advance")
    list_filter = ("payment_method", "is_advance")
    search_fields = ("event_summary__event__client_name", "reference_number", "note")


@admin.register(StaffPayment)
class StaffPaymentAdmin(admin.ModelAdmin):
    list_display = ("assignment", "amount", "payment_date", "payment_method", "paid_by", "is_advance")
    list_filter = ("payment_method", "is_advance")
    search_fields = ("assignment__event__client_name", "assignment__freelancer_name", "reference_number", "note")


@admin.register(ExpensePayment)
class ExpensePaymentAdmin(admin.ModelAdmin):
    list_display = ("item", "amount", "payment_date", "payment_method", "paid_by")
    list_filter = ("payment_method",)
    search_fields = ("item__item_name", "item__event__client_name", "reference_number", "note")
