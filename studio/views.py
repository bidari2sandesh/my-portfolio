import json
from datetime import date, timedelta
from pathlib import Path, PurePosixPath

from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.core.files.storage import default_storage
from django.db.models import Q
from django.http import Http404, HttpResponse, HttpResponseRedirect, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST
from django.views.generic import FormView

from core.media import (
    build_field_file_response,
    build_storage_file_response,
    file_name,
    is_image_name,
    resolve_local_media_name,
)
from core.permissions import can_access_module

from .cms import record_settings_revision, render_custom_page, render_managed_page
from .auth_utils import default_dashboard_url, is_client_user, safe_success_url_for_user
from .forms import (
    BookingForm,
    BookingStatusForm,
    ContactDetailForm,
    ContentBlockForm,
    GalleryAssetFormSet,
    GalleryForm,
    InquiryForm,
    InquiryStatusForm,
    LoginForm,
    MediaForm,
    PackageForm,
    ProfileForm,
    RoleForm,
    ServiceForm,
    SignupForm,
    SocialLinkForm,
    StaffCreateForm,
    StaffUpdateForm,
    StyledPasswordChangeForm,
    TestimonialForm,
    ThemeImportForm,
    ThemePresetSaveForm,
    VideoForm,
    WebsiteSettingForm,
)
from .models import (
    BOOKING_STATUS,
    EVENT_TYPES,
    Booking,
    ContactDetail,
    DashboardNotification,
    GalleryAsset,
    GalleryItem,
    Inquiry,
    MediaFile,
    NOTIFICATION_TYPES,
    NotificationReadState,
    NotificationTypeSetting,
    Package,
    Role,
    Service,
    SiteContentBlock,
    SocialLink,
    Testimonial,
    ThemePreset,
    User,
    VideoItem,
    WebsitePage,
    WebsiteSection,
    WebsiteSetting,
)
from .permissions import auth_role_required, module_permission_required
from .showcase import build_film_player, gallery_assets_for_item
from .theme import apply_theme_settings, resolve_active_theme, serialize_theme_settings, theme_defaults, theme_palette
from .watermark import build_watermarked_image_response


class SharedLoginView(LoginView):
    template_name = "auth/login.html"
    authentication_form = LoginForm
    redirect_authenticated_user = True
    page_kicker = "Unified Access"
    page_title = "Login"
    page_subtitle = "Clients, staff, and admins can all log in here using their own credentials."
    submit_label = "Login"

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            return redirect(default_dashboard_url(request.user))
        return super().dispatch(request, *args, **kwargs)

    def get_success_url(self):
        return safe_success_url_for_user(self.request.user, self.get_redirect_url())

    def form_valid(self, form):
        response = super().form_valid(form)
        if not form.cleaned_data.get("remember_me"):
            self.request.session.set_expiry(0)
        return response

    def get_support_links(self):
        return [
            {"label": "Create an account", "url": reverse("studio:signup")},
            {"label": "Forgot password?", "url": reverse("studio:password_reset")},
            {"label": "Back to home", "url": reverse("studio:home")},
        ]

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            {
                "kicker": self.page_kicker,
                "title": self.page_title,
                "subtitle": self.page_subtitle,
                "submit_label": self.submit_label,
                "support_links": self.get_support_links(),
                "auth_mode": "login",
                "auth_note": "Use the same secure login for client galleries, staff tools, and admin controls.",
                "role_cards": [
                    {"title": "Clients", "copy": "Access private galleries, face search, and downloads."},
                    {"title": "Staff", "copy": "Manage bookings, galleries, media, and operations."},
                    {"title": "Admins", "copy": "Oversee permissions, payments, settings, and delivery tools."},
                ],
            }
        )
        return context


class StaffLoginView(SharedLoginView):
    page_kicker = "Studio Access"
    page_title = "Staff Login"
    page_subtitle = "For studio staff and admins managing bookings, media, operations, and business dashboards."

    def get_support_links(self):
        return [
            {"label": "Client Login", "url": reverse("face_delivery:client_login")},
            {"label": "Create an account", "url": reverse("studio:signup")},
            {"label": "Forgot password?", "url": reverse("studio:password_reset")},
            {"label": "Back to home", "url": reverse("studio:home")},
        ]


class PublicSignupView(FormView):
    template_name = "auth/login.html"
    form_class = SignupForm
    success_url = reverse_lazy("studio:dashboard")
    page_kicker = "Create Account"
    page_title = "Signup"
    page_subtitle = "Create a client or staff account from one shared signup flow."
    submit_label = "Create Account"

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            return redirect(default_dashboard_url(request.user))
        return super().dispatch(request, *args, **kwargs)

    def get_support_links(self):
        return [
            {"label": "Already have an account? Login", "url": reverse("studio:login")},
            {"label": "Back to home", "url": reverse("studio:home")},
        ]

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            {
                "kicker": self.page_kicker,
                "title": self.page_title,
                "subtitle": self.page_subtitle,
                "submit_label": self.submit_label,
                "support_links": self.get_support_links(),
                "auth_mode": "signup",
                "auth_note": "Choose Client or Staff. Admin accounts are created separately for security.",
                "role_cards": [
                    {"title": "Client Signup", "copy": "Best for gallery access, booking follow-up, and downloads."},
                    {"title": "Staff Signup", "copy": "Creates a limited-permission staff account with dashboard access."},
                ],
            }
        )
        return context

    def form_valid(self, form):
        user = form.save()
        login(self.request, user)
        if user.is_client_account:
            from face_delivery.services.client_portal import sync_email_based_accesses

            sync_email_based_accesses(user)
        messages.success(self.request, "Your account has been created and you are now logged in.")
        return redirect(default_dashboard_url(user))


def _prepare_gallery_items(queryset):
    items = list(queryset)
    for item in items:
        item.gallery_assets = gallery_assets_for_item(item)
        item.cover_asset = item.gallery_assets[0] if item.gallery_assets else None
        item.has_video_preview = bool(item.cover_asset and item.cover_asset["kind"] == "video")
    return items


def _prepare_video_items(queryset):
    items = list(queryset)
    for item in items:
        item.player = build_film_player(item)
    return items


def _attach_showcase_media(items, media_urls, attribute="showcase_image"):
    prepared_items = list(items)
    prepared_media = [url for url in media_urls if url]
    for index, item in enumerate(prepared_items):
        setattr(item, attribute, prepared_media[index % len(prepared_media)] if prepared_media else "")
    return prepared_items


