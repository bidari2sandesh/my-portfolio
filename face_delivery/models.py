import secrets
import uuid
import hashlib
import string
from pathlib import Path

from django.conf import settings
from django.core.validators import FileExtensionValidator, MinValueValidator
from django.db import models
from django.urls import reverse

from studio.models import TimeStampedModel


IMAGE_VALIDATORS = [
    FileExtensionValidator(allowed_extensions=["jpg", "jpeg", "png", "webp"]),
]

PHOTO_STATUS_CHOICES = [
    ("pending", "Pending"),
    ("queued", "Queued"),
    ("processing", "Processing"),
    ("completed", "Completed"),
    ("failed", "Failed"),
]

SEARCH_STATUS_CHOICES = [
    ("pending", "Pending"),
    ("processing", "Processing"),
    ("completed", "Completed"),
    ("failed", "Failed"),
]

CAPTURE_METHOD_CHOICES = [
    ("upload", "Selfie Upload"),
    ("camera", "Camera Scan"),
    ("registered", "Registered Face"),
]

DOWNLOAD_TYPE_CHOICES = [
    ("single", "Single Photo"),
    ("multi", "Multi Select Download"),
    ("zip", "ZIP Download"),
]

SEARCH_SOURCE_CHOICES = [
    ("guest", "Guest Token Search"),
    ("client", "Client Account Search"),
]


def event_photo_upload_to(instance, filename):
    ext = Path(filename).suffix.lower()
    name = uuid.uuid4().hex
    return f"face_delivery/events/{instance.event_id}/{name}{ext}"


def search_selfie_upload_to(instance, filename):
    ext = Path(filename).suffix.lower()
    name = uuid.uuid4().hex
    return f"face_delivery/searches/{instance.event_id}/{name}{ext}"


def client_face_upload_to(instance, filename):
    ext = Path(filename).suffix.lower()
    name = uuid.uuid4().hex
    return f"face_delivery/client_faces/{instance.user_id}/{name}{ext}"


def download_archive_upload_to(instance, filename):
    ext = Path(filename).suffix.lower() or ".zip"
    name = uuid.uuid4().hex
    return f"face_delivery/downloads/{instance.event_id}/{name}{ext}"


class EventGalleryAccess(TimeStampedModel):
    event = models.OneToOneField(
        "studio.Booking",
        on_delete=models.CASCADE,
        related_name="gallery_access",
    )
    access_token = models.CharField(max_length=64, unique=True, blank=True)
    is_active = models.BooleanField(default=True)
    expires_at = models.DateTimeField(blank=True, null=True)
    allow_camera_scan = models.BooleanField(default=True)
    note = models.TextField(blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="gallery_access_links_created",
    )
    last_opened_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        ordering = ["-event__event_date", "event__client_name"]
        verbose_name = "Event Gallery Access"
        verbose_name_plural = "Event Gallery Access"

    def __str__(self):
        return f"{self.event.client_name} gallery access"

    def generate_token(self):
        return secrets.token_urlsafe(32)

    def rotate_token(self):
        self.access_token = self.generate_token()
        self.save(update_fields=["access_token", "updated_at"])

    def save(self, *args, **kwargs):
        if not self.access_token:
            self.access_token = self.generate_token()
        super().save(*args, **kwargs)


class EventPhoto(TimeStampedModel):
    event = models.ForeignKey(
        "studio.Booking",
        on_delete=models.CASCADE,
        related_name="delivery_photos",
    )
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name="delivery_photos_uploaded",
    )
    original_image = models.ImageField(
        upload_to=event_photo_upload_to,
        validators=IMAGE_VALIDATORS,
    )
    original_name = models.CharField(max_length=255, blank=True)
    file_size = models.PositiveBigIntegerField(default=0)
    checksum = models.CharField(max_length=64, blank=True, db_index=True)
    processed_status = models.CharField(
        max_length=20,
        choices=PHOTO_STATUS_CHOICES,
        default="pending",
        db_index=True,
    )
    face_count = models.PositiveIntegerField(default=0)
    processing_note = models.TextField(blank=True)
    processed_at = models.DateTimeField(blank=True, null=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["event", "processed_status"]),
            models.Index(fields=["event", "checksum"]),
        ]
        verbose_name = "Event Photo"
        verbose_name_plural = "Event Photos"

    def __str__(self):
        return self.original_name or Path(self.original_image.name).name or f"Event photo {self.pk}"

    def save(self, *args, **kwargs):
        if self.original_image:
            if not self.original_name:
                self.original_name = Path(self.original_image.name).name
            if not self.file_size:
                self.file_size = getattr(self.original_image, "size", 0) or 0
            if not self.checksum:
                hasher = hashlib.sha256()
                file_obj = getattr(self.original_image, "file", self.original_image)
                if hasattr(file_obj, "seek"):
                    file_obj.seek(0)
                for chunk in self.original_image.chunks():
                    hasher.update(chunk)
                if hasattr(file_obj, "seek"):
                    file_obj.seek(0)
                self.checksum = hasher.hexdigest()
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        storage = self.original_image.storage if self.original_image else None
        name = self.original_image.name if self.original_image else None
        super().delete(*args, **kwargs)
        if storage and name and storage.exists(name):
            storage.delete(name)


