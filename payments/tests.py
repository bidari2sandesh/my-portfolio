from datetime import timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone

from studio.models import Booking, User

from .models import ClientPayment, EventPaymentSummary, ExpenseItem, ExpensePayment, StaffAssignment, StaffPayment, TransactionLedger


class PaymentModelsTestCase(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="paytester",
            email="paytester@example.com",
            password="secret123",
        )
        self.booking = Booking.objects.create(
            client_name="Aarav & Mira",
            email="client@example.com",
            phone="+9779800000000",
            event_type="wedding",
            event_date=timezone.localdate() + timedelta(days=15),
            location="Kathmandu",
            message="Need full wedding coverage.",
        )
        self.summary = self.booking.payment_summary

    def test_client_payment_updates_summary_and_ledger(self):
        summary = self.summary
        summary.package_amount = Decimal("1200.00")
        summary.discount_amount = Decimal("100.00")
        summary.save()

        ClientPayment.objects.create(
            event_summary=summary,
            amount=Decimal("400.00"),
            payment_date=timezone.localdate(),
            payment_method="bank_transfer",
            reference_number="CLI-1001",
            is_advance=True,
            received_by=self.user,
        )

        summary.refresh_from_db()
        self.assertEqual(summary.final_payable_amount, Decimal("1100.00"))
        self.assertEqual(summary.total_received, Decimal("400.00"))
        self.assertEqual(summary.advance_received, Decimal("400.00"))
        self.assertEqual(summary.remaining_due, Decimal("700.00"))
        self.assertEqual(summary.payment_status, "partial")

        ledger = TransactionLedger.objects.get(source_type="client_payment")
        self.assertEqual(ledger.transaction_type, "income")
        self.assertEqual(ledger.amount, Decimal("400.00"))
        self.assertEqual(ledger.event, self.booking)

    def test_staff_and_expense_payments_update_due_balances(self):
        assignment = StaffAssignment.objects.create(
            event=self.booking,
            staff_member=self.user,
            role="photographer",
            agreed_amount=Decimal("500.00"),
        )
        StaffPayment.objects.create(
            assignment=assignment,
            amount=Decimal("150.00"),
            payment_date=timezone.localdate(),
            payment_method="cash",
            paid_by=self.user,
        )

        expense_item = ExpenseItem.objects.create(
            event=self.booking,
            entry_type="expense",
            category="travel",
            item_name="Travel",
            amount=Decimal("220.00"),
            incurred_on=timezone.localdate(),
        )
        ExpensePayment.objects.create(
            item=expense_item,
            amount=Decimal("70.00"),
            payment_date=timezone.localdate(),
            payment_method="online",
            paid_by=self.user,
        )

        assignment.refresh_from_db()
        expense_item.refresh_from_db()

        self.assertEqual(assignment.total_paid, Decimal("150.00"))
        self.assertEqual(assignment.remaining_due, Decimal("350.00"))
        self.assertEqual(assignment.payment_status, "partial")
        self.assertEqual(expense_item.paid_amount, Decimal("70.00"))
        self.assertEqual(expense_item.due_amount, Decimal("150.00"))
        self.assertEqual(expense_item.payment_status, "partial")
        self.assertEqual(TransactionLedger.objects.filter(transaction_type="expense").count(), 2)

    def test_overpayment_is_blocked_without_override(self):
        summary = self.summary
        summary.package_amount = Decimal("500.00")
        summary.discount_amount = Decimal("0.00")
        summary.save()

        with self.assertRaises(ValidationError):
            ClientPayment.objects.create(
                event_summary=summary,
                amount=Decimal("600.00"),
                payment_date=timezone.localdate(),
                payment_method="cash",
                received_by=self.user,
            )
