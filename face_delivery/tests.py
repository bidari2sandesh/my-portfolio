import shutil
import uuid
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

from django.conf import settings
from django.core.management import call_command
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from studio.models import Booking, User, WebsiteSetting

from .exceptions import FaceNotFoundError
from .models import ClientEventAccess, ClientFaceProfile, ClientFaceSearch, EventPhoto
from .services.backend import FaceDetectionResult
from .services.client_portal import save_client_face_profile
from .services.media import build_photo_response
from .services.processing import process_client_face_search, process_event_photo


class FakeBackend:
    def extract_faces(self, image_path, require_single=False):
        with Image.open(image_path) as image:
            red, green, blue = image.getpixel((0, 0))

        if blue > 200 and blue > red and blue > green:
            raise FaceNotFoundError("No face found.")
        if red >= green:
            return [
                FaceDetectionResult(
                    embedding=[1.0, 0.0, 0.0],
                    score=0.98,
                    location={"x": 1, "y": 1, "width": 10, "height": 10, "score": 0.98},
                )
            ]
        if green > red:
            return [
                FaceDetectionResult(
                    embedding=[2.0, 0.0, 0.0],
                    score=0.97,
                    location={"x": 1, "y": 1, "width": 10, "height": 10, "score": 0.97},
                )
            ]
        return [
            FaceDetectionResult(
                embedding=[3.0, 0.0, 0.0],
                score=0.95,
                location={"x": 1, "y": 1, "width": 10, "height": 10, "score": 0.95},
            )
        ]

    def compare_embeddings(self, first_embedding, second_embedding):
        return 0.92 if first_embedding[0] == second_embedding[0] else 0.12