class FaceEmbedding(TimeStampedModel):
    event = models.ForeignKey(
        "studio.Booking",
        on_delete=models.CASCADE,
        related_name="face_embeddings",
    )
    photo = models.ForeignKey(
        EventPhoto,
        on_delete=models.CASCADE,
        related_name="face_embeddings",
    )
    face_index = models.PositiveIntegerField()
    detector_score = models.FloatField(default=0.0)
    similarity_threshold = models.FloatField(default=0.42)
    embedding_data = models.JSONField(default=list)
    face_location = models.JSONField(default=dict)

    class Meta:
        ordering = ["photo_id", "face_index"]
        unique_together = [("photo", "face_index")]
        indexes = [
            models.Index(fields=["event", "photo"]),
        ]
        verbose_name = "Face Embedding"
        verbose_name_plural = "Face Embeddings"

    def __str__(self):
        return f"{self.photo_id} / face {self.face_index}"


class ClientFaceProfile(TimeStampedModel):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="face_profile",
    )
    face_image = models.ImageField(
        upload_to=client_face_upload_to,
        validators=IMAGE_VALIDATORS,
    )
    capture_method = models.CharField(max_length=20, choices=CAPTURE_METHOD_CHOICES, default="upload")
    face_embedding = models.JSONField(default=list, blank=True)
    face_location = models.JSONField(default=dict, blank=True)
    verified = models.BooleanField(default=False)
    processing_note = models.TextField(blank=True)
    processed_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        ordering = ["-updated_at"]
        verbose_name = "Client Face Profile"
        verbose_name_plural = "Client Face Profiles"

    def __str__(self):
        return f"{self.user} face profile"

    @property
    def preview_url(self):
        if self.face_image:
            return reverse("face_delivery:client_face_preview")
        return ""

    def delete(self, *args, **kwargs):
        storage = self.face_image.storage if self.face_image else None
        name = self.face_image.name if self.face_image else None
        super().delete(*args, **kwargs)
        if storage and name and storage.exists(name):
            storage.delete(name)


class ClientEventAccess(TimeStampedModel):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="client_event_accesses",
        blank=True,
        null=True,
    )
    event = models.ForeignKey(
        "studio.Booking",
        on_delete=models.CASCADE,
        related_name="client_accesses",
    )
    access_code = models.CharField(max_length=24, unique=True, blank=True)
    invitation_token = models.CharField(max_length=64, unique=True, blank=True)
    is_active = models.BooleanField(default=True)
    granted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name="client_event_accesses_granted",
    )
    claimed_at = models.DateTimeField(blank=True, null=True)
    access_note = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "event"],
                condition=models.Q(user__isnull=False),
                name="unique_client_event_access_user_event",
            ),
        ]
        indexes = [
            models.Index(fields=["event", "is_active"]),
            models.Index(fields=["user", "is_active"]),
        ]
        verbose_name = "Client Event Access"
        verbose_name_plural = "Client Event Access"

    def __str__(self):
        if self.user:
            return f"{self.user} -> {self.event}"
        return f"Unclaimed access -> {self.event}"

    @staticmethod
    def generate_access_code():
        alphabet = string.ascii_uppercase + string.digits
        return "".join(secrets.choice(alphabet) for _ in range(8))

    @staticmethod
    def generate_invitation_token():
        return secrets.token_urlsafe(24)

    def save(self, *args, **kwargs):
        if not self.access_code:
            access_code = self.generate_access_code()
            while ClientEventAccess.objects.filter(access_code=access_code).exclude(pk=self.pk).exists():
                access_code = self.generate_access_code()
            self.access_code = access_code
        if not self.invitation_token:
            invitation_token = self.generate_invitation_token()
            while ClientEventAccess.objects.filter(invitation_token=invitation_token).exclude(pk=self.pk).exists():
                invitation_token = self.generate_invitation_token()
            self.invitation_token = invitation_token
        super().save(*args, **kwargs)


