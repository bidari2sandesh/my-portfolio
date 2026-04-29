from django.contrib import admin

from .models import (
    ClientEventAccess,
    ClientFaceProfile,
    ClientFaceSearch,
    DownloadHistory,
    EventGalleryAccess,
    EventPhoto,
    FaceEmbedding,
    SearchMatch,
)


class FaceEmbeddingInline(admin.TabularInline):
    model = FaceEmbedding
    extra = 0
    readonly_fields = ("face_index", "detector_score", "similarity_threshold")


@admin.register(EventGalleryAccess)
class EventGalleryAccessAdmin(admin.ModelAdmin):
    list_display = ("event", "is_active", "allow_camera_scan", "expires_at", "last_opened_at")
    search_fields = ("event__client_name", "event__email", "access_token")
    list_filter = ("is_active", "allow_camera_scan")


@admin.register(EventPhoto)
class EventPhotoAdmin(admin.ModelAdmin):
    list_display = ("event", "original_name", "processed_status", "face_count", "uploaded_by", "created_at")
    list_filter = ("processed_status", "is_active")
    search_fields = ("event__client_name", "original_name", "checksum")
    inlines = [FaceEmbeddingInline]


class SearchMatchInline(admin.TabularInline):
    model = SearchMatch
    extra = 0
    readonly_fields = ("photo", "similarity_score", "matched_face")


@admin.register(ClientFaceSearch)
class ClientFaceSearchAdmin(admin.ModelAdmin):
    list_display = ("event", "user", "search_source", "capture_method", "processed_status", "matched_photo_count", "created_at")
    list_filter = ("search_source", "capture_method", "processed_status")
    search_fields = ("event__client_name", "search_token", "requested_ip", "user__email", "user__username")
    inlines = [SearchMatchInline]


@admin.register(ClientFaceProfile)
class ClientFaceProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "verified", "capture_method", "processed_at", "updated_at")
    list_filter = ("verified", "capture_method")
    search_fields = ("user__email", "user__username", "user__full_name")


@admin.register(ClientEventAccess)
class ClientEventAccessAdmin(admin.ModelAdmin):
    list_display = ("event", "user", "access_code", "is_active", "claimed_at", "created_at")
    list_filter = ("is_active",)
    search_fields = ("event__client_name", "user__email", "user__username", "access_code", "invitation_token")


@admin.register(DownloadHistory)
class DownloadHistoryAdmin(admin.ModelAdmin):
    list_display = ("event", "user", "photo", "download_type", "downloaded_photo_count", "created_at")
    list_filter = ("download_type",)
    search_fields = ("event__client_name", "requested_ip", "user__email", "user__username")