@override_settings(FACE_DELIVERY_TASK_MODE="inline")
class FaceDeliveryTests(TestCase):
    def setUp(self):
        self.temp_media = Path(settings.BASE_DIR) / ".tmp_test_media" / uuid.uuid4().hex
        self.temp_media.mkdir(parents=True, exist_ok=True)
        self.override = override_settings(MEDIA_ROOT=self.temp_media)
        self.override.enable()
        self.user = User.objects.create_user(
            username="face-admin",
            email="face-admin@example.com",
            password="secret123",
        )
        self.booking = Booking.objects.create(
            client_name="Client One",
            email="client1@example.com",
            phone="+977980000001",
            event_type="wedding",
            event_date="2026-04-20",
            location="Kathmandu",
            message="Wedding booking",
        )
        self.other_booking = Booking.objects.create(
            client_name="Client Two",
            email="client2@example.com",
            phone="+977980000002",
            event_type="event",
            event_date="2026-04-25",
            location="Pokhara",
            message="Corporate event",
        )

    def tearDown(self):
        self.override.disable()
        shutil.rmtree(self.temp_media, ignore_errors=True)

    def create_image(self, name, color=(180, 180, 180)):
        buffer = BytesIO()
        image = Image.new("RGB", (100, 100), color=color)
        image.save(buffer, format="JPEG")
        buffer.seek(0)
        return SimpleUploadedFile(name, buffer.read(), content_type="image/jpeg")

    def enable_watermark(self):
        WebsiteSetting.objects.create(
            website_name="Gaau Besi",
            enable_photo_watermark=True,
            show_copyright_text=True,
            watermark_text="Copyright Gaau Besi Logistics",
        )

    def test_booking_signal_creates_gallery_access(self):
        self.assertTrue(hasattr(self.booking, "gallery_access"))
        self.assertTrue(self.booking.gallery_access.access_token)

    @patch("face_delivery.services.processing.get_face_backend", return_value=FakeBackend())
    def test_process_event_photo_creates_embeddings(self, _backend):
        photo = EventPhoto.objects.create(
            event=self.booking,
            uploaded_by=self.user,
            original_image=self.create_image("match-photo.jpg", color=(240, 20, 20)),
        )

        process_event_photo(photo.pk)
        photo.refresh_from_db()

        self.assertEqual(photo.processed_status, "completed")
        self.assertEqual(photo.face_count, 1)
        self.assertEqual(photo.face_embeddings.count(), 1)
        self.assertEqual(photo.face_embeddings.first().embedding_data[0], 1.0)

    @patch("face_delivery.management.commands.process_face_delivery_pending.process_event_photo")
    def test_process_face_delivery_pending_repairs_completed_photos_missing_embeddings(self, mock_process_event_photo):
        photo = EventPhoto.objects.create(
            event=self.booking,
            uploaded_by=self.user,
            original_image=self.create_image("needs-reindex.jpg", color=(240, 20, 20)),
            processed_status="completed",
            face_count=2,
            processing_note="Seeded as completed without embeddings.",
        )

        call_command("process_face_delivery_pending", event_id=self.booking.pk)

        mock_process_event_photo.assert_called_once_with(photo.pk)

    @patch("face_delivery.services.processing.get_face_backend", return_value=FakeBackend())
    def test_client_search_matches_only_photos_in_same_event(self, _backend):
        matching_photo = EventPhoto.objects.create(
            event=self.booking,
            uploaded_by=self.user,
            original_image=self.create_image("match-event.jpg", color=(240, 20, 20)),
        )
        other_photo = EventPhoto.objects.create(
            event=self.other_booking,
            uploaded_by=self.user,
            original_image=self.create_image("other-event.jpg", color=(20, 240, 20)),
        )
        process_event_photo(matching_photo.pk)
        process_event_photo(other_photo.pk)

        search = ClientFaceSearch.objects.create(
            event=self.booking,
            gallery_access=self.booking.gallery_access,
            selfie_image=self.create_image("match-selfie.jpg", color=(240, 20, 20)),
        )
        process_client_face_search(search.pk)
        search.refresh_from_db()

        self.assertEqual(search.processed_status, "completed")
        self.assertEqual(search.matched_photo_count, 1)
        self.assertEqual(search.matches.first().photo.event_id, self.booking.id)

    @patch("face_delivery.services.processing.get_face_backend", return_value=FakeBackend())
    def test_public_client_search_view_returns_results(self, _backend):
        photo = EventPhoto.objects.create(
            event=self.booking,
            uploaded_by=self.user,
            original_image=self.create_image("match-public.jpg", color=(240, 20, 20)),
        )
        process_event_photo(photo.pk)

        response = self.client.post(
            reverse("face_delivery:client_event", kwargs={"token": self.booking.gallery_access.access_token}),
            {
                "selfie_image": self.create_image("match-client.jpg", color=(240, 20, 20)),
            },
        )

        self.assertEqual(response.status_code, 302)
        results_response = self.client.get(response.url)
        self.assertEqual(results_response.status_code, 200)
        self.assertContains(results_response, "Matched Photos")

    @patch("face_delivery.views.enqueue_event_photo_processing")
    def test_duplicate_photo_upload_skips_existing_checksum(self, mock_enqueue):
        self.user.is_superuser = True
        self.user.is_staff = True
        self.user.save(update_fields=["is_superuser", "is_staff"])
        self.client.force_login(self.user)

        original = self.create_image("duplicate.jpg", color=(240, 20, 20))
        duplicate = self.create_image("duplicate-copy.jpg", color=(240, 20, 20))

        response = self.client.post(
            reverse("face_delivery:photo_upload", kwargs={"event_id": self.booking.pk}),
            {
                "photos": [original, duplicate],
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(EventPhoto.objects.filter(event=self.booking).count(), 1)
        mock_enqueue.assert_called_once()

    def test_disabled_gallery_link_returns_404(self):
        self.booking.gallery_access.is_active = False
        self.booking.gallery_access.save(update_fields=["is_active", "updated_at"])

        response = self.client.get(
            reverse("face_delivery:client_event", kwargs={"token": self.booking.gallery_access.access_token})
        )

        self.assertEqual(response.status_code, 404)

    def test_invalid_event_photo_upload_returns_form_error(self):
        self.user.is_superuser = True
        self.user.is_staff = True
        self.user.save(update_fields=["is_superuser", "is_staff"])
        self.client.force_login(self.user)

        invalid_file = SimpleUploadedFile(
            "bad-file.exe",
            b"not-an-image",
            content_type="application/octet-stream",
        )
        response = self.client.post(
            reverse("face_delivery:photo_upload", kwargs={"event_id": self.booking.pk}),
            {"photos": [invalid_file]},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Please upload a valid image file.")

    def test_delivery_photo_response_uses_watermark_when_enabled(self):
        self.enable_watermark()
        photo = EventPhoto.objects.create(
            event=self.booking,
            uploaded_by=self.user,
            original_image=self.create_image("delivery-watermark.jpg", color=(240, 20, 20)),
        )
        photo.original_image.open("rb")
        original_bytes = photo.original_image.read()
        photo.original_image.close()

        response = build_photo_response(photo)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "image/jpeg")
        self.assertNotEqual(response.content, original_bytes)

    def test_direct_event_photo_media_url_returns_404(self):
        photo = EventPhoto.objects.create(
            event=self.booking,
            uploaded_by=self.user,
            original_image=self.create_image("hidden-event-photo.jpg", color=(240, 20, 20)),
        )

        response = self.client.get(photo.original_image.url)

        self.assertEqual(response.status_code, 404)

    @patch("face_delivery.services.processing.get_face_backend", return_value=FakeBackend())
    @patch("face_delivery.services.client_portal.get_face_backend", return_value=FakeBackend())
    def test_client_face_registration_and_registered_search_workflow(self, _portal_backend, _processing_backend):
        client_user = User.objects.create_user(
            username="client-user",
            email=self.booking.email,
            password="secret123",
            account_type="client",
        )
        matching_photo = EventPhoto.objects.create(
            event=self.booking,
            uploaded_by=self.user,
            original_image=self.create_image("match-event.jpg", color=(240, 20, 20)),
        )
        process_event_photo(matching_photo.pk)

        save_client_face_profile(
            client_user,
            self.create_image("face-profile.jpg", color=(240, 20, 20)),
        )
        self.client.force_login(client_user)

        response = self.client.post(
            reverse("face_delivery:client_event_gallery", kwargs={"event_id": self.booking.pk}),
            {"action": "use_registered_face"},
        )

        self.assertEqual(response.status_code, 302)
        results_response = self.client.get(response.url)
        self.assertEqual(results_response.status_code, 200)
        self.assertContains(results_response, "Your Matched Photos")
        self.assertTrue(ClientFaceProfile.objects.filter(user=client_user, verified=True).exists())

    def test_client_can_claim_event_access_with_invitation_token(self):
        client_user = User.objects.create_user(
            username="client-claim",
            email="claim@example.com",
            password="secret123",
            account_type="client",
        )
        self.client.force_login(client_user)

        response = self.client.get(
            reverse("face_delivery:client_event_invite", kwargs={"token": self.booking.gallery_access.access_token})
        )

        self.assertEqual(response.status_code, 302)
        self.assertTrue(
            ClientEventAccess.objects.filter(user=client_user, event=self.booking, is_active=True).exists()
        )

    @patch("face_delivery.services.processing.get_face_backend", return_value=FakeBackend())
    def test_public_secure_photo_download_is_blocked(self, _backend):
        photo = EventPhoto.objects.create(
            event=self.booking,
            uploaded_by=self.user,
            original_image=self.create_image("public-blocked.jpg", color=(240, 20, 20)),
        )
        process_event_photo(photo.pk)

        self.client.post(
            reverse("face_delivery:client_event", kwargs={"token": self.booking.gallery_access.access_token}),
            {
                "selfie_image": self.create_image("public-view-selfie.jpg", color=(240, 20, 20)),
            },
        )
        search = ClientFaceSearch.objects.latest("created_at")

        response = self.client.get(
            reverse(
                "face_delivery:secure_photo_public",
                kwargs={
                    "token": self.booking.gallery_access.access_token,
                    "search_token": search.search_token,
                    "photo_id": photo.pk,
                },
            )
            + "?download=1"
        )

        self.assertEqual(response.status_code, 404)
