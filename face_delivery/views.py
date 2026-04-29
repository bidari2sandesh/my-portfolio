from django.contrib import messages
from django.contrib.auth import logout
from django.core.paginator import Paginator
from django.db.models import Count, Q, Sum
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.views.generic import DetailView, FormView, ListView, TemplateView, UpdateView, View

from core.media import build_field_file_response, file_name
from studio.models import Booking
from studio.views import PublicSignupView, SharedLoginView

from .exceptions import FaceDeliveryError, InvalidEventAccessError
from .forms import (
    ClientEventClaimForm,
    ClientFaceRegistrationForm,
    ClientFaceSearchForm,
    ClientProfileForm,
    EventGalleryAccessForm,
    EventPhotoUploadForm,
    PhotoSelectionDownloadForm,
)
from .models import (
    ClientEventAccess,
    ClientFaceProfile,
    ClientFaceSearch,
    DownloadHistory,
    EventGalleryAccess,
    EventPhoto,
)
from .permissions import (
    ClientPortalAccessMixin,
    FaceDeliveryAccessMixin,
    FaceDeliveryWriteMixin,
    can_manage_face_delivery,
    validate_public_access,
)
from .services.client_portal import (
    authorized_event_accesses,
    claim_client_event_access,
    create_registered_face_search,
    get_or_create_event_gallery_access,
    require_client_event_access,
    save_client_face_profile,
    sync_email_based_accesses,
)
from .services.downloads import build_zip_download
from .services.media import build_photo_response
from .services.processing import (
    enqueue_client_face_search,
    enqueue_event_photo_processing,
    retry_event_photo,
)
from .services.utils import checksum_file, get_client_ip


def get_event_access(event_id):
    access, _ = EventGalleryAccess.objects.get_or_create(event_id=event_id)
    return access


def get_public_access(token):
    access = get_object_or_404(
        EventGalleryAccess.objects.select_related("event"),
        access_token=token,
    )
    try:
        validate_public_access(access)
    except InvalidEventAccessError as exc:
        raise Http404(str(exc)) from exc
    access.last_opened_at = timezone.now()
    access.save(update_fields=["last_opened_at", "updated_at"])
    return access


def get_client_access_or_404(user, event_id):
    try:
        return require_client_event_access(user, event_id)
    except InvalidEventAccessError as exc:
        raise Http404(str(exc)) from exc


def _download_requested(request):
    return str(request.GET.get("download", "")).strip().lower() in {"1", "true", "yes"}


def _matched_search_photo_or_404(*, search, photo_id):
    match = get_object_or_404(
        search.matches.select_related("photo"),
        photo_id=photo_id,
    )
    return match.photo


def _record_secure_photo_download(request, *, search, photo):
    DownloadHistory.objects.create(
        user=request.user if request.user.is_authenticated else search.user,
        event=search.event,
        photo=photo,
        search=search,
        download_type="single",
        downloaded_photo_count=1,
        requested_ip=get_client_ip(request),
        user_agent=request.META.get("HTTP_USER_AGENT", ""),
    )


def secure_photo(request, *args, **kwargs):
    as_attachment = _download_requested(request)

    if "event_id" in kwargs and "search_token" in kwargs:
        get_client_access_or_404(request.user, kwargs["event_id"])
        search = get_object_or_404(
            ClientFaceSearch.objects.select_related("event", "user").filter(
                user=request.user,
                event_id=kwargs["event_id"],
                search_source="client",
            ),
            search_token=kwargs["search_token"],
        )
        photo = _matched_search_photo_or_404(search=search, photo_id=kwargs["photo_id"])
        if as_attachment:
            _record_secure_photo_download(request, search=search, photo=photo)
        return build_photo_response(photo, as_attachment=as_attachment)

    if "token" in kwargs and "search_token" in kwargs:
        access = get_public_access(kwargs["token"])
        search = get_object_or_404(
            ClientFaceSearch.objects.select_related("event", "user").filter(gallery_access=access),
            search_token=kwargs["search_token"],
        )
        photo = _matched_search_photo_or_404(search=search, photo_id=kwargs["photo_id"])
        if as_attachment:
            raise Http404("Downloads are available only to authorized client accounts.")
        return build_photo_response(photo, as_attachment=False)

    if "photo_id" in kwargs and can_manage_face_delivery(request.user):
        photo = get_object_or_404(EventPhoto.objects.select_related("event"), pk=kwargs["photo_id"], is_active=True)
        return build_photo_response(photo, as_attachment=as_attachment)

    raise Http404("Photo not found.")


