from urllib.parse import urlsplit

from django.urls import reverse


CLIENT_PATH_PREFIXES = ("/client/", "/client-dashboard/")


DEFAULT_STAFF_ROLE_PERMISSIONS = [
    "dashboard:read",
    "bookings:read",
    "bookings:write",
    "inquiries:read",
    "inquiries:write",
]


def is_client_user(user):
    return bool(getattr(user, "is_authenticated", False) and getattr(user, "is_client_account", False))


def is_admin_user(user):
    return bool(getattr(user, "is_authenticated", False) and getattr(user, "is_admin_account", False))


def default_dashboard_url(user):
    if is_client_user(user):
        return reverse("face_delivery:client_dashboard")
    return reverse("studio:dashboard")


def safe_success_url_for_user(user, redirect_url):
    redirect_url = (redirect_url or "").strip()
    if redirect_url:
        next_path = urlsplit(redirect_url).path or redirect_url
        if is_client_user(user):
            if next_path.startswith(CLIENT_PATH_PREFIXES):
                return redirect_url
        elif not next_path.startswith(CLIENT_PATH_PREFIXES):
            return redirect_url
    return default_dashboard_url(user)
