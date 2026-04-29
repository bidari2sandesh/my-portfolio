import json
from datetime import date
import shutil
import tempfile
from io import BytesIO

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.test import override_settings
from django.urls import reverse
from PIL import Image

from .models import Booking, DashboardNotification, GalleryItem, NotificationTypeSetting, ThemePreset, User, VideoItem, WebsiteSetting
from .theme import serialize_theme_settings, theme_defaults


class SharedLoginFlowTests(TestCase):
    def setUp(self):
        self.admin_user = User.objects.create_user(
            username="admin-user",
            email="admin@example.com",
            password="secret123",
            account_type="staff",
            is_staff=True,
            is_superuser=True,
        )
        self.client_user = User.objects.create_user(
            username="client-user",
            email="client@example.com",
            password="secret123",
            account_type="client",
        )

    def test_admin_and_client_login_routes_share_same_template(self):
        admin_login = self.client.get(reverse("studio:login"))
        client_login = self.client.get(reverse("face_delivery:client_login"))

        self.assertTemplateUsed(admin_login, "auth/login.html")
        self.assertTemplateUsed(client_login, "auth/login.html")

    def test_staff_login_page_uses_staff_copy(self):
        response = self.client.get(reverse("studio:login"))

        self.assertContains(response, "Staff Login")
        self.assertContains(response, "Studio Access")
        self.assertContains(response, reverse("face_delivery:client_login"))

    def test_client_login_page_uses_client_copy(self):
        response = self.client.get(reverse("face_delivery:client_login"))

        self.assertContains(response, "Client Login")
        self.assertContains(response, "Client Portal")
        self.assertContains(response, reverse("face_delivery:client_password_reset"))
        self.assertContains(response, reverse("face_delivery:client_signup"))

    def test_public_nav_links_to_client_and_staff_login_routes(self):
        response = self.client.get(reverse("studio:home"))

        self.assertContains(response, f'href="{reverse("face_delivery:client_login")}"')
        self.assertContains(response, "Client Gallery")
        self.assertContains(response, f'href="{reverse("studio:login")}"')
        self.assertContains(response, "Staff Login")

    def test_shared_login_redirects_admin_to_admin_dashboard(self):
        response = self.client.post(
            reverse("face_delivery:client_login"),
            {"username": self.admin_user.username, "password": "secret123"},
        )

        self.assertRedirects(
            response,
            reverse("studio:dashboard"),
            fetch_redirect_response=False,
        )

    def test_shared_login_redirects_client_to_client_dashboard(self):
        response = self.client.post(
            reverse("studio:login"),
            {"username": self.client_user.email, "password": "secret123"},
        )

        self.assertRedirects(
            response,
            reverse("face_delivery:client_dashboard"),
            fetch_redirect_response=False,
        )

    def test_shared_login_shows_identifier_error(self):
        response = self.client.post(
            reverse("studio:login"),
            {"username": "missing@example.com", "password": "secret123"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "No account was found with that username or email.")

    def test_shared_login_shows_password_error(self):
        response = self.client.post(
            reverse("studio:login"),
            {"username": self.client_user.email, "password": "wrong-password"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "The password you entered is incorrect.")

    def test_client_is_redirected_away_from_admin_dashboard(self):
        self.client.force_login(self.client_user)

        response = self.client.get(reverse("studio:dashboard"), follow=True)

        self.assertRedirects(response, reverse("face_delivery:client_dashboard"))
        self.assertContains(response, "This page is available to admin or staff accounts only.")

    def test_admin_is_redirected_away_from_client_dashboard(self):
        self.client.force_login(self.admin_user)

        response = self.client.get(reverse("face_delivery:client_dashboard"), follow=True)

        self.assertRedirects(response, reverse("studio:dashboard"))
        self.assertContains(response, "This client portal page is available to client accounts only.")

    def test_gallery_edit_page_renders(self):
        item = GalleryItem.objects.create(
            title="Sunset Story",
            category="wedding",
            image_url="https://example.com/gallery.jpg",
        )
        self.client.force_login(self.admin_user)

        response = self.client.get(reverse("studio:gallery_edit", args=[item.pk]))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "dashboard/gallery/form.html")
        self.assertContains(response, "Edit Gallery Item")

    def test_video_edit_page_renders(self):
        item = VideoItem.objects.create(
            title="Highlight Film",
            description="A cinematic recap.",
            platform="direct",
            video_url="https://example.com/highlight.mp4",
            thumbnail_url="https://example.com/highlight.jpg",
        )
        self.client.force_login(self.admin_user)

        response = self.client.get(reverse("studio:video_edit", args=[item.pk]))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "dashboard/videos/form.html")
        self.assertContains(response, "Edit Video")

    def test_portfolio_detail_page_renders(self):
        item = GalleryItem.objects.create(
            title="Editorial Moments",
            category="event",
            image_url="https://example.com/editorial.jpg",
            is_visible=True,
        )

        response = self.client.get(reverse("studio:portfolio_detail", args=[item.pk]))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, item.title)