class FaceDeliveryDashboardView(FaceDeliveryAccessMixin, TemplateView):
    template_name = "dashboard/face_delivery/dashboard.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        event_stats = (
            Booking.objects.annotate(
                photo_count=Count("delivery_photos", distinct=True),
                processed_count=Count(
                    "delivery_photos",
                    filter=Q(delivery_photos__processed_status="completed"),
                    distinct=True,
                ),
                search_count=Count("client_face_searches", distinct=True),
            )
            .order_by("-event_date")[:8]
        )
        context.update(
            {
                "event_stats": event_stats,
                "total_event_galleries": EventGalleryAccess.objects.count(),
                "total_uploaded_photos": EventPhoto.objects.count(),
                "total_processed_photos": EventPhoto.objects.filter(processed_status="completed").count(),
                "total_client_searches": ClientFaceSearch.objects.count(),
                "pending_processing": EventPhoto.objects.filter(
                    processed_status__in=["queued", "processing", "pending"]
                ).count(),
                "registered_client_faces": ClientFaceProfile.objects.filter(verified=True).count(),
                "active_client_accesses": ClientEventAccess.objects.filter(is_active=True, user__isnull=False).count(),
            }
        )
        return context


class EventFaceDeliveryListView(FaceDeliveryAccessMixin, ListView):
    template_name = "dashboard/face_delivery/event_list.html"
    context_object_name = "items"
    paginate_by = 20

    def get_queryset(self):
        query = self.request.GET.get("q", "").strip()
        status = self.request.GET.get("status", "").strip()
        queryset = Booking.objects.annotate(
            photo_count=Count("delivery_photos", distinct=True),
            processed_count=Count(
                "delivery_photos",
                filter=Q(delivery_photos__processed_status="completed"),
                distinct=True,
            ),
            failed_count=Count(
                "delivery_photos",
                filter=Q(delivery_photos__processed_status="failed"),
                distinct=True,
            ),
            search_count=Count("client_face_searches", distinct=True),
            client_access_count=Count(
                "client_accesses",
                filter=Q(client_accesses__is_active=True, client_accesses__user__isnull=False),
                distinct=True,
            ),
        ).order_by("-event_date", "-created_at")
        if query:
            queryset = queryset.filter(
                Q(client_name__icontains=query)
                | Q(email__icontains=query)
                | Q(phone__icontains=query)
                | Q(location__icontains=query)
            )
        if status:
            queryset = queryset.filter(status=status)
        return queryset


class EventFaceDeliveryDetailView(FaceDeliveryAccessMixin, TemplateView):
    template_name = "dashboard/face_delivery/event_detail.html"

    def dispatch(self, request, *args, **kwargs):
        self.event = get_object_or_404(Booking, pk=kwargs["event_id"])
        self.access = get_event_access(self.event.pk)
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        client_searches = (
            self.event.client_face_searches.prefetch_related("matches__photo")
            .order_by("-created_at")[:10]
        )
        uploads = self.event.delivery_photos.prefetch_related("face_embeddings").all()
        absolute_url = self.request.build_absolute_uri(
            reverse("face_delivery:client_event", kwargs={"token": self.access.access_token})
        )
        context.update(
            {
                "event": self.event,
                "access": self.access,
                "access_form": EventGalleryAccessForm(instance=self.access),
                "upload_form": EventPhotoUploadForm(event=self.event),
                "photos": uploads,
                "completed_photo_count": uploads.filter(processed_status="completed").count(),
                "failed_photo_count": uploads.filter(processed_status="failed").count(),
                "recent_searches": client_searches,
                "recent_downloads": self.event.delivery_downloads.select_related("search", "user", "photo")[:10],
                "client_gallery_url": absolute_url,
                "authorized_clients": self.event.client_accesses.select_related("user").filter(
                    is_active=True,
                    user__isnull=False,
                )[:8],
            }
        )
        return context