def _preferred_showcase_url(url):
    lowered = (url or "").lower()
    return bool(lowered) and "facebook_cover_gbl.jpg" not in lowered


def _public_visual_pool(limit=10):
    gallery_items = _prepare_gallery_items(
        GalleryItem.objects.filter(is_visible=True, is_featured=True)
        .select_related("event")
        .prefetch_related("assets")[:limit]
    )
    videos = _prepare_video_items(
        VideoItem.objects.filter(is_visible=True, is_featured=True).select_related("event")[:limit]
    )

    gallery_items.sort(key=lambda item: 0 if _preferred_showcase_url(item.media_link) else 1)

    media_urls = [item.media_link for item in gallery_items if _preferred_showcase_url(item.media_link)]
    if not media_urls:
        media_urls = [item.media_link for item in gallery_items if item.media_link]
    media_urls.extend(item.thumbnail_link for item in videos if item.thumbnail_link)
    return gallery_items, videos, media_urls


def _public_team_members(limit=4, fallback_media=None):
    members = list(
        User.objects.filter(account_type__in={"admin", "staff"}, status="active", is_active=True)
        .select_related("role")
        .order_by("date_joined")[:limit]
    )
    prepared_media = [url for url in (fallback_media or []) if url]

    for index, member in enumerate(members):
        display_name = member.display_name.strip() or member.username
        parts = [part[:1].upper() for part in display_name.split()[:2] if part]
        member.initials = "".join(parts) or member.username[:2].upper()
        member.showcase_image = member.profile_photo or (
            prepared_media[index % len(prepared_media)] if prepared_media else ""
        )
        member.public_title = (
            member.role.name
            if member.role
            else ("Creative Director" if member.is_admin_account else "Event Specialist")
        )
    return members


def home(request):
    featured_gallery, featured_videos, visual_pool = _public_visual_pool(limit=10)
    context = {
        "services": _attach_showcase_media(Service.objects.filter(is_enabled=True)[:6], visual_pool),
        "gallery_items": featured_gallery,
        "videos": featured_videos,
        "testimonials": Testimonial.objects.filter(is_visible=True)[:4],
        "packages": _attach_showcase_media(Package.objects.filter(is_visible=True)[:3], list(reversed(visual_pool))),
        "content_blocks": SiteContentBlock.objects.filter(is_visible=True),
        "team_members": _public_team_members(fallback_media=visual_pool),
        "booking_form": BookingForm(),
    }
    return render_managed_page(request, "home", context)


def about_page(request):
    gallery_items, videos, visual_pool = _public_visual_pool(limit=8)
    context = {
        "services": _attach_showcase_media(Service.objects.filter(is_enabled=True)[:4], visual_pool),
        "gallery_items": gallery_items[:4],
        "videos": videos[:3],
        "packages": _attach_showcase_media(Package.objects.filter(is_visible=True)[:2], visual_pool),
        "testimonials": Testimonial.objects.filter(is_visible=True)[:3],
        "team_members": _public_team_members(fallback_media=visual_pool),
        "story_blocks": SiteContentBlock.objects.filter(is_visible=True, section__in=["home", "about"])[:3],
    }
    return render_managed_page(request, "about", context)


def services_page(request):
    gallery_items, _, visual_pool = _public_visual_pool(limit=8)
    context = {
        "services": _attach_showcase_media(Service.objects.filter(is_enabled=True), visual_pool),
        "gallery_items": gallery_items[:4],
        "packages": _attach_showcase_media(Package.objects.filter(is_visible=True)[:3], list(reversed(visual_pool))),
        "testimonials": Testimonial.objects.filter(is_visible=True)[:3],
    }
    return render_managed_page(request, "services", context)


def booking_page(request):
    booking_form = BookingForm(prefix="booking")

    if request.method == "POST":
        booking_form = BookingForm(request.POST, prefix="booking")
        if booking_form.is_valid():
            booking_form.save()
            messages.success(request, "Booking request submitted successfully.")
            return redirect("studio:booking")

    gallery_items, _, visual_pool = _public_visual_pool(limit=6)
    context = {
        "booking_form": booking_form,
        "packages": _attach_showcase_media(Package.objects.filter(is_visible=True)[:3], visual_pool),
        "services": _attach_showcase_media(Service.objects.filter(is_enabled=True)[:4], visual_pool),
        "gallery_items": gallery_items[:3],
    }
    return render(request, "public/booking.html", context)


def portfolio_page(request):
    category = request.GET.get("category", "all")
    items = GalleryItem.objects.filter(is_visible=True).select_related("event").prefetch_related("assets")
    if category != "all":
        items = items.filter(category=category)
    prepared_items = _prepare_gallery_items(items)
    return render_managed_page(
        request,
        "portfolio",
        {"gallery_items": prepared_items, "active_category": category},
    )


def portfolio_detail_page(request, pk):
    item = get_object_or_404(
        GalleryItem.objects.filter(is_visible=True).select_related("event").prefetch_related("assets"),
        pk=pk,
    )
    _, _, visual_pool = _public_visual_pool(limit=6)
    item.gallery_assets = gallery_assets_for_item(item)
    item.cover_asset = item.gallery_assets[0] if item.gallery_assets else None
    related_film = None
    if item.event_id:
        related_film = (
            VideoItem.objects.filter(is_visible=True, event_id=item.event_id)
            .select_related("event")
            .first()
        )
        if related_film:
            related_film.player = build_film_player(related_film)
    related_items = _prepare_gallery_items(
        GalleryItem.objects.filter(is_visible=True)
        .exclude(pk=item.pk)
        .filter(category=item.category)
        .select_related("event")
        .prefetch_related("assets")[:6]
    )
    return render(
        request,
        "public/portfolio_detail.html",
        {
            "item": item,
            "related_items": related_items,
            "related_film": related_film,
            "recommended_packages": _attach_showcase_media(Package.objects.filter(is_visible=True)[:3], visual_pool),
            "testimonials": Testimonial.objects.filter(is_visible=True)[:3],
        },
    )


def films_page(request):
    videos = _prepare_video_items(VideoItem.objects.filter(is_visible=True).select_related("event"))
    return render_managed_page(request, "films", {"videos": videos})


