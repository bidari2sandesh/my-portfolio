from datetime import timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.utils import timezone

from payments.models import ClientPayment, EventPaymentSummary, ExpenseItem, ExpensePayment, StaffAssignment, StaffPayment
from studio.models import Booking, User


class Command(BaseCommand):
    help = "Seed demo payment records for existing bookings"

    def handle(self, *args, **kwargs):
        bookings = Booking.objects.order_by("event_date")[:5]
        if not bookings:
            self.stdout.write(self.style.WARNING("No bookings found. Seed the main demo data first."))
            return

        staff_users = list(User.objects.filter(is_active=True, is_superuser=False)[:3])
        if not staff_users:
            self.stdout.write(self.style.WARNING("No staff users found. Seed the main demo data first."))
            return

        today = timezone.localdate()

        for index, booking in enumerate(bookings, start=1):
            summary, _ = EventPaymentSummary.objects.get_or_create(
                event=booking,
                defaults={
                    "package_amount": Decimal("2500.00") + Decimal(index * 500),
                    "discount_amount": Decimal("150.00") if index % 2 else Decimal("0.00"),
                    "due_date": booking.event_date - timedelta(days=5),
                    "note": "Demo finance profile for payment tracking.",
                },
            )
            if summary.package_amount == 0:
                summary.package_amount = Decimal("2500.00") + Decimal(index * 500)
                summary.discount_amount = Decimal("150.00") if index % 2 else Decimal("0.00")
                summary.due_date = booking.event_date - timedelta(days=5)
                summary.note = "Demo finance profile for payment tracking."
                summary.save()

            if not summary.client_payments.exists():
                ClientPayment.objects.create(
                    event_summary=summary,
                    amount=Decimal("1000.00") + Decimal(index * 100),
                    payment_date=today - timedelta(days=10 - index),
                    payment_method="bank_transfer",
                    reference_number=f"CPAY-{booking.id}-{index}",
                    is_advance=True,
                    note="Advance collected at the time of booking confirmation.",
                    received_by=staff_users[0],
                )
                if index % 2 == 0:
                    ClientPayment.objects.create(
                        event_summary=summary,
                        amount=Decimal("500.00"),
                        payment_date=today - timedelta(days=2),
                        payment_method="online",
                        reference_number=f"CPAY-FINAL-{booking.id}",
                        note="Second installment from client.",
                        received_by=staff_users[0],
                    )

            if not booking.staff_assignments.exists():
                primary_assignment = StaffAssignment.objects.create(
                    event=booking,
                    staff_member=staff_users[min(index - 1, len(staff_users) - 1)],
                    role="photographer",
                    agreed_amount=Decimal("600.00"),
                    due_date=booking.event_date + timedelta(days=1),
                    note="Lead coverage assignment.",
                )
                StaffPayment.objects.create(
                    assignment=primary_assignment,
                    amount=Decimal("300.00"),
                    payment_date=today - timedelta(days=1),
                    payment_method="cash",
                    reference_number=f"SPAY-{booking.id}",
                    is_advance=True,
                    note="Advance payout to secure assignment.",
                    paid_by=staff_users[0],
                )
                secondary_assignment = StaffAssignment.objects.create(
                    event=booking,
                    freelancer_name=f"Freelancer Editor {index}",
                    freelancer_contact=f"+977-98000{index:03d}",
                    role="editor",
                    agreed_amount=Decimal("350.00"),
                    due_date=booking.event_date + timedelta(days=5),
                    note="Post-production editing support.",
                )
                if index % 2:
                    StaffPayment.objects.create(
                        assignment=secondary_assignment,
                        amount=Decimal("150.00"),
                        payment_date=today,
                        payment_method="online",
                        reference_number=f"SPAY-EDIT-{booking.id}",
                        note="Partial editing payment.",
                        paid_by=staff_users[0],
                    )

            if not booking.expense_items.exists():
                travel = ExpenseItem.objects.create(
                    event=booking,
                    entry_type="expense",
                    category="travel",
                    item_name="Travel and fuel",
                    vendor_name="Local transport",
                    amount=Decimal("180.00"),
                    incurred_on=booking.event_date,
                    due_date=booking.event_date,
                    note="Team travel cost for event day.",
                    created_by=staff_users[0],
                )
                ExpensePayment.objects.create(
                    item=travel,
                    amount=Decimal("180.00"),
                    payment_date=booking.event_date,
                    payment_method="cash",
                    reference_number=f"EXP-{booking.id}",
                    note="Travel reimbursed in full.",
                    paid_by=staff_users[0],
                )
                rental = ExpenseItem.objects.create(
                    event=booking,
                    entry_type="rental",
                    category="camera_rental",
                    item_name="Backup camera body rental",
                    vendor_name="Prime Rentals",
                    amount=Decimal("250.00"),
                    incurred_on=booking.event_date,
                    due_date=booking.event_date + timedelta(days=2),
                    note="Backup camera for full-day coverage.",
                    created_by=staff_users[0],
                )
                if index % 2 == 0:
                    ExpensePayment.objects.create(
                        item=rental,
                        amount=Decimal("100.00"),
                        payment_date=today,
                        payment_method="bank_transfer",
                        reference_number=f"RENT-{booking.id}",
                        note="Partial rental payment.",
                        paid_by=staff_users[0],
                    )

        self.stdout.write(self.style.SUCCESS("Payment demo data seeded successfully."))
