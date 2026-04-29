from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect

from core.permissions import can_access_module

from .auth_utils import default_dashboard_url, is_admin_user, is_client_user


def auth_role_required(*allowed_roles):
    def decorator(view_func):
        @login_required
        @wraps(view_func)
        def _wrapped(request, *args, **kwargs):
            user = request.user
            role = getattr(user, "account_type", "")
            if role in allowed_roles or (is_admin_user(user) and "admin" in allowed_roles):
                return view_func(request, *args, **kwargs)
            messages.error(request, "You do not have access to that dashboard.")
            return redirect(default_dashboard_url(user))

        return _wrapped

    return decorator


def module_permission_required(module, write=False):
    def decorator(view_func):
        @login_required
        @wraps(view_func)
        def _wrapped(request, *args, **kwargs):
            user = request.user
            if is_client_user(user):
                messages.error(request, "This page is available to admin or staff accounts only.")
                return redirect(default_dashboard_url(user))
            if not can_access_module(user, module, write=write):
                messages.error(request, "You do not have permission to access this section.")
                return redirect(default_dashboard_url(user))
            return view_func(request, *args, **kwargs)

        return _wrapped

    return decorator