class WatermarkMediaTests(TestCase):
    def setUp(self):
        self.temp_media = tempfile.mkdtemp()
        self.override = override_settings(MEDIA_ROOT=self.temp_media)
        self.override.enable()
        WebsiteSetting.objects.create(
            website_name="Gaau Besi",
            enable_photo_watermark=True,
            show_copyright_text=True,
            watermark_text="Copyright Gaau Besi Logistics",
        )

    def tearDown(self):
        self.override.disable()
        shutil.rmtree(self.temp_media, ignore_errors=True)

    def create_image(self, name, color=(180, 80, 80)):
        buffer = BytesIO()
        image = Image.new("RGB", (900, 600), color=color)
        image.save(buffer, format="JPEG")
        buffer.seek(0)
        return SimpleUploadedFile(name, buffer.read(), content_type="image/jpeg")

    def test_gallery_item_media_link_uses_watermark_route(self):
        item = GalleryItem.objects.create(
            title="Watermark Story",
            category="wedding",
            image=self.create_image("gallery-watermark.jpg"),
            is_visible=True,
        )

        self.assertEqual(item.media_link, reverse("studio:gallery_item_image", args=[item.pk]))

    def test_gallery_item_watermark_route_returns_changed_image(self):
        item = GalleryItem.objects.create(
            title="Watermark Story",
            category="wedding",
            image=self.create_image("gallery-watermark.jpg"),
            is_visible=True,
        )
        item.image.open("rb")
        original_bytes = item.image.read()
        item.image.close()

        response = self.client.get(reverse("studio:gallery_item_image", args=[item.pk]))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "image/jpeg")
        self.assertNotEqual(response.content, original_bytes)

    def test_film_detail_page_renders(self):
        item = VideoItem.objects.create(
            title="Ceremony Film",
            description="A full ceremony cut.",
            platform="direct",
            video_url="https://example.com/ceremony.mp4",
            thumbnail_url="https://example.com/ceremony.jpg",
            is_visible=True,
        )

        response = self.client.get(reverse("studio:film_detail", args=[item.pk]))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, item.title)