class ClientFaceSearch(TimeStampedModel):
    event = models.ForeignKey(
        "studio.Booking",
        on_delete=models.CASCADE,
        related_name="client_face_searches",
    )
    gallery_access = models.ForeignKey(
        EventGalleryAccess,
        on_delete=models.CASCADE,
        related_name="searches",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name="delivery_searches",
    )
    search_token = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    search_source = models.CharField(max_length=20, choices=SEARCH_SOURCE_CHOICES, default="guest")
    capture_method = models.CharField(max_length=20, choices=CAPTURE_METHOD_CHOICES, default="upload")
    selfie_image = models.ImageField(
        upload_to=search_selfie_upload_to,
        validators=IMAGE_VALIDATORS,
        blank=True,
        null=True,
    )
    processed_status = models.CharField(
        max_length=20,
        choices=SEARCH_STATUS_CHOICES,
        default="pending",
        db_index=True,
    )
    requested_ip = models.GenericIPAddressField(blank=True, null=True)
    user_agent = models.TextField(blank=True)
    confidence_threshold = models.FloatField(default=0.42)
    face_location = models.JSONField(default=dict, blank=True)
    embedding_data = models.JSONField(default=list, blank=True)
    matched_photo_count = models.PositiveIntegerField(default=0)
    error_message = models.TextField(blank=True)
    completed_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["event", "processed_status"]),
            models.Index(fields=["user", "event"]),
        ]
        verbose_name = "Client Face Search"
        verbose_name_plural = "Client Face Searches"

    def __str__(self):
        owner = self.user or self.event.client_name
        return f"{owner} / {self.search_token}"

    def delete(self, *args, **kwargs):
        storage = self.selfie_image.storage if self.selfie_image else None
        name = self.selfie_image.name if self.selfie_image else None
        super().delete(*args, **kwargs)
        if storage and name and storage.exists(name):
            storage.delete(name)


class SearchMatch(TimeStampedModel):
    search = models.ForeignKey(
        ClientFaceSearch,
        on_delete=models.CASCADE,
        related_name="matches",
    )
    photo = models.ForeignKey(
        EventPhoto,
        on_delete=models.CASCADE,
        related_name="search_matches",
    )
    matched_face = models.ForeignKey(
        FaceEmbedding,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="search_matches",
    )
    similarity_score = models.FloatField(default=0.0)

    class Meta:
        ordering = ["-similarity_score", "-created_at"]
        unique_together = [("search", "photo")]
        indexes = [
            models.Index(fields=["search", "similarity_score"]),
        ]
        verbose_name = "Search Match"
        verbose_name_plural = "Search Matches"

    def __str__(self):
        return f"{self.search_id} -> {self.photo_id}"


class DownloadHistory(TimeStampedModel):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="delivery_downloads",
    )
    event = models.ForeignKey(
        "studio.Booking",
        on_delete=models.CASCADE,
        related_name="delivery_downloads",
    )
    photo = models.ForeignKey(
        EventPhoto,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="download_history",
    )
    search = models.ForeignKey(
        ClientFaceSearch,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="downloads",
    )
    download_type = models.CharField(max_length=20, choices=DOWNLOAD_TYPE_CHOICES)
    downloaded_photo_count = models.PositiveIntegerField(default=1, validators=[MinValueValidator(1)])
    archive_file = models.FileField(upload_to=download_archive_upload_to, blank=True, null=True)
    requested_ip = models.GenericIPAddressField(blank=True, null=True)
    user_agent = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Download History"
        verbose_name_plural = "Download History"

    def __str__(self):
        return f"{self.event.client_name} / {self.user or 'guest'} / {self.download_type}"

    @property
    def archive_download_url(self):
        if self.pk and self.archive_file:
            return reverse("face_delivery:download_archive", args=[self.pk])
        return ""

    def delete(self, *args, **kwargs):
        storage = self.archive_file.storage if self.archive_file else None
        name = self.archive_file.name if self.archive_file else None
        super().delete(*args, **kwargs)
        if storage and name and storage.exists(name):
            storage.delete(name)