class EventGalleryAccessUpdateView(FaceDeliveryWriteMixin, UpdateView):
    form_class = EventGalleryAccessForm
    template_name = "dashboard/common/form.html"

    def get_object(self):
        return get_event_access(self.kwargs["event_id"])

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["title"] = "Update Client Gallery Access"
        return context

    def form_valid(self, form):
        messages.success(self.request, "Gallery access settings updated.")
        return super().form_valid(form)

    def get_success_url(self):
        return reverse("face_delivery:event_detail", kwargs={"event_id": self.object.event_id})


class EventGalleryAccessRotateView(FaceDeliveryWriteMixin, View):
    def post(self, request, *args, **kwargs):
        access = get_event_access(kwargs["event_id"])
        access.rotate_token()
        messages.success(request, "Client gallery link rotated successfully.")
        return redirect("face_delivery:event_detail", event_id=kwargs["event_id"])


class EventPhotoUploadView(FaceDeliveryWriteMixin, FormView):
    form_class = EventPhotoUploadForm
    template_name = "dashboard/common/form.html"

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["event"] = get_object_or_404(Booking, pk=self.kwargs["event_id"])
        return kwargs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["title"] = "Upload Event Photos"
        return context

    def form_valid(self, form):
        event = form.cleaned_data["event"]
        photo_ids = []
        skipped_files = []
        for uploaded_file in form.cleaned_data["photos"]:
            checksum = checksum_file(uploaded_file)
            duplicate_exists = EventPhoto.objects.filter(
                event=event,
                checksum=checksum,
                is_active=True,
            ).exists()
            if duplicate_exists:
                skipped_files.append(getattr(uploaded_file, "name", "Unnamed photo"))
                continue
            photo = EventPhoto.objects.create(
                event=event,
                uploaded_by=self.request.user,
                original_image=uploaded_file,
                original_name=getattr(uploaded_file, "name", ""),
                file_size=getattr(uploaded_file, "size", 0),
                checksum=checksum,
                processed_status="queued",
            )
            photo_ids.append(photo.pk)
        if photo_ids:
            enqueue_event_photo_processing(photo_ids)
            messages.success(self.request, f"{len(photo_ids)} photo(s) uploaded and queued for processing.")
        if skipped_files:
            messages.warning(
                self.request,
                f"{len(skipped_files)} duplicate photo(s) were skipped for this event.",
            )
        if not photo_ids and not skipped_files:
            messages.info(self.request, "No photos were uploaded.")
        return redirect("face_delivery:event_detail", event_id=event.pk)


class EventPhotoDeleteView(FaceDeliveryWriteMixin, View):
    def post(self, request, *args, **kwargs):
        photo = get_object_or_404(EventPhoto, pk=kwargs["pk"])
        event_id = photo.event_id
        photo.delete()
        messages.success(request, "Event photo deleted.")
        return redirect("face_delivery:event_detail", event_id=event_id)


class EventPhotoRetryView(FaceDeliveryWriteMixin, View):
    def post(self, request, *args, **kwargs):
        photo = get_object_or_404(EventPhoto, pk=kwargs["pk"])
        retry_event_photo(photo.pk)
        messages.success(request, "Photo processing has been queued again.")
        return redirect("face_delivery:event_detail", event_id=photo.event_id)


class ClientSignupView(PublicSignupView):
    pass


class ClientLoginView(SharedLoginView):
    page_kicker = "Client Portal"
    page_title = "Client Login"
    page_subtitle = "For couples and clients accessing private event galleries, matched photos, and secure downloads."

    def get_support_links(self):
        return [
            {"label": "Client Signup", "url": reverse("face_delivery:client_signup")},
            {"label": "Client Password Reset", "url": reverse("face_delivery:client_password_reset")},
            {"label": "Staff Login", "url": reverse("studio:login")},
            {"label": "Back to home", "url": reverse("studio:home")},
        ]


def client_logout_view(request):
    logout(request)
    return redirect("studio:home")