class DashboardProfilePhotoTests(TestCase):
    def setUp(self):
        self.temp_media = tempfile.mkdtemp()
        self.override = override_settings(MEDIA_ROOT=self.temp_media)
        self.override.enable()
        self.user = User.objects.create_user(
            username="profile-admin",
            email="profile@example.com",
            password="secret123",
            full_name="Sandesh",
            phone="9801000143",
            account_type="staff",
            is_staff=True,
            is_superuser=True,
        )
        self.client.force_login(self.user)

    def tearDown(self):
        self.override.disable()
        shutil.rmtree(self.temp_media, ignore_errors=True)

    def create_split_image(self, name, left_color=(210, 65, 70), right_color=(55, 90, 220)):
        buffer = BytesIO()
        image = Image.new("RGB", (400, 200), color=left_color)
        image.paste(right_color, (200, 0, 400, 200))
        image.save(buffer, format="PNG")
        buffer.seek(0)
        return SimpleUploadedFile(name, buffer.read(), content_type="image/png")

    def test_profile_page_saves_cropped_profile_photo(self):
        response = self.client.post(
            reverse("studio:profile"),
            {
                "full_name": "Sandesh",
                "email": "profile@example.com",
                "phone": "9801000143",
                "profile_image": self.create_split_image("avatar-crop.png"),
                "profile_crop_x": "200",
                "profile_crop_y": "0",
                "profile_crop_size": "200",
            },
            follow=True,
        )

        self.assertRedirects(response, reverse("studio:profile"))
        self.user.refresh_from_db()
        self.assertTrue(self.user.profile_image)
        self.assertContains(response, self.user.profile_photo_display_url)

        with Image.open(self.user.profile_image.path) as saved_image:
            self.assertEqual(saved_image.size, (480, 480))
            red, green, blue = saved_image.getpixel((240, 240))
            self.assertGreater(blue, red)
            self.assertGreater(blue, green)

    def test_profile_page_renders_existing_profile_photo_in_workspace_badge(self):
        self.user.profile_image.save("saved-avatar.png", self.create_split_image("saved-avatar.png"), save=True)

        response = self.client.get(reverse("studio:profile"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.user.profile_photo_display_url)
        self.assertContains(response, "Workspace Badge")


class DashboardNotificationApiTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="notify-admin",
            email="notify@example.com",
            password="secret123",
            account_type="staff",
            is_staff=True,
            is_superuser=True,
        )
        self.client.force_login(self.user)

    def create_booking(self):
        return Booking.objects.create(
            client_name="Aarav & Siya",
            email="booking@example.com",
            phone="9800000000",
            event_type="wedding",
            event_date=date(2026, 5, 10),
            location="Kathmandu",
            status="new",
        )

    def create_manual_notification(self, **overrides):
        payload = {
            "notification_type": "general",
            "title": "Studio walkthrough",
            "message": "Golden hour gallery is ready for your review.",
            "target_url": reverse("studio:dashboard"),
            "created_by": self.user,
        }
        payload.update(overrides)
        return DashboardNotification.objects.create(**payload)

    def test_notifications_api_returns_expected_payload_shape(self):
        self.create_booking()
        self.create_manual_notification(notification_type="gallery", title="Gallery draft")

        response = self.client.get(reverse("studio:notifications_api"))

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertIn("unread_count", payload)
        self.assertIn("notifications", payload)
        self.assertEqual(payload["unread_count"], 2)
        self.assertEqual(len(payload["notifications"]), 2)
        self.assertTrue({"id", "title", "message", "time", "is_read"}.issubset(payload["notifications"][0].keys()))

    def test_notification_read_api_marks_single_item_then_all_items(self):
        first = self.create_manual_notification(title="First update")
        self.create_manual_notification(title="Second update")
        response = self.client.get(reverse("studio:notifications_api"))
        notification_id = next(
            item["id"] for item in response.json()["notifications"] if item["title"] == first.title
        )

        single_read = self.client.post(
            reverse("studio:notifications_read_api"),
            data=f'{{"id": "{notification_id}"}}',
            content_type="application/json",
        )

        self.assertEqual(single_read.status_code, 200)
        single_payload = single_read.json()
        self.assertEqual(single_payload["unread_count"], 1)
        self.assertTrue(next(item for item in single_payload["notifications"] if item["id"] == notification_id)["is_read"])

        mark_all = self.client.post(
            reverse("studio:notifications_read_api"),
            data='{"mark_all": true}',
            content_type="application/json",
        )

        self.assertEqual(mark_all.status_code, 200)
        mark_all_payload = mark_all.json()
        self.assertEqual(mark_all_payload["unread_count"], 0)
        self.assertTrue(all(item["is_read"] for item in mark_all_payload["notifications"]))

    def test_disabled_notification_type_is_removed_from_feed(self):
        NotificationTypeSetting.objects.filter(type_key="general").update(is_enabled=False)
        self.create_manual_notification(notification_type="general")

        response = self.client.get(reverse("studio:notifications_api"))

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["unread_count"], 0)
        self.assertEqual(payload["notifications"], [])


class GlobalThemeSettingsTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="theme-admin",
            email="theme-admin@example.com",
            password="secret123",
            account_type="staff",
            is_staff=True,
            is_superuser=True,
        )
        self.settings = WebsiteSetting.objects.create(
            website_name="Theme Studio",
            hero_title="Timeless stories",
            hero_subtitle="Wedding memories, private galleries, and polished delivery.",
            primary_color="#b65a7a",
            secondary_color="#1d1630",
            accent_color="#caa06b",
            background_color="#fff6f2",
            surface_color="#fffdfc",
            border_color="#ddc9cf",
            text_primary_color="#24171d",
            text_secondary_color="#6a5560",
            success_color="#2b9b64",
            warning_color="#bf7a1d",
            danger_color="#c6525d",
            info_color="#557fb9",
            link_color="#b65a7a",
            hover_color="#ca7597",
            sidebar_color="#fff8f4",
            navbar_color="#fffdfb",
            footer_color="#21161d",
            button_color="#b65a7a",
            button_text_color="#ffffff",
            input_background_color="#ffffff",
            input_border_color="#d8c7cd",
            input_focus_color="#b65a7a",
            body_font_family="Inter",
            heading_font_family="Poppins",
            button_font_family="Inter",
            menu_font_family="DM Sans",
            form_font_family="Inter",
            base_font_size=16,
            container_width=1240,
            section_spacing=72,
            button_radius=12,
            heading_size_scale=1.05,
            line_height=1.7,
            heading_font_weight=700,
            body_font_weight=500,
            booking_button_link="/contact/",
        )

    def settings_payload(self, **overrides):
        payload = {
            "site-website_name": self.settings.website_name,
            "site-hero_title": self.settings.hero_title,
            "site-hero_subtitle": self.settings.hero_subtitle,
            "site-about_text": self.settings.about_text,
            "site-services_text": self.settings.services_text,
            "site-package_text": self.settings.package_text,
            "site-footer_text": self.settings.footer_text,
            "site-logo_url": self.settings.logo_url,
            "site-booking_button_link": self.settings.booking_button_link,
            "site-global_custom_css": self.settings.global_custom_css,
            "site-global_custom_js": self.settings.global_custom_js,
            "site-contact_email": self.settings.contact_email,
            "site-contact_phone": self.settings.contact_phone,
            "site-contact_address": self.settings.contact_address,
            "site-seo_meta_title": self.settings.seo_meta_title,
            "site-seo_meta_description": self.settings.seo_meta_description,
            "site-watermark_text": self.settings.watermark_text,
            "site-watermark_position": self.settings.watermark_position,
            "site-watermark_opacity": self.settings.watermark_opacity,
            "contact-title": "Studio Contact",
            "contact-email": "hello@example.com",
            "contact-phone": "+9779800000000",
            "contact-address": "Kathmandu",
        }
        for field_name, value in serialize_theme_settings(self.settings).items():
            payload[f"site-{field_name}"] = value
        payload.update(overrides)
        return payload

    def test_public_layout_uses_saved_theme_tokens(self):
        response = self.client.get(reverse("studio:home"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "--primary-color: #b65a7a;")
        self.assertContains(response, "--secondary-color: #1d1630;")
        self.assertContains(response, "--accent-color: #caa06b;")
        self.assertContains(response, "--heading-font:")
        self.assertContains(response, "--font-heading:")
        self.assertContains(response, "--button-bg:")
        self.assertContains(response, "--spacing-md:")
        self.assertContains(response, "css/brand_theme.css")

    def test_admin_layout_receives_theme_tokens(self):
        self.client.force_login(self.user)

        response = self.client.get(reverse("admin:index"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "--primary-color: #b65a7a;")
        self.assertContains(response, "css/admin_theme.css")

    def test_settings_page_save_updates_global_theme_colors(self):
        self.client.force_login(self.user)

        response = self.client.post(
            reverse("studio:settings"),
            self.settings_payload(
                **{
                    "action": "save_settings",
                    "site-primary_color": "#3366cc",
                    "site-secondary_color": "#2a1b4f",
                    "site-accent_color": "#f09c72",
                    "site-heading_font_family": "Playfair Display",
                    "site-menu_font_family": "Montserrat",
                }
            ),
            follow=True,
        )

        self.assertRedirects(response, reverse("studio:settings"))
        self.settings.refresh_from_db()
        self.assertEqual(self.settings.primary_color, "#3366cc")
        self.assertEqual(self.settings.secondary_color, "#2a1b4f")
        self.assertEqual(self.settings.accent_color, "#f09c72")
        self.assertEqual(self.settings.heading_font_family, "Playfair Display")
        self.assertEqual(self.settings.menu_font_family, "Montserrat")
        self.assertContains(response, "design system is now live across the system")

        public_response = self.client.get(reverse("studio:home"))
        self.assertContains(public_response, "--primary-color: #3366cc;")
        self.assertContains(public_response, "--secondary-color: #2a1b4f;")
        self.assertContains(public_response, "--accent-color: #f09c72;")

    def test_settings_page_can_reset_theme_to_defaults(self):
        self.client.force_login(self.user)
        defaults = theme_defaults()

        response = self.client.post(
            reverse("studio:settings"),
            {"action": "reset_theme"},
            follow=True,
        )

        self.assertRedirects(response, reverse("studio:settings"))
        self.settings.refresh_from_db()
        self.assertEqual(self.settings.primary_color, defaults["primary_color"])
        self.assertEqual(self.settings.secondary_color, defaults["secondary_color"])
        self.assertEqual(self.settings.heading_font_family, defaults["heading_font_family"])
        self.assertContains(response, "Theme reset to the default design system")

    def test_settings_page_can_save_and_load_theme_preset(self):
        self.client.force_login(self.user)

        save_response = self.client.post(
            reverse("studio:settings"),
            {
                "action": "save_theme_preset",
                "preset-name": "Sunset Editorial",
                "preset-description": "Warm palette for premium wedding pages.",
            },
            follow=True,
        )

        self.assertRedirects(save_response, reverse("studio:settings"))
        preset = ThemePreset.objects.get(name="Sunset Editorial")
        self.assertEqual(preset.theme_data["primary_color"], self.settings.primary_color)

        load_response = self.client.post(
            reverse("studio:settings"),
            {"action": "load_theme", "preset_id": preset.id},
            follow=True,
        )

        self.assertRedirects(load_response, reverse("studio:settings"))
        self.assertContains(load_response, "Sunset Editorial")
        self.assertContains(load_response, "live global theme across the system")

    def test_theme_preset_can_capture_live_preview_without_saving_global_settings(self):
        self.client.force_login(self.user)
        preview_theme = serialize_theme_settings(self.settings) | {
            "primary_color": "#2756ba",
            "accent_color": "#efb17d",
            "button_font_family": "Montserrat",
        }

        response = self.client.post(
            reverse("studio:settings"),
            {
                "action": "save_theme_preset",
                "preset-name": "Preview Draft",
                "preset-description": "Saved directly from the live preview.",
                "preset-theme_snapshot": json.dumps(preview_theme),
            },
            follow=True,
        )

        self.assertRedirects(response, reverse("studio:settings"))
        preset = ThemePreset.objects.get(name="Preview Draft")
        self.assertEqual(preset.theme_data["primary_color"], "#2756ba")
        self.assertEqual(preset.theme_data["accent_color"], "#efb17d")
        self.assertEqual(preset.theme_data["button_font_family"], "Montserrat")

        self.settings.refresh_from_db()
        self.assertEqual(self.settings.primary_color, "#b65a7a")

    def test_settings_page_can_export_and_import_theme_json(self):
        self.client.force_login(self.user)

        export_response = self.client.post(reverse("studio:settings"), {"action": "export_theme"})

        self.assertEqual(export_response.status_code, 200)
        self.assertEqual(export_response["Content-Type"], "application/json")
        export_payload = json.loads(export_response.content.decode("utf-8"))
        self.assertEqual(export_payload["primary_color"], self.settings.primary_color)

        import_payload = export_payload | {
            "primary_color": "#2457a6",
            "footer_color": "#161118",
            "button_font_family": "Montserrat",
        }
        import_response = self.client.post(
            reverse("studio:settings"),
            {
                "action": "import_theme",
                "import-theme_json": json.dumps(import_payload),
            },
            follow=True,
        )

        self.assertRedirects(import_response, reverse("studio:settings"))
        self.settings.refresh_from_db()
        self.assertEqual(self.settings.primary_color, "#2457a6")
        self.assertEqual(self.settings.footer_color, "#161118")
        self.assertEqual(self.settings.button_font_family, "Montserrat")