def film_detail_page(request, pk):
    item = get_object_or_404(VideoItem.objects.filter(is_visible=True).select_related("event"), pk=pk)
    item.player = build_film_player(item)
    related_videos = _prepare_video_items(
        VideoItem.objects.filter(is_visible=True)
        .exclude(pk=item.pk)
        .select_related("event")[:6]
    )
    return render(
        request,
        "public/film_detail.html",
        {"item": item, "videos": related_videos},
    )


def package_page(request):
    gallery_items, _, visual_pool = _public_visual_pool(limit=8)
    context = {
        "packages": _attach_showcase_media(Package.objects.filter(is_visible=True), visual_pool),
        "services": _attach_showcase_media(Service.objects.filter(is_enabled=True)[:4], visual_pool),
        "gallery_items": gallery_items[:3],
        "testimonials": Testimonial.objects.filter(is_visible=True)[:3],
    }
    return render_managed_page(request, "packages", context)


def testimonial_page(request):
    gallery_items, _, visual_pool = _public_visual_pool(limit=6)
    return render_managed_page(
        request,
        "testimonials",
        {
            "testimonials": Testimonial.objects.filter(is_visible=True),
            "packages": _attach_showcase_media(Package.objects.filter(is_visible=True)[:2], visual_pool),
            "gallery_items": gallery_items[:3],
        },
    )


def contact_page(request):
    booking_form = BookingForm(prefix="booking")
    inquiry_form = InquiryForm(prefix="inquiry")

    if request.method == "POST":
        if "submit_booking" in request.POST:
            booking_form = BookingForm(request.POST, prefix="booking")
            if booking_form.is_valid():
                booking_form.save()
                messages.success(request, "Booking request submitted successfully.")
                return redirect("studio:contact")
        else:
            inquiry_form = InquiryForm(request.POST, prefix="inquiry")
            if inquiry_form.is_valid():
                inquiry_form.save()
                messages.success(request, "Inquiry sent successfully.")
                return redirect("studio:contact")

    gallery_items, _, visual_pool = _public_visual_pool(limit=6)
    context = {
        "booking_form": booking_form,
        "inquiry_form": inquiry_form,
        "packages": _attach_showcase_media(Package.objects.filter(is_visible=True)[:3], visual_pool),
        "services": _attach_showcase_media(Service.objects.filter(is_enabled=True)[:4], visual_pool),
        "gallery_items": gallery_items[:3],
    }
    return render_managed_page(request, "contact", context)


def dynamic_page(request, slug):
    preview_mode = bool(
        request.user.is_authenticated
        and getattr(request.user, "is_admin_account", False)
        and request.GET.get("preview") == "1"
    )
    page = get_object_or_404(WebsitePage, slug=slug, page_type="custom")
    if not preview_mode and not page.is_live():
        raise Http404("Page not found.")
    return render_custom_page(request, slug, {})


def _normalize_media_path(path):
    normalized = PurePosixPath("/" + str(path)).as_posix().lstrip("/")
    if not normalized or any(part == ".." for part in PurePosixPath(normalized).parts):
        raise Http404("File not found.")
    return normalized


def _serve_storage_media(storage_name, *, as_attachment=False, watermark=False, filename=None):
    storage_name = _normalize_media_path(storage_name)
    if not default_storage.exists(storage_name):
        raise Http404("File not found.")
    resolved_filename = filename or Path(storage_name).name or "file"
    if watermark and is_image_name(storage_name):
        source = default_storage.open(storage_name, "rb")
        source.name = storage_name
        return build_watermarked_image_response(
            source,
            as_attachment=as_attachment,
            filename=resolved_filename,
        )
    return build_storage_file_response(
        default_storage,
        storage_name,
        as_attachment=as_attachment,
        filename=resolved_filename,
    )


def _build_managed_image_response(*, file_field=None, url_value="", filename="image"):
    if file_field:
        return build_watermarked_image_response(file_field, filename=filename or file_name(file_field))
    local_name = resolve_local_media_name(url_value)
    if local_name:
        return _serve_storage_media(local_name, watermark=True, filename=filename or Path(local_name).name)
    if not url_value:
        raise Http404("Image not found.")
    return build_watermarked_image_response(url_value, filename=filename)


def _can_view_hidden_media(request):
    return bool(request.user.is_authenticated and getattr(request.user, "is_staff_account", False))


def _ensure_public_media_access(request, is_visible):
    if is_visible or _can_view_hidden_media(request):
        return
    raise Http404("Media not found.")


def secure_media_file(request, path):
    storage_name = _normalize_media_path(path)
    if storage_name.startswith("branding/"):
        return _serve_storage_media(storage_name, filename=Path(storage_name).name)
    raise Http404("File not found.")


def site_asset(request, asset_key):
    settings_obj = WebsiteSetting.objects.order_by("pk").first()
    if not settings_obj:
        raise Http404("Asset not found.")

    if asset_key == "logo":
        if settings_obj.logo:
            return build_field_file_response(settings_obj.logo, filename=file_name(settings_obj.logo, "logo"))
        local_name = resolve_local_media_name(settings_obj.logo_url)
        if local_name:
            return _serve_storage_media(local_name, filename=Path(local_name).name)
        raise Http404("Asset not found.")

    if asset_key == "favicon":
        if settings_obj.favicon:
            return build_field_file_response(
                settings_obj.favicon,
                filename=file_name(settings_obj.favicon, "favicon"),
            )
        if settings_obj.logo:
            return build_field_file_response(settings_obj.logo, filename=file_name(settings_obj.logo, "logo"))
        local_name = resolve_local_media_name(settings_obj.logo_url)
        if local_name:
            return _serve_storage_media(local_name, filename=Path(local_name).name)
        raise Http404("Asset not found.")

    raise Http404("Asset not found.")


@login_required
def user_profile_image(request, pk):
    user = get_object_or_404(User, pk=pk)
    allowed = request.user.pk == user.pk or getattr(request.user, "is_staff_account", False) or request.user.is_superuser
    if not allowed:
        raise Http404("Image not found.")
    if user.profile_image:
        return build_field_file_response(
            user.profile_image,
            filename=file_name(user.profile_image, f"{user.username}-profile"),
        )
    local_name = resolve_local_media_name(user.profile_photo)
    if local_name:
        return _serve_storage_media(local_name, filename=Path(local_name).name)
    raise Http404("Image not found.")