class ClientDashboardView(ClientPortalAccessMixin, TemplateView):
    template_name = "public/client_portal/dashboard.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        accesses = authorized_event_accesses(self.request.user)
        recent_searches = (
            ClientFaceSearch.objects.select_related("event")
            .filter(user=self.request.user, search_source="client")
            .order_by("-created_at")[:5]
        )
        recent_downloads = (
            DownloadHistory.objects.select_related("event", "photo")
            .filter(user=self.request.user)
            .order_by("-created_at")[:5]
        )
        matched_total = (
            ClientFaceSearch.objects.filter(user=self.request.user, search_source="client")
            .aggregate(total=Sum("matched_photo_count"))
            .get("total")
            or 0
        )
        context.update(
            {
                "claim_form": kwargs.get("claim_form") or kwargs.get("form") or ClientEventClaimForm(),
                "accesses": accesses,
                "recent_searches": recent_searches,
                "recent_downloads": recent_downloads,
                "face_profile": getattr(self.request.user, "face_profile", None),
                "authorized_event_count": accesses.count(),
                "total_matches": matched_total,
                "search_count": recent_searches.count() if hasattr(recent_searches, "count") else len(recent_searches),
            }
        )
        return context


class ClientProfileView(ClientPortalAccessMixin, UpdateView):
    form_class = ClientProfileForm
    template_name = "public/client_portal/profile.html"

    def get_object(self):
        return self.request.user

    def form_valid(self, form):
        messages.success(self.request, "Your profile has been updated.")
        return super().form_valid(form)


def client_face_preview(request):
    if not request.user.is_authenticated or not getattr(request.user, "is_client_account", False):
        raise Http404("Image not found.")
    profile = get_object_or_404(ClientFaceProfile, user=request.user)
    return build_field_file_response(
        profile.face_image,
        filename=file_name(profile.face_image, f"{request.user.username}-face"),
    )

    def get_success_url(self):
        return reverse("face_delivery:client_profile")


class ClientFaceRegistrationView(ClientPortalAccessMixin, FormView):
    template_name = "public/client_portal/face_profile.html"
    form_class = ClientFaceRegistrationForm
    success_url = reverse_lazy("face_delivery:client_face_profile")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["face_profile"] = getattr(self.request.user, "face_profile", None)
        return context

    def form_valid(self, form):
        try:
            save_client_face_profile(
                self.request.user,
                form.cleaned_data["face_image"],
                capture_method=form.cleaned_data["capture_method"],
            )
        except FaceDeliveryError as exc:
            form.add_error(None, str(exc))
            return self.form_invalid(form)

        messages.success(self.request, "Your face profile has been saved and is ready for matching.")
        return super().form_valid(form)


class ClientEventClaimView(ClientPortalAccessMixin, FormView):
    template_name = "public/client_portal/dashboard.html"
    form_class = ClientEventClaimForm
    success_url = reverse_lazy("face_delivery:client_dashboard")

    def get_context_data(self, **kwargs):
        accesses = authorized_event_accesses(self.request.user)
        recent_searches = (
            ClientFaceSearch.objects.select_related("event")
            .filter(user=self.request.user, search_source="client")
            .order_by("-created_at")[:5]
        )
        recent_downloads = (
            DownloadHistory.objects.select_related("event", "photo")
            .filter(user=self.request.user)
            .order_by("-created_at")[:5]
        )
        matched_total = (
            ClientFaceSearch.objects.filter(user=self.request.user, search_source="client")
            .aggregate(total=Sum("matched_photo_count"))
            .get("total")
            or 0
        )
        context = super().get_context_data(**kwargs)
        context.update(
            {
                "claim_form": kwargs.get("claim_form") or kwargs.get("form") or self.get_form(),
                "accesses": accesses,
                "recent_searches": recent_searches,
                "recent_downloads": recent_downloads,
                "face_profile": getattr(self.request.user, "face_profile", None),
                "authorized_event_count": accesses.count(),
                "total_matches": matched_total,
                "search_count": recent_searches.count() if hasattr(recent_searches, "count") else len(recent_searches),
            }
        )
        return context

    def form_valid(self, form):
        try:
            access = claim_client_event_access(self.request.user, form.cleaned_data["access_code"])
        except InvalidEventAccessError as exc:
            form.add_error("access_code", str(exc))
            return self.form_invalid(form)

        messages.success(
            self.request,
            f"You now have access to {access.event.client_name}'s {access.event.get_event_type_display()} gallery.",
        )
        return redirect("face_delivery:client_event_gallery", event_id=access.event_id)


