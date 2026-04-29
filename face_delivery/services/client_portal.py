import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from django.db import transaction
from django.utils import timezone

from face_delivery.exceptions import FaceDeliveryError, InvalidEventAccessError
from face_delivery.models import (
    ClientEventAccess,
    ClientFaceProfile,
    ClientFaceSearch,
    EventGalleryAccess,
)
from face_delivery.services.backend import get_face_backend
from face_delivery.services.processing import enqueue_client_face_search
from face_delivery.services.utils import get_client_ip, validate_image_upload
from studio.models import Booking


def _persist_uploaded_file_temporarily(uploaded_file):
    suffix = Path(getattr(uploaded_file, "name", "")).suffix or ".jpg"
    with NamedTemporaryFile(delete=False, suffix=suffix) as temp_file:
        if hasattr(uploaded_file, "seek"):
            uploaded_file.seek(0)
        if hasattr(uploaded_file, "chunks"):
            for chunk in uploaded_file.chunks():
                temp_file.write(chunk)
        else:
            temp_file.write(uploaded_file.read())
        temp_path = temp_file.name
    if hasattr(uploaded_file, "seek"):
        uploaded_file.seek(0)
    return temp_path


def save_client_face_profile(user, uploaded_file, capture_method="upload"):
    validate_image_upload(uploaded_file)
    backend = get_face_backend()
    temp_path = _persist_uploaded_file_temporarily(uploaded_file)
    try:
        detection = backend.extract_faces(temp_path, require_single=True)[0]
    finally:
        if os.path.exists(temp_path):
            os.unlink(temp_path)

    profile = ClientFaceProfile.objects.filter(user=user).first()
    if not profile:
        profile = ClientFaceProfile(user=user)
    old_storage = profile.face_image.storage if profile.face_image else None
    old_name = profile.face_image.name if profile.face_image else None
    profile.face_image = uploaded_file
    profile.capture_method = capture_method
    profile.face_embedding = detection.embedding
    profile.face_location = detection.location
    profile.verified = True
    profile.processing_note = ""
    profile.processed_at = timezone.now()
    profile.save()
    if old_storage and old_name and old_name != profile.face_image.name and old_storage.exists(old_name):
        old_storage.delete(old_name)
    return profile


def get_or_create_event_gallery_access(event):
    access, _ = EventGalleryAccess.objects.get_or_create(event=event)
    return access


def get_or_create_client_event_access(user, event, *, granted_by=None, claimed=False):
    defaults = {}
    if granted_by:
        defaults["granted_by"] = granted_by
    if claimed:
        defaults["claimed_at"] = timezone.now()
    access, created = ClientEventAccess.objects.get_or_create(
        user=user,
        event=event,
        defaults=defaults,
    )
    if not created:
        updated_fields = []
        if granted_by and access.granted_by_id != granted_by.id:
            access.granted_by = granted_by
            updated_fields.append("granted_by")
        if claimed and not access.claimed_at:
            access.claimed_at = timezone.now()
            updated_fields.append("claimed_at")
        if updated_fields:
            updated_fields.append("updated_at")
            access.save(update_fields=updated_fields)
    return access


def sync_email_based_accesses(user):
    if not getattr(user, "email", ""):
        return
    events = Booking.objects.filter(email__iexact=user.email)
    for event in events:
        get_or_create_client_event_access(user, event, claimed=True)


def authorized_event_accesses(user):
    sync_email_based_accesses(user)
    return (
        ClientEventAccess.objects.select_related("event")
        .filter(user=user, is_active=True)
        .order_by("-event__event_date", "-created_at")
    )


def require_client_event_access(user, event_id):
    sync_email_based_accesses(user)
    access = (
        ClientEventAccess.objects.select_related("event")
        .filter(user=user, event_id=event_id, is_active=True)
        .first()
    )
    if not access:
        raise InvalidEventAccessError("You are not authorized to access this event gallery.")
    return access


def claim_client_event_access(user, identifier):
    identifier = (identifier or "").strip()
    if not identifier:
        raise InvalidEventAccessError("Enter an event code, booking ID, or invitation token.")

    direct_access = (
        ClientEventAccess.objects.select_related("event", "user")
        .filter(invitation_token=identifier)
        .first()
        or ClientEventAccess.objects.select_related("event", "user")
        .filter(access_code__iexact=identifier)
        .first()
    )
    if direct_access:
        if not direct_access.is_active:
            raise InvalidEventAccessError("This event access has been disabled.")
        if direct_access.user and direct_access.user_id != user.id:
            raise InvalidEventAccessError("This access code is already linked to another client account.")
        direct_access.user = user
        if not direct_access.claimed_at:
            direct_access.claimed_at = timezone.now()
        direct_access.save(update_fields=["user", "claimed_at", "updated_at"])
        return direct_access

    event_access = EventGalleryAccess.objects.select_related("event").filter(access_token=identifier).first()
    if event_access:
        if not event_access.is_active:
            raise InvalidEventAccessError("This invitation link has been disabled.")
        if event_access.expires_at and event_access.expires_at <= timezone.now():
            raise InvalidEventAccessError("This invitation link has expired.")
        return get_or_create_client_event_access(user, event_access.event, claimed=True)

    if identifier.isdigit():
        event = Booking.objects.filter(pk=int(identifier), email__iexact=user.email).first()
        if event:
            return get_or_create_client_event_access(user, event, claimed=True)

    raise InvalidEventAccessError("We couldn't find an authorized event for that code.")


def create_registered_face_search(user, event, request):
    if not hasattr(user, "face_profile") or not user.face_profile.verified or not user.face_profile.face_embedding:
        raise FaceDeliveryError("Please register your face before searching your gallery.")

    access = require_client_event_access(user, event.id)
    gallery_access = get_or_create_event_gallery_access(event)
    with transaction.atomic():
        search = ClientFaceSearch.objects.create(
            event=event,
            gallery_access=gallery_access,
            user=user,
            search_source="client",
            capture_method="registered",
            processed_status="pending",
            requested_ip=get_client_ip(request),
            user_agent=request.META.get("HTTP_USER_AGENT", ""),
            confidence_threshold=float(user.face_profile.face_location.get("threshold", 0.42))
            if isinstance(user.face_profile.face_location, dict)
            else 0.42,
            face_location=user.face_profile.face_location,
            embedding_data=user.face_profile.face_embedding,
        )
        if not access.claimed_at:
            access.claimed_at = timezone.now()
            access.save(update_fields=["claimed_at", "updated_at"])
    enqueue_client_face_search(search.pk)
    return search
