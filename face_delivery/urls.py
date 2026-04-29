from django.contrib.auth import views as auth_views
from django.urls import path, reverse_lazy

from . import views

app_name = "face_delivery"

urlpatterns = [
    path("client-dashboard/", views.ClientDashboardView.as_view(), name="client_dashboard_root"),
    path("dashboard/ai-delivery/", views.FaceDeliveryDashboardView.as_view(), name="dashboard"),
    path("dashboard/ai-delivery/downloads/<int:pk>/archive/", views.DeliveryArchiveDownloadView.as_view(), name="download_archive"),
    path("dashboard/ai-delivery/photos/<int:photo_id>/secure/", views.secure_photo, name="secure_photo_admin"),
    path("dashboard/ai-delivery/events/", views.EventFaceDeliveryListView.as_view(), name="event_list"),
    path("dashboard/ai-delivery/events/<int:event_id>/", views.EventFaceDeliveryDetailView.as_view(), name="event_detail"),
    path(
        "dashboard/ai-delivery/events/<int:event_id>/access/",
        views.EventGalleryAccessUpdateView.as_view(),
        name="access_edit",
    ),
    path(
        "dashboard/ai-delivery/events/<int:event_id>/access/rotate/",
        views.EventGalleryAccessRotateView.as_view(),
        name="access_rotate",
    ),
    path(
        "dashboard/ai-delivery/events/<int:event_id>/photos/upload/",
        views.EventPhotoUploadView.as_view(),
        name="photo_upload",
    ),
    path(
        "dashboard/ai-delivery/photos/<int:pk>/delete/",
        views.EventPhotoDeleteView.as_view(),
        name="photo_delete",
    ),
    path(
        "dashboard/ai-delivery/photos/<int:pk>/retry/",
        views.EventPhotoRetryView.as_view(),
        name="photo_retry",
    ),
    path("client/signup/", views.ClientSignupView.as_view(), name="client_signup"),
    path("client/login/", views.ClientLoginView.as_view(), name="client_login"),
    path("client/logout/", views.client_logout_view, name="client_logout"),
    path(
        "client/password-reset/",
        auth_views.PasswordResetView.as_view(
            template_name="public/client_portal/password_reset_form.html",
            email_template_name="public/client_portal/password_reset_email.txt",
            subject_template_name="public/client_portal/password_reset_subject.txt",
            success_url=reverse_lazy("face_delivery:client_password_reset_done"),
        ),
        name="client_password_reset",
    ),
    path(
        "client/password-reset/done/",
        auth_views.PasswordResetDoneView.as_view(
            template_name="public/client_portal/password_reset_done.html",
        ),
        name="client_password_reset_done",
    ),
    path(
        "client/reset/<uidb64>/<token>/",
        auth_views.PasswordResetConfirmView.as_view(
            template_name="public/client_portal/password_reset_confirm.html",
            success_url=reverse_lazy("face_delivery:client_password_reset_complete"),
        ),
        name="client_password_reset_confirm",
    ),
    path(
        "client/reset/complete/",
        auth_views.PasswordResetCompleteView.as_view(
            template_name="public/client_portal/password_reset_complete.html",
        ),
        name="client_password_reset_complete",
    ),
    path("client/dashboard/", views.ClientDashboardView.as_view(), name="client_dashboard"),
    path("client/profile/", views.ClientProfileView.as_view(), name="client_profile"),
    path("client/face/preview/", views.client_face_preview, name="client_face_preview"),
    path("client/face/", views.ClientFaceRegistrationView.as_view(), name="client_face_profile"),
    path("client/events/claim/", views.ClientEventClaimView.as_view(), name="client_event_claim"),
    path("client/events/invite/<str:token>/", views.ClientInviteClaimView.as_view(), name="client_event_invite"),
    path("client/events/<int:event_id>/", views.ClientEventGalleryView.as_view(), name="client_event_gallery"),
    path(
        "client/events/<int:event_id>/results/<uuid:search_token>/",
        views.ClientEventResultsView.as_view(),
        name="client_event_results",
    ),
    path(
        "client/events/<int:event_id>/results/<uuid:search_token>/photos/<int:photo_id>/",
        views.secure_photo,
        name="secure_photo",
    ),
    path(
        "client/events/<int:event_id>/results/<uuid:search_token>/photos/<int:photo_id>/preview/",
        views.ClientEventPhotoPreviewView.as_view(),
        name="client_event_photo_preview",
    ),
    path(
        "client/events/<int:event_id>/results/<uuid:search_token>/photos/<int:photo_id>/download/",
        views.ClientEventSinglePhotoDownloadView.as_view(),
        name="client_event_photo_download",
    ),
    path(
        "client/events/<int:event_id>/results/<uuid:search_token>/download/",
        views.ClientEventZipDownloadView.as_view(),
        name="client_event_download_zip",
    ),
    path("client-gallery/<str:token>/", views.ClientEventFaceSearchView.as_view(), name="client_event"),
    path(
        "client-gallery/<str:token>/results/<uuid:search_token>/",
        views.ClientSearchResultsView.as_view(),
        name="client_results",
    ),
    path(
        "client-gallery/<str:token>/results/<uuid:search_token>/photos/<int:photo_id>/",
        views.secure_photo,
        name="secure_photo_public",
    ),
    path(
        "client-gallery/<str:token>/results/<uuid:search_token>/photos/<int:photo_id>/preview/",
        views.GuestPhotoPreviewView.as_view(),
        name="photo_preview",
    ),
    path(
        "client-gallery/<str:token>/results/<uuid:search_token>/photos/<int:photo_id>/download/",
        views.ClientSinglePhotoDownloadView.as_view(),
        name="photo_download",
    ),
    path(
        "client-gallery/<str:token>/results/<uuid:search_token>/download/",
        views.ClientZipDownloadView.as_view(),
        name="download_zip",
    ),
]