class ClientInviteClaimView(ClientPortalAccessMixin, View):
    def get(self, request, *args, **kwargs):
        try:
            access = claim_client_event_access(request.user, kwargs["token"])
        except InvalidEventAccessError as exc:
            messages.error(request, str(exc))
            return redirect("face_delivery:client_dashboard")

        messages.success(request, "The event invitation has been added to your client account.")
        return redirect("face_delivery:client_event_gallery", event_id=access.event_id)


class ClientEventGalleryView(ClientPortalAccessMixin, TemplateView):
    template_name = "public/client_portal/event_gallery.html"

    def dispatch(self, request, *args, **kwargs):
        self.client_access = get_client_access_or_404(request.user, kwargs["event_id"])
        self.event = self.client_access.event
        self.gallery_access = get_or_create_event_gallery_access(self.event)
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        recent_searches = (
            ClientFaceSearch.objects.filter(
                user=self.request.user,
                event=self.event,
                search_source="client",
            )
            .order_by("-created_at")[:6]
        )
        latest_search = recent_searches.first() if hasattr(recent_searches, "first") else None
        context.update(
            {
                "event": self.event,
                "client_access": self.client_access,
                "gallery_access": self.gallery_access,
                "face_profile": getattr(self.request.user, "face_profile", None),
                "search_form": kwargs.get("search_form")
                or ClientFaceSearchForm(
                    event=self.event,
                    access=self.gallery_access,
                    user=self.request.user,
                    search_source="client",
                ),
                "recent_searches": recent_searches,
                "latest_search": latest_search,
                "completed_photo_count": self.event.delivery_photos.filter(processed_status="completed").count(),
            }
        )
        return context

    def post(self, request, *args, **kwargs):
        action = request.POST.get("action")
        if action == "use_registered_face":
            try:
                search = create_registered_face_search(request.user, self.event, request)
            except FaceDeliveryError as exc:
                messages.error(request, str(exc))
                return redirect("face_delivery:client_event_gallery", event_id=self.event.id)
            return redirect(
                "face_delivery:client_event_results",
                event_id=self.event.id,
                search_token=search.search_token,
            )

        form = ClientFaceSearchForm(
            request.POST,
            request.FILES,
            event=self.event,
            access=self.gallery_access,
            user=request.user,
            search_source="client",
        )
        if form.is_valid():
            search = form.save(commit=True)
            search.requested_ip = get_client_ip(request)
            search.user_agent = request.META.get("HTTP_USER_AGENT", "")
            search.save(update_fields=["requested_ip", "user_agent", "updated_at"])
            enqueue_client_face_search(search.pk)
            return redirect(
                "face_delivery:client_event_results",
                event_id=self.event.id,
                search_token=search.search_token,
            )

        return render(
            request,
            self.template_name,
            self.get_context_data(search_form=form),
        )