def gallery_item_image(request, pk):
    item = get_object_or_404(GalleryItem, pk=pk)
    _ensure_public_media_access(request, item.is_visible)
    filename = item.image.name.rsplit("/", 1)[-1] if item.image else item.title or "gallery-image"
    return _build_managed_image_response(file_field=item.image, url_value=item.image_url, filename=filename)


def gallery_asset_preview(request, pk):
    asset = get_object_or_404(GalleryAsset.objects.select_related("gallery_item"), pk=pk)
    _ensure_public_media_access(request, asset.is_visible and asset.gallery_item.is_visible)
    filename = (
        asset.thumbnail.name.rsplit("/", 1)[-1]
        if asset.thumbnail
        else asset.image.name.rsplit("/", 1)[-1]
        if asset.image
        else asset.title or asset.gallery_item.title or "gallery-preview"
    )
    return _build_managed_image_response(
        file_field=asset.thumbnail or asset.image,
        url_value=asset.image_url,
        filename=filename,
    )


def gallery_asset_source(request, pk):
    asset = get_object_or_404(GalleryAsset.objects.select_related("gallery_item"), pk=pk)
    _ensure_public_media_access(request, asset.is_visible and asset.gallery_item.is_visible)
    filename = asset.image.name.rsplit("/", 1)[-1] if asset.image else asset.title or asset.gallery_item.title or "gallery-source"
    return _build_managed_image_response(file_field=asset.image, url_value=asset.image_url, filename=filename)


def page_banner_image(request, pk):
    page = get_object_or_404(WebsitePage, pk=pk)
    can_preview = request.user.is_authenticated and can_access_module(request.user, "website_builder")
    if not can_preview and not page.is_live():
        raise Http404("Image not found.")
    return _build_managed_image_response(
        file_field=page.banner_image,
        url_value=page.banner_image_url,
        filename=page.title or "page-banner",
    )


def section_media_image(request, pk):
    section = get_object_or_404(WebsiteSection.objects.select_related("page"), pk=pk)
    can_preview = request.user.is_authenticated and can_access_module(request.user, "website_builder")
    if not can_preview and not (section.page.is_live() and section.is_live()):
        raise Http404("Image not found.")
    return _build_managed_image_response(
        file_field=section.media,
        url_value=section.media_url,
        filename=section.heading or section.name or "section-media",
    )


def video_thumbnail(request, pk):
    item = get_object_or_404(VideoItem, pk=pk)
    _ensure_public_media_access(request, item.is_visible)
    filename = item.thumbnail.name.rsplit("/", 1)[-1] if item.thumbnail else item.title or "video-thumbnail"
    return _build_managed_image_response(file_field=item.thumbnail, url_value=item.thumbnail_url, filename=filename)


def video_file(request, pk):
    item = get_object_or_404(VideoItem, pk=pk)
    _ensure_public_media_access(request, item.is_visible)
    if not item.video_file:
        raise Http404("Video not found.")
    return build_field_file_response(item.video_file, filename=file_name(item.video_file, item.title or "video"))


@login_required
def logout_view(request):
    logout(request)
    return redirect("studio:login")


def _dashboard_context():
    return {
        "total_weddings": Booking.objects.filter(event_type="wedding").count(),
        "total_events": Booking.objects.count(),
        "total_clients": Booking.objects.values("email").distinct().count(),
        "total_bookings": Booking.objects.count(),
        "reels_delivered": VideoItem.objects.count(),
        "pending_inquiries": Inquiry.objects.filter(status="unread").count(),
        "total_gallery_items": GalleryItem.objects.count(),
        "total_staff_users": User.objects.count(),
        "recent_bookings": Booking.objects.all()[:5],
        "recent_inquiries": Inquiry.objects.all()[:5],
    }


def _user_can_access_module(user, module, write=False):
    if not user.is_authenticated or is_client_user(user):
        return False
    return can_access_module(user, module, write=write)


def _relative_dashboard_time(value):
    if not value:
        return ""

    delta = max(timezone.now() - value, timedelta())
    seconds = int(delta.total_seconds())

    if seconds < 60:
        return "Just now"
    if seconds < 3600:
        minutes = seconds // 60
        return f"{minutes} min ago" if minutes == 1 else f"{minutes} mins ago"
    if seconds < 86400:
        hours = seconds // 3600
        return f"{hours} hr ago" if hours == 1 else f"{hours} hrs ago"
    if seconds < 604800:
        days = seconds // 86400
        return f"{days} day ago" if days == 1 else f"{days} days ago"
    return timezone.localtime(value).strftime("%b %d, %Y")


NOTIFICATION_META = {
    "general": {"label": "Studio update"},
    "booking": {"label": "Booking"},
    "payment": {"label": "Payment"},
    "gallery": {"label": "Gallery"},
    "delivery": {"label": "AI delivery"},
    "inquiry": {"label": "Inquiry"},
}

NOTIFICATION_SOURCE_LIMITS = {
    "manual": 6,
    "booking": 4,
    "payment": 4,
    "gallery": 4,
    "delivery": 4,
    "inquiry": 4,
}


def _enabled_notification_types():
    disabled_types = set(
        NotificationTypeSetting.objects.filter(is_enabled=False).values_list("type_key", flat=True)
    )
    return {type_key for type_key, _ in NOTIFICATION_TYPES if type_key not in disabled_types}


def _notification_message(value):
    return " ".join(str(value or "").split())


def _build_notification_item(*, key, type_key, title, message, sort_at, url=""):
    return {
        "id": key,
        "type": type_key,
        "type_label": NOTIFICATION_META.get(type_key, NOTIFICATION_META["general"])["label"],
        "title": title,
        "message": _notification_message(message),
        "time": _relative_dashboard_time(sort_at),
        "sort_at": sort_at,
        "url": url or reverse("studio:notification_center"),
    }


