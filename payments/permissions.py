from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.shortcuts import redirect

from core.permissions import can_access_module


def can_manage_payments(user, write=False):
    return can_access_module(user, "payments", write=write)


def can_override_overpayment(user):
    return can_manage_payments(user, write=True)


class PaymentAccessMixin(LoginRequiredMixin, UserPassesTestMixin):
    write_required = False

    def test_func(self):
        return can_manage_payments(self.request.user, write=self.write_required)

    def handle_no_permission(self):
        if not self.request.user.is_authenticated:
            return LoginRequiredMixin.handle_no_permission(self)
        messages.error(self.request, "You do not have permission to access payment management.")
        return redirect("studio:dashboard")


class PaymentWriteAccessMixin(PaymentAccessMixin):
    write_required = True