class ClientEventResultsView(ClientPortalAccessMixin, DetailView):
    template_name = "public/client_portal/event_results.html"
    context_object_name = "search"
    slug_field = "search_token"
    slug_url_kwarg = "search_token"

    def dispatch(self, request, *args, **kwargs):
        self.client_access = get_client_access_or_404(request.user, kwargs["event_id"])
        self.event = self.client_access.event
        return super().dispatch(request, *args, **kwargs)

    def get_queryset(self):
        return (
            ClientFaceSearch.objects.select_related("event", "gallery_access", "user")
            .filter(
                user=self.request.user,
                event=self.event,
                search_source="client",
            )
            .prefetch_related("matches__photo")
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        matches_queryset = self.object.matches.select_related("photo").order_by("-similarity_score", "-created_at")
        paginator = Paginator(matches_queryset, 24)
        page_obj = paginator.get_page(self.request.GET.get("page"))
        context.update(
            {
                "event": self.object.event,
                "client_access": self.client_access,
                "matches": page_obj.object_list,
                "page_obj": page_obj,
                "download_form": PhotoSelectionDownloadForm(),
                "poll_results": self.object.processed_status in {"pending", "processing"},
            }
        )
        return context


class ClientEventPhotoPreviewView(ClientPortalAccessMixin, View):
    def get(self, request, *args, **kwargs):
        return redirect(
            "face_delivery:secure_photo",
            event_id=kwargs["event_id"],
            search_token=kwargs["search_token"],
            photo_id=kwargs["photo_id"],
        )


class ClientEventSinglePhotoDownloadView(ClientPortalAccessMixin, View):
    def get(self, request, *args, **kwargs):
        preview_url = reverse(
            "face_delivery:secure_photo",
            kwargs={
                "event_id": kwargs["event_id"],
                "search_token": kwargs["search_token"],
                "photo_id": kwargs["photo_id"],
            },
        )
        return redirect(f"{preview_url}?download=1")


class ClientEventZipDownloadView(ClientPortalAccessMixin, View):
    def post(self, request, *args, **kwargs):
        get_client_access_or_404(request.user, kwargs["event_id"])
        search = get_object_or_404(
            ClientFaceSearch.objects.filter(
                user=request.user,
                event_id=kwargs["event_id"],
                search_source="client",
            ),
            search_token=kwargs["search_token"],
        )
        form = PhotoSelectionDownloadForm(request.POST)
        if not form.is_valid():
            messages.error(request, "Could not build the selected download.")
            return redirect(
                "face_delivery:client_event_results",
                event_id=search.event_id,
                search_token=search.search_token,
            )

        selected_ids = form.cleaned_photo_ids()
        matches = search.matches.select_related("photo")
        if selected_ids:
            matches = matches.filter(photo_id__in=selected_ids)
        photos = [item.photo for item in matches]
        if not photos:
            messages.error(request, "Select at least one matched photo to download.")
            return redirect(
                "face_delivery:client_event_results",
                event_id=search.event_id,
                search_token=search.search_token,
            )
        response, _download = build_zip_download(search, photos, request)
        return response


class ClientEventFaceSearchView(FormView):
    form_class = ClientFaceSearchForm
    template_name = "public/face_delivery/event_gallery.html"

    def dispatch(self, request, *args, **kwargs):
        self.access = get_public_access(kwargs["token"])
        self.event = self.access.event
        return super().dispatch(request, *args, **kwargs)

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["event"] = self.event
        kwargs["access"] = self.access
        return kwargs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            {
                "event": self.event,
                "access": self.access,
                "client_title": f"{self.event.client_name} private gallery",
            }
        )
        return context

    def form_valid(self, form):
        search = form.save(commit=True)
        search.requested_ip = get_client_ip(self.request)
        search.user_agent = self.request.META.get("HTTP_USER_AGENT", "")
        search.save(update_fields=["requested_ip", "user_agent", "updated_at"])
        enqueue_client_face_search(search.pk)
        return redirect(
            "face_delivery:client_results",
            token=self.access.access_token,
            search_token=search.search_token,
        )


class ClientSearchResultsView(DetailView):
    template_name = "public/face_delivery/results.html"
    context_object_name = "search"
    slug_field = "search_token"
    slug_url_kwarg = "search_token"

    def get_queryset(self):
        access = get_public_access(self.kwargs["token"])
        self.access = access
        return (
            ClientFaceSearch.objects.select_related("event", "gallery_access")
            .filter(gallery_access=access)
            .prefetch_related("matches__photo")
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        matches = self.object.matches.select_related("photo").order_by("-similarity_score", "-created_at")
        context.update(
            {
                "event": self.object.event,
                "access": self.access,
                "matches": matches,
                "download_form": PhotoSelectionDownloadForm(),
                "poll_results": self.object.processed_status in {"pending", "processing"},
            }
        )
        return context


class GuestPhotoPreviewView(View):
    def get(self, request, *args, **kwargs):
        return redirect(
            "face_delivery:secure_photo_public",
            token=kwargs["token"],
            search_token=kwargs["search_token"],
            photo_id=kwargs["photo_id"],
        )


class ClientSinglePhotoDownloadView(View):
    def get(self, request, *args, **kwargs):
        raise Http404("Downloads are available only to authorized client accounts.")


class ClientZipDownloadView(View):
    def post(self, request, *args, **kwargs):
        raise Http404("Downloads are available only to authorized client accounts.")


class DeliveryArchiveDownloadView(FaceDeliveryAccessMixin, View):
    def get(self, request, *args, **kwargs):
        download = get_object_or_404(DownloadHistory, pk=kwargs["pk"])
        if not download.archive_file:
            raise Http404("Archive not found.")
        return build_field_file_response(
            download.archive_file,
            as_attachment=True,
            filename=file_name(download.archive_file, f"delivery-{download.pk}.zip"),
        )