def _notification_feed_items(user):
    from face_delivery.models import EventPhoto
    from payments.models import EventPaymentSummary

    items = []
    enabled_types = _enabled_notification_types()
    now = timezone.now()

    manual_notifications = (
        DashboardNotification.objects.filter(is_active=True, notification_type__in=enabled_types)
        .filter(Q(expires_at__isnull=True) | Q(expires_at__gt=now))
        .order_by("-published_at", "-created_at")
    )
    for notification in manual_notifications[: NOTIFICATION_SOURCE_LIMITS["manual"]]:
        published_at = notification.published_at or notification.created_at
        items.append(
            _build_notification_item(
                key=f"manual:{notification.pk}:{int(notification.updated_at.timestamp())}",
                type_key=notification.notification_type,
                title=notification.title,
                message=notification.message,
                sort_at=published_at,
                url=notification.target_url,
            )
        )

    if "booking" in enabled_types and _user_can_access_module(user, "bookings"):
        booking_qs = Booking.objects.filter(status="new").order_by("-created_at")
        for booking in booking_qs[: NOTIFICATION_SOURCE_LIMITS["booking"]]:
            items.append(
                _build_notification_item(
                    key=f"booking:{booking.pk}:{int(booking.created_at.timestamp())}",
                    type_key="booking",
                    title=booking.client_name,
                    message=f"{booking.get_event_type_display()} on {booking.event_date:%b %d, %Y}",
                    sort_at=booking.created_at,
                    url=reverse("studio:booking_edit", args=[booking.pk]),
                )
            )

    if "inquiry" in enabled_types and _user_can_access_module(user, "inquiries"):
        inquiry_qs = Inquiry.objects.filter(status="unread").order_by("-created_at")
        for inquiry in inquiry_qs[: NOTIFICATION_SOURCE_LIMITS["inquiry"]]:
            items.append(
                _build_notification_item(
                    key=f"inquiry:{inquiry.pk}:{int(inquiry.created_at.timestamp())}",
                    type_key="inquiry",
                    title=inquiry.name,
                    message=f"{inquiry.get_inquiry_type_display()} enquiry waiting for reply",
                    sort_at=inquiry.created_at,
                    url=reverse("studio:inquiry_edit", args=[inquiry.pk]),
                )
            )

    if "gallery" in enabled_types and _user_can_access_module(user, "gallery"):
        gallery_qs = GalleryItem.objects.filter(is_visible=True).order_by("-created_at")
        for item in gallery_qs[: NOTIFICATION_SOURCE_LIMITS["gallery"]]:
            items.append(
                _build_notification_item(
                    key=f"gallery:{item.pk}:{int(item.created_at.timestamp())}",
                    type_key="gallery",
                    title=item.title,
                    message=f"{item.get_category_display()} gallery story is live in the studio library",
                    sort_at=item.created_at,
                    url=reverse("studio:gallery_edit", args=[item.pk]),
                )
            )

    if "delivery" in enabled_types and _user_can_access_module(user, "face_delivery"):
        photo_qs = (
            EventPhoto.objects.select_related("event")
            .filter(processed_status__in=["pending", "queued"])
            .order_by("-created_at")
        )
        for photo in photo_qs[: NOTIFICATION_SOURCE_LIMITS["delivery"]]:
            event_label = photo.event.client_name if photo.event_id and photo.event else f"Event #{photo.event_id}"
            items.append(
                _build_notification_item(
                    key=f"delivery:{photo.pk}:{int(photo.updated_at.timestamp())}",
                    type_key="delivery",
                    title=event_label,
                    message=f"{photo.original_name or 'Photo'} is waiting for processing",
                    sort_at=photo.updated_at,
                    url=reverse("face_delivery:event_detail", kwargs={"event_id": photo.event_id})
                    if photo.event_id
                    else reverse("face_delivery:dashboard"),
                )
            )

    if "payment" in enabled_types and _user_can_access_module(user, "payments"):
        payment_qs = (
            EventPaymentSummary.objects.select_related("event")
            .exclude(payment_status="paid")
            .order_by("due_date", "event__event_date", "-updated_at")
        )
        for summary in payment_qs[: NOTIFICATION_SOURCE_LIMITS["payment"]]:
            due_date = summary.effective_due_date
            due_label = due_date.strftime("%b %d, %Y") if due_date else "No due date"
            items.append(
                _build_notification_item(
                    key=f"payment:{summary.pk}:{int(summary.updated_at.timestamp())}",
                    type_key="payment",
                    title=summary.client_name,
                    message=f"{summary.get_payment_status_display()} balance due by {due_label}",
                    sort_at=summary.updated_at,
                    url=reverse("payments:event_detail", kwargs={"event_id": summary.event_id}),
                )
            )

    return sorted(items, key=lambda item: item["sort_at"], reverse=True)


def _dashboard_notifications_payload(user, limit=8):
    items = _notification_feed_items(user)
    read_ids = set(
        NotificationReadState.objects.filter(
            user=user,
            notification_key__in=[item["id"] for item in items],
        ).values_list("notification_key", flat=True)
    )

    notifications = []
    for item in items:
        notifications.append(
            {
                "id": item["id"],
                "type": item["type"],
                "type_label": item["type_label"],
                "title": item["title"],
                "message": item["message"],
                "time": item["time"],
                "url": item["url"],
                "is_read": item["id"] in read_ids,
            }
        )

    return {
        "unread_count": sum(1 for item in notifications if not item["is_read"]),
        "notifications": notifications[:limit] if limit else notifications,
        "view_all_url": reverse("studio:notification_center"),
    }


def _mark_notifications_as_read(user, notification_ids):
    now = timezone.now()
    for notification_id in notification_ids:
        NotificationReadState.objects.update_or_create(
            user=user,
            notification_key=notification_id,
            defaults={"read_at": now},
        )


@require_GET
@login_required
def notifications_api(request):
    if is_client_user(request.user):
        return JsonResponse({"detail": "Notifications are available only to staff accounts."}, status=403)
    return JsonResponse(_dashboard_notifications_payload(request.user))


@require_POST
@login_required
def notifications_read_api(request):
    if is_client_user(request.user):
        return JsonResponse({"detail": "Notifications are available only to staff accounts."}, status=403)

    try:
        payload = json.loads(request.body.decode("utf-8") or "{}")
    except json.JSONDecodeError:
        payload = {}

    current_items = _notification_feed_items(request.user)
    current_ids = {item["id"] for item in current_items}

    if payload.get("mark_all"):
        target_ids = list(current_ids)
    else:
        requested_ids = payload.get("notification_ids") or []
        single_id = payload.get("id") or payload.get("notification_id")
        if single_id:
            requested_ids = [single_id]
        target_ids = [notification_id for notification_id in requested_ids if notification_id in current_ids]

    if not target_ids:
        return JsonResponse({"detail": "No matching notifications were provided."}, status=400)

    _mark_notifications_as_read(request.user, target_ids)
    return JsonResponse(_dashboard_notifications_payload(request.user))


