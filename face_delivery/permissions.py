from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.shortcuts import redirect
from django.urls import reverse
from django.utils import timezone

from core.permissions import can_access_module

from face_delivery.exceptions import InvalidEventAccessError
from studio.auth_utils import default_dashboard_url, is_client_user


def can_manage_face_delivery(user, write=False):
    return can_access_module(user, "face_delivery", write=write)


class FaceDeliveryAccessMixin(LoginRequiredMixin, UserPassesTestMixin):
    write_required = False

    def test_func(self):
        return can_manage_face_delivery(self.request.user, write=self.write_required)

    def handle_no_permission(self):
        if not self.request.user.is_authenticated:
            return LoginRequiredMixin.handle_no_permission(self)
        if is_client_user(self.request.user):
            messages.error(self.request, "This page is available to admin or staff accounts only.")
            return redirect(default_dashboard_url(self.request.user))
        messages.error(self.request, "You do not have permission to access AI photo delivery.")
        return redirect(default_dashboard_url(self.request.user))


class FaceDeliveryWriteMixin(FaceDeliveryAccessMixin):
    write_required = True


class ClientPortalAccessMixin(LoginRequiredMixin, UserPassesTestMixin):
    def test_func(self):
        return self.request.user.is_authenticated and getattr(self.request.user, "is_client_account", False)

    def handle_no_permission(self):
        if not self.request.user.is_authenticated:
            login_url = reverse("studio:login")
            return redirect(f"{login_url}?next={self.request.get_full_path()}")
        messages.error(self.request, "This client portal page is available to client accounts only.")
        return redirect(default_dashboard_url(self.request.user))


def validate_public_access(access):
    if not access.is_active:
        raise InvalidEventAccessError("This client gallery link has been disabled.")
    if access.expires_at and access.expires_at <= timezone.now():
        raise InvalidEventAccessError("This client gallery link has expired.")