@login_required
def dashboard_notifications(request):
    return notifications_api(request)


@module_permission_required("dashboard")
def notification_center(request):
    context = _dashboard_context()
    context["dashboard_role"] = "Admin" if getattr(request.user, "is_admin_account", False) else "Staff"
    context["notification_feed"] = _dashboard_notifications_payload(request.user, limit=None)["notifications"]
    return render(request, "dashboard/notifications/list.html", context)


@login_required
def dashboard(request):
    if is_client_user(request.user):
        messages.error(request, "This page is available to admin or staff accounts only.")
        return redirect("face_delivery:client_dashboard")

    context = _dashboard_context()
    context["dashboard_role"] = "Admin" if getattr(request.user, "is_admin_account", False) else "Staff"
    return render(request, "dashboard/dashboard.html", context)


@module_permission_required("dashboard")
@auth_role_required("admin")
def admin_dashboard(request):
    context = _dashboard_context()
    context["dashboard_role"] = "Admin"
    return render(request, "dashboard/dashboard.html", context)


@module_permission_required("dashboard")
def staff_dashboard(request):
    if getattr(request.user, "is_admin_account", False):
        return redirect("studio:admin_dashboard")
    context = _dashboard_context()
    context["dashboard_role"] = "Staff"
    return render(request, "dashboard/dashboard.html", context)


@module_permission_required("bookings")
def booking_list(request):
    query = request.GET.get("q", "")
    status = request.GET.get("status", "")
    event_type = request.GET.get("event_type", "")
    booking_date = request.GET.get("date", "")

    bookings = Booking.objects.select_related("assigned_staff")
    if query:
        bookings = bookings.filter(
            Q(client_name__icontains=query)
            | Q(email__icontains=query)
            | Q(phone__icontains=query)
            | Q(location__icontains=query)
        )
    if status:
        bookings = bookings.filter(status=status)
    if event_type:
        bookings = bookings.filter(event_type=event_type)
    if booking_date:
        bookings = bookings.filter(event_date=booking_date)

    return render(
        request,
        "dashboard/bookings/list.html",
        {
            "items": bookings,
            "status_choices": BOOKING_STATUS,
            "event_choices": EVENT_TYPES,
        },
    )


@module_permission_required("bookings", write=True)
def booking_edit(request, pk):
    booking = get_object_or_404(Booking, pk=pk)
    form = BookingStatusForm(request.POST or None, instance=booking)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Booking updated.")
        return redirect("studio:booking_list")
    return render(request, "dashboard/common/form.html", {"form": form, "title": "Update Booking"})


@module_permission_required("inquiries")
def inquiry_list(request):
    query = request.GET.get("q", "")
    status = request.GET.get("status", "")
    inquiry_type = request.GET.get("inquiry_type", "")

    inquiries = Inquiry.objects.all()
    if query:
        inquiries = inquiries.filter(Q(name__icontains=query) | Q(email__icontains=query) | Q(message__icontains=query))
    if status:
        inquiries = inquiries.filter(status=status)
    if inquiry_type:
        inquiries = inquiries.filter(inquiry_type=inquiry_type)

    return render(
        request,
        "dashboard/inquiries/list.html",
        {"items": inquiries, "event_choices": EVENT_TYPES},
    )


@module_permission_required("inquiries", write=True)
def inquiry_edit(request, pk):
    inquiry = get_object_or_404(Inquiry, pk=pk)
    form = InquiryStatusForm(request.POST or None, instance=inquiry)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Inquiry updated.")
        return redirect("studio:inquiry_list")
    return render(request, "dashboard/common/form.html", {"form": form, "title": "Update Inquiry"})


@module_permission_required("inquiries", write=True)
def inquiry_delete(request, pk):
    inquiry = get_object_or_404(Inquiry, pk=pk)
    if request.method == "POST":
        inquiry.delete()
        messages.success(request, "Inquiry deleted.")
    return redirect("studio:inquiry_list")


# Generic CRUD sections

def _crud_list(request, module, model, template, context_name="items"):
    view = module_permission_required(module)

    @view
    def _inner(req):
        return render(req, template, {context_name: model.objects.all()})

    return _inner(request)


def _crud_form(request, module, form_class, redirect_name, title, instance=None):
    view = module_permission_required(module, write=True)

    @view
    def _inner(req):
        form = form_class(req.POST or None, req.FILES or None, instance=instance)
        if req.method == "POST" and form.is_valid():
            form.save()
            messages.success(req, f"{title} saved.")
            return redirect(redirect_name)
        return render(req, "dashboard/common/form.html", {"form": form, "title": title})

    return _inner(request)


def _crud_delete(request, module, model, pk, redirect_name):
    view = module_permission_required(module, write=True)

    @view
    def _inner(req):
        item = get_object_or_404(model, pk=pk)
        if req.method == "POST":
            item.delete()
            messages.success(req, "Record deleted.")
        return redirect(redirect_name)

    return _inner(request)


def gallery_list(request):
    view = module_permission_required("gallery")

    @view
    def _inner(req):
        items = (
            GalleryItem.objects.select_related("event")
            .prefetch_related("assets")
            .all()
        )
        return render(req, "dashboard/gallery/list.html", {"items": items})

    return _inner(request)


def _gallery_form(request, title, instance=None):
    view = module_permission_required("gallery", write=True)

    @view
    def _inner(req):
        gallery_item = instance or GalleryItem()
        form = GalleryForm(req.POST or None, req.FILES or None, instance=instance)
        formset = GalleryAssetFormSet(
            req.POST or None,
            req.FILES or None,
            instance=gallery_item,
            prefix="assets",
        )
        if req.method == "POST" and form.is_valid() and formset.is_valid():
            item = form.save()
            formset.instance = item
            assets = formset.save(commit=False)
            for deleted in formset.deleted_objects:
                deleted.delete()
            for asset in assets:
                asset.gallery_item = item
                asset.save()
            next_sort_order = item.assets.order_by("-sort_order").values_list("sort_order", flat=True).first()
            next_sort_order = (next_sort_order or 0) + 1 if item.assets.exists() else 0
            for index, uploaded_image in enumerate(form.cleaned_data.get("bulk_images") or []):
                GalleryAsset.objects.create(
                    gallery_item=item,
                    title=item.title,
                    image=uploaded_image,
                    sort_order=next_sort_order + index,
                )
            messages.success(req, f"{title} saved.")
            return redirect("studio:gallery_list")
        return render(
            req,
            "dashboard/gallery/form.html",
            {"form": form, "formset": formset, "title": title, "item": instance},
        )

    return _inner(request)


def gallery_create(request):
    return _gallery_form(request, "Add Gallery Item")


def gallery_edit(request, pk):
    return _gallery_form(request, "Edit Gallery Item", instance=get_object_or_404(GalleryItem, pk=pk))


def gallery_delete(request, pk):
    return _crud_delete(request, "gallery", GalleryItem, pk, "studio:gallery_list")


def video_list(request):
    view = module_permission_required("videos")

    @view
    def _inner(req):
        items = VideoItem.objects.select_related("event").all()
        return render(req, "dashboard/videos/list.html", {"items": items})

    return _inner(request)


def _video_form(request, title, instance=None):
    view = module_permission_required("videos", write=True)

    @view
    def _inner(req):
        form = VideoForm(req.POST or None, req.FILES or None, instance=instance)
        if req.method == "POST" and form.is_valid():
            item = form.save(commit=False)
            if item.video_file:
                item.platform = "direct"
            item.save()
            messages.success(req, f"{title} saved.")
            return redirect("studio:video_list")
        return render(req, "dashboard/videos/form.html", {"form": form, "title": title, "item": instance})

    return _inner(request)


def video_create(request):
    return _video_form(request, "Add Video")


def video_edit(request, pk):
    return _video_form(request, "Edit Video", instance=get_object_or_404(VideoItem, pk=pk))


def video_delete(request, pk):
    return _crud_delete(request, "videos", VideoItem, pk, "studio:video_list")


def service_list(request):
    return _crud_list(request, "services", Service, "dashboard/services/list.html")


def service_create(request):
    return _crud_form(request, "services", ServiceForm, "studio:service_list", "Add Service")


def service_edit(request, pk):
    return _crud_form(
        request,
        "services",
        ServiceForm,
        "studio:service_list",
        "Edit Service",
        instance=get_object_or_404(Service, pk=pk),
    )


def service_delete(request, pk):
    return _crud_delete(request, "services", Service, pk, "studio:service_list")


def package_list(request):
    return _crud_list(request, "packages", Package, "dashboard/packages/list.html")


def package_create(request):
    return _crud_form(request, "packages", PackageForm, "studio:package_list", "Add Package")


def package_edit(request, pk):
    return _crud_form(
        request,
        "packages",
        PackageForm,
        "studio:package_list",
        "Edit Package",
        instance=get_object_or_404(Package, pk=pk),
    )


def package_delete(request, pk):
    return _crud_delete(request, "packages", Package, pk, "studio:package_list")


def testimonial_list(request):
    return _crud_list(request, "testimonials", Testimonial, "dashboard/testimonials/list.html")


def testimonial_create(request):
    return _crud_form(
        request,
        "testimonials",
        TestimonialForm,
        "studio:testimonial_list",
        "Add Testimonial",
    )


def testimonial_edit(request, pk):
    return _crud_form(
        request,
        "testimonials",
        TestimonialForm,
        "studio:testimonial_list",
        "Edit Testimonial",
        instance=get_object_or_404(Testimonial, pk=pk),
    )


def testimonial_delete(request, pk):
    return _crud_delete(request, "testimonials", Testimonial, pk, "studio:testimonial_list")


def content_list(request):
    return _crud_list(request, "content", SiteContentBlock, "dashboard/content/list.html")


def content_create(request):
    return _crud_form(request, "content", ContentBlockForm, "studio:content_list", "Add Content Block")


def content_edit(request, pk):
    return _crud_form(
        request,
        "content",
        ContentBlockForm,
        "studio:content_list",
        "Edit Content Block",
        instance=get_object_or_404(SiteContentBlock, pk=pk),
    )


def content_delete(request, pk):
    return _crud_delete(request, "content", SiteContentBlock, pk, "studio:content_list")


def media_list(request):
    return _crud_list(request, "media", MediaFile, "dashboard/media/list.html")


def media_create(request):
    return _crud_form(request, "media", MediaForm, "studio:media_list", "Add Media")


def media_edit(request, pk):
    return _crud_form(
        request,
        "media",
        MediaForm,
        "studio:media_list",
        "Edit Media",
        instance=get_object_or_404(MediaFile, pk=pk),
    )


def media_delete(request, pk):
    return _crud_delete(request, "media", MediaFile, pk, "studio:media_list")


@module_permission_required("staff")
def staff_list(request):
    staff = User.objects.select_related("role").all()
    return render(request, "dashboard/staff/list.html", {"items": staff})


@module_permission_required("staff", write=True)
def staff_create(request):
    form = StaffCreateForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Staff account created.")
        return redirect("studio:staff_list")
    return render(request, "dashboard/common/form.html", {"form": form, "title": "Create Staff"})


@module_permission_required("staff", write=True)
def staff_edit(request, pk):
    staff = get_object_or_404(User, pk=pk)
    form = StaffUpdateForm(request.POST or None, instance=staff)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Staff account updated.")
        return redirect("studio:staff_list")
    return render(request, "dashboard/common/form.html", {"form": form, "title": "Edit Staff"})


@module_permission_required("staff", write=True)
def staff_reset_password(request, pk):
    staff = get_object_or_404(User, pk=pk)
    if request.method == "POST":
        new_password = request.POST.get("password", "")
        if len(new_password) < 6:
            messages.error(request, "Password must be at least 6 characters.")
        else:
            staff.set_password(new_password)
            staff.save()
            messages.success(request, "Password reset successful.")
            return redirect("studio:staff_list")
    return render(request, "dashboard/staff/reset_password.html", {"staff": staff})


@module_permission_required("staff", write=True)
def staff_delete(request, pk):
    return _crud_delete(request, "staff", User, pk, "studio:staff_list")


@module_permission_required("roles")
def role_list(request):
    return render(request, "dashboard/roles/list.html", {"items": Role.objects.all()})


@module_permission_required("roles", write=True)
def role_create(request):
    form = RoleForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Role created.")
        return redirect("studio:role_list")
    return render(request, "dashboard/common/form.html", {"form": form, "title": "Create Role"})


@module_permission_required("roles", write=True)
def role_edit(request, pk):
    role = get_object_or_404(Role, pk=pk)
    form = RoleForm(request.POST or None, instance=role)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Role updated.")
        return redirect("studio:role_list")
    return render(request, "dashboard/common/form.html", {"form": form, "title": "Edit Role"})


@module_permission_required("roles", write=True)
def role_delete(request, pk):
    return _crud_delete(request, "roles", Role, pk, "studio:role_list")


@module_permission_required("settings")
def settings_page(request):
    settings_obj, _ = WebsiteSetting.objects.get_or_create(pk=1)
    contact_obj, _ = ContactDetail.objects.get_or_create(
        pk=1,
        defaults={"email": "hello@eternalvows.com", "phone": "+1 555 210 9988", "address": "Downtown Studio"},
    )

    action = request.POST.get("action")
    if request.method == "POST":
        if action == "reset_theme":
            apply_theme_settings(settings_obj, theme_defaults())
            settings_obj.save()
            record_settings_revision(settings_obj, request.user, "Theme reset to defaults")
            messages.success(request, "Theme reset to the default design system and applied across the platform.")
            return redirect("studio:settings")

        if action == "save_theme_preset":
            preset_form = ThemePresetSaveForm(request.POST, prefix="preset")
            if preset_form.is_valid():
                preset_theme_data = preset_form.cleaned_data.get("theme_snapshot") or serialize_theme_settings(settings_obj)
                preset, created = ThemePreset.objects.update_or_create(
                    name=preset_form.cleaned_data["name"],
                    defaults={
                        "description": preset_form.cleaned_data["description"],
                        "theme_data": preset_theme_data,
                        "is_active": True,
                    },
                )
                message = "Theme saved as a reusable preset." if created else "Saved theme preset updated."
                record_settings_revision(settings_obj, request.user, f"Theme preset saved: {preset.name}")
                messages.success(request, message)
                return redirect("studio:settings")
        elif action == "load_theme":
            preset = get_object_or_404(ThemePreset, pk=request.POST.get("preset_id"), is_active=True)
            apply_theme_settings(settings_obj, preset.theme_data)
            settings_obj.save()
            record_settings_revision(settings_obj, request.user, f"Loaded theme preset: {preset.name}")
            messages.success(request, f'"{preset.name}" is now the live global theme across the system.')
            return redirect("studio:settings")
        elif action == "export_theme":
            payload = json.dumps(serialize_theme_settings(settings_obj), indent=2)
            response = HttpResponse(payload, content_type="application/json")
            response["Content-Disposition"] = 'attachment; filename="global-theme.json"'
            return response
        elif action == "import_theme":
            import_form = ThemeImportForm(request.POST, prefix="import")
            if import_form.is_valid():
                apply_theme_settings(settings_obj, import_form.cleaned_data["theme_json"])
                settings_obj.save()
                record_settings_revision(settings_obj, request.user, "Imported theme settings")
                messages.success(request, "Theme settings imported and applied globally across the system.")
                return redirect("studio:settings")

    settings_form = WebsiteSettingForm(
        request.POST if action == "save_settings" else None,
        request.FILES if action == "save_settings" else None,
        instance=settings_obj,
        prefix="site",
    )
    contact_form = ContactDetailForm(
        request.POST if action == "save_settings" else None,
        instance=contact_obj,
        prefix="contact",
    )
    preset_form = ThemePresetSaveForm(request.POST if action == "save_theme_preset" else None, prefix="preset")
    import_form = ThemeImportForm(request.POST if action == "import_theme" else None, prefix="import")

    if request.method == "POST" and action == "save_settings" and settings_form.is_valid() and contact_form.is_valid():
        settings_obj = settings_form.save()
        contact_form.save()
        record_settings_revision(settings_obj, request.user, "Website settings updated")
        messages.success(request, "Settings updated and the refreshed design system is now live across the system.")
        return redirect("studio:settings")

    links = SocialLink.objects.all()
    theme_presets = list(ThemePreset.objects.filter(is_active=True))
    theme_current_payload = serialize_theme_settings(settings_obj)
    active_theme = resolve_active_theme(theme_current_payload, theme_presets)
    for preset in theme_presets:
        preset.preview_palette = theme_palette(preset.theme_data)
        preset.is_current = preset.id == active_theme["preset_id"]
    return render(
        request,
        "dashboard/settings/settings.html",
        {
            "settings_form": settings_form,
            "contact_form": contact_form,
            "social_links": links,
            "theme_sections": settings_form.theme_sections,
            "theme_presets": theme_presets,
            "theme_preset_form": preset_form,
            "theme_import_form": import_form,
            "theme_defaults_payload": serialize_theme_settings(theme_defaults()),
            "theme_current_payload": theme_current_payload,
            "theme_active_name": active_theme["name"],
            "theme_active_kind": active_theme["kind"],
            "theme_active_palette": theme_palette(theme_current_payload),
        },
    )


@module_permission_required("settings", write=True)
def social_create(request):
    return _crud_form(request, "settings", SocialLinkForm, "studio:settings", "Add Social Link")


@module_permission_required("settings", write=True)
def social_edit(request, pk):
    return _crud_form(
        request,
        "settings",
        SocialLinkForm,
        "studio:settings",
        "Edit Social Link",
        instance=get_object_or_404(SocialLink, pk=pk),
    )


@module_permission_required("settings", write=True)
def social_delete(request, pk):
    return _crud_delete(request, "settings", SocialLink, pk, "studio:settings")


@login_required
def profile_page(request):
    form = ProfileForm(request.POST or None, request.FILES or None, instance=request.user)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Profile updated.")
        return redirect("studio:profile")
    return render(request, "dashboard/profile/profile.html", {"form": form})


@login_required
def password_change_page(request):
    form = StyledPasswordChangeForm(user=request.user, data=request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Password changed. Please login again.")
        return redirect("studio:logout")
    return render(request, "dashboard/profile/password_change.html", {"form": form})


def login_redirect(request):
    if request.user.is_authenticated:
        return HttpResponseRedirect(default_dashboard_url(request.user))
    return HttpResponseRedirect(reverse("studio:login"))
