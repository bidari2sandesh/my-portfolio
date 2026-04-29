from django.contrib.auth.models import AbstractUser
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.urls import NoReverseMatch, reverse
from django.utils import timezone
from django.utils.text import slugify

from core.media import resolve_local_media_name


MODULE_CHOICES = [
    ("dashboard", "Dashboard"),
    ("bookings", "Bookings"),
    ("inquiries", "Inquiries"),
    ("gallery", "Gallery"),
    ("videos", "Videos"),
    ("services", "Services"),
    ("packages", "Packages"),
    ("testimonials", "Testimonials"),
    ("content", "Content"),
    ("media", "Media"),
    ("staff", "Staff"),
    ("roles", "Roles & Permissions"),
    ("payments", "Payments"),
    ("face_delivery", "AI Photo Delivery"),
    ("settings", "Settings"),
    ("website_builder", "Website Builder"),
]

CMS_STATUS = [
    ("draft", "Draft"),
    ("preview", "Preview"),
    ("published", "Published"),
    ("unpublished", "Unpublished"),
    ("scheduled", "Scheduled"),
]

PAGE_TYPES = [
    ("system", "System Page"),
    ("custom", "Custom Page"),
    ("global", "Global Section Container"),
]

SECTION_TYPES = [
    ("hero", "Hero Banner"),
    ("rich_text", "Rich Text"),
    ("feature_grid", "Feature Grid"),
    ("gallery_grid", "Gallery Grid"),
    ("services_grid", "Services Grid"),
    ("packages_grid", "Packages Grid"),
    ("videos_grid", "Videos Grid"),
    ("testimonials_grid", "Testimonials Grid"),
    ("team_grid", "Team Grid"),
    ("cta", "Call To Action"),
    ("contact_panel", "Contact Panel"),
    ("booking_form", "Booking Form"),
    ("inquiry_form", "Inquiry Form"),
    ("custom_html", "Custom HTML"),
]

MENU_LOCATIONS = [
    ("header", "Header Menu"),
    ("footer", "Footer Menu"),
    ("utility", "Utility Menu"),
    ("dashboard", "Dashboard Menu"),
]

REVISION_TARGETS = [
    ("page", "Page"),
    ("menu", "Menu"),
    ("settings", "Settings"),
]

BOOKING_STATUS = [
    ("new", "New"),
    ("contacted", "Contacted"),
    ("confirmed", "Confirmed"),
    ("completed", "Completed"),
    ("cancelled", "Cancelled"),
]

INQUIRY_STATUS = [
    ("unread", "Unread"),
    ("read", "Read"),
    ("replied", "Replied"),
]

EVENT_TYPES = [
    ("wedding", "Wedding"),
    ("pre-wedding", "Pre-Wedding"),
    ("reception", "Reception"),
    ("engagement", "Engagement"),
    ("event", "Event"),
]

GALLERY_CATEGORIES = [
    ("wedding", "Wedding"),
    ("pre-wedding", "Pre-Wedding"),
    ("reception", "Reception"),
    ("engagement", "Engagement"),
    ("event", "Event"),
    ("cinematic-film", "Cinematic Film"),
]

USER_STATUS = [
    ("active", "Active"),
    ("inactive", "Inactive"),
]

ACCOUNT_TYPES = [
    ("admin", "Admin"),
    ("staff", "Staff"),
    ("client", "Client"),
]

NOTIFICATION_TYPES = [
    ("general", "General"),
    ("booking", "Booking"),
    ("payment", "Payment"),
    ("gallery", "Gallery"),
    ("delivery", "AI Delivery"),
    ("inquiry", "Inquiry"),
]

VIDEO_PLATFORMS = [
    ("youtube", "YouTube"),
    ("vimeo", "Vimeo"),
    ("direct", "Direct Link"),
]

WATERMARK_POSITION_CHOICES = [
    ("bottom_right", "Bottom Right"),
    ("bottom_left", "Bottom Left"),
    ("top_right", "Top Right"),
    ("top_left", "Top Left"),
    ("center", "Center"),
]


class TimeStampedModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class Role(TimeStampedModel):
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=120, unique=True, blank=True)
    description = models.TextField(blank=True)
    permissions = models.JSONField(default=list, blank=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def can_access(self, module, write=False):
        if self.slug == "super-admin":
            return True
        read_key = f"{module}:read"
        write_key = f"{module}:write"
        if write:
            return write_key in self.permissions
        return read_key in self.permissions or write_key in self.permissions


class User(AbstractUser):
    full_name = models.CharField(max_length=150, blank=True)
    email = models.EmailField(unique=True)
    role = models.ForeignKey(Role, on_delete=models.SET_NULL, null=True, blank=True, related_name="users")
    profile_photo = models.URLField(blank=True)
    profile_image = models.ImageField(upload_to="profiles/", blank=True, null=True)
    phone = models.CharField(max_length=30, blank=True)
    account_type = models.CharField(max_length=20, choices=ACCOUNT_TYPES, default="staff", db_index=True)
    booking_reference = models.CharField(max_length=80, blank=True)
    status = models.CharField(max_length=20, choices=USER_STATUS, default="active")

    REQUIRED_FIELDS = ["email"]

    def __str__(self):
        return self.username

    def save(self, *args, **kwargs):
        if self.account_type == "client":
            self.is_staff = False
            self.is_superuser = False
            self.role = None
        elif self.is_superuser or self.account_type == "admin":
            self.account_type = "admin"
            self.is_staff = True
        else:
            self.account_type = "staff"
            self.is_staff = True
        super().save(*args, **kwargs)

    @property
    def display_name(self):
        return self.full_name or self.get_full_name() or self.username

    @property
    def profile_photo_display_url(self):
        if self.pk and (self.profile_image or resolve_local_media_name(self.profile_photo)):
            return reverse("studio:user_profile_image", args=[self.pk])
        if self.profile_image:
            return self.profile_image.url
        return self.profile_photo

    @property
    def is_client_account(self):
        return self.account_type == "client"

    @property
    def is_staff_account(self):
        return self.account_type in {"staff", "admin"}

    @property
    def is_admin_account(self):
        return self.account_type == "admin" or self.is_superuser


class NotificationTypeSetting(models.Model):
    type_key = models.CharField(max_length=20, choices=NOTIFICATION_TYPES, unique=True)
    is_enabled = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["type_key"]
        verbose_name = "Notification type setting"
        verbose_name_plural = "Notification type settings"

    def __str__(self):
        return f"{self.get_type_key_display()} ({'enabled' if self.is_enabled else 'disabled'})"


class DashboardNotification(TimeStampedModel):
    notification_type = models.CharField(max_length=20, choices=NOTIFICATION_TYPES, default="general", db_index=True)
    title = models.CharField(max_length=160)
    message = models.TextField()
    target_url = models.CharField(max_length=255, blank=True)
    is_active = models.BooleanField(default=True)
    published_at = models.DateTimeField(default=timezone.now, db_index=True)
    expires_at = models.DateTimeField(blank=True, null=True)
    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_dashboard_notifications",
    )

    class Meta:
        ordering = ["-published_at", "-created_at"]
        verbose_name = "Dashboard notification"
        verbose_name_plural = "Dashboard notifications"

    def __str__(self):
        return self.title

    @property
    def is_live(self):
        now = timezone.now()
        return self.is_active and (self.expires_at is None or self.expires_at > now)


class NotificationReadState(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="notification_read_states")
    notification_key = models.CharField(max_length=120)
    read_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-read_at"]
        constraints = [
            models.UniqueConstraint(fields=["user", "notification_key"], name="unique_notification_read_state"),
        ]
        indexes = [
            models.Index(fields=["user", "notification_key"]),
        ]

    def __str__(self):
        return f"{self.user} · {self.notification_key}"


class Booking(TimeStampedModel):
    client_name = models.CharField(max_length=150)
    email = models.EmailField()
    phone = models.CharField(max_length=40)
    event_type = models.CharField(max_length=50, choices=EVENT_TYPES)
    event_date = models.DateField()
    location = models.CharField(max_length=255)
    message = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=BOOKING_STATUS, default="new")
    assigned_staff = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_bookings",
    )

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.client_name} - {self.get_event_type_display()}"


class Inquiry(TimeStampedModel):
    name = models.CharField(max_length=150)
    email = models.EmailField()
    phone = models.CharField(max_length=40, blank=True)
    inquiry_type = models.CharField(max_length=50, choices=EVENT_TYPES, default="event")
    message = models.TextField()
    status = models.CharField(max_length=20, choices=INQUIRY_STATUS, default="unread")

    class Meta:
        verbose_name_plural = "Inquiries"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.name} ({self.get_status_display()})"


class GalleryItem(TimeStampedModel):
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    category = models.CharField(max_length=50, choices=GALLERY_CATEGORIES)
    event = models.ForeignKey(
        "Booking",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="gallery_items",
    )
    project_date = models.DateField(null=True, blank=True)
    image = models.ImageField(upload_to="gallery/", null=True, blank=True)
    image_url = models.URLField(blank=True)
    video_url = models.URLField(blank=True)
    is_featured = models.BooleanField(default=True)
    is_visible = models.BooleanField(default=True)
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "-created_at"]

    def __str__(self):
        return self.title

    @property
    def media_link(self):
        first_asset = self.assets.filter(is_visible=True).order_by("sort_order", "created_at").first()
        if first_asset and first_asset.preview_url:
            return first_asset.preview_url
        if self.pk and (self.image or self.image_url):
            return reverse("studio:gallery_item_image", args=[self.pk])
        if self.image:
            return self.image.url
        return self.image_url

    @property
    def asset_count(self):
        count = self.assets.filter(is_visible=True).count()
        if count:
            return count
        return 1 if self.media_link else 0


class GalleryAsset(TimeStampedModel):
    gallery_item = models.ForeignKey(
        GalleryItem,
        on_delete=models.CASCADE,
        related_name="assets",
    )
    title = models.CharField(max_length=200, blank=True)
    caption = models.CharField(max_length=255, blank=True)
    image = models.ImageField(upload_to="gallery/assets/", null=True, blank=True)
    image_url = models.URLField(blank=True)
    video_url = models.URLField(blank=True)
    thumbnail = models.ImageField(upload_to="gallery/assets/thumbs/", null=True, blank=True)
    is_visible = models.BooleanField(default=True)
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "created_at"]

    def __str__(self):
        return self.title or self.caption or f"{self.gallery_item.title} asset"

    @property
    def is_video(self):
        return bool(self.video_url)

    @property
    def source_url(self):
        if self.is_video:
            return self.video_url
        if self.pk and (self.image or self.image_url):
            return reverse("studio:gallery_asset_source", args=[self.pk])
        if self.image:
            return self.image.url
        return self.image_url

    @property
    def preview_url(self):
        if self.pk and (self.thumbnail or self.image or self.image_url):
            return reverse("studio:gallery_asset_preview", args=[self.pk])
        if self.thumbnail:
            return self.thumbnail.url
        if self.image:
            return self.image.url
        if self.gallery_item and self.gallery_item.pk and (self.gallery_item.image or self.gallery_item.image_url):
            return reverse("studio:gallery_item_image", args=[self.gallery_item.pk])
        return self.gallery_item.image_url

    def delete(self, *args, **kwargs):
        image_storage = self.image.storage if self.image else None
        image_name = self.image.name if self.image else None
        thumb_storage = self.thumbnail.storage if self.thumbnail else None
        thumb_name = self.thumbnail.name if self.thumbnail else None
        super().delete(*args, **kwargs)
        if image_storage and image_name and image_storage.exists(image_name):
            image_storage.delete(image_name)
        if thumb_storage and thumb_name and thumb_storage.exists(thumb_name):
            thumb_storage.delete(thumb_name)


class VideoItem(TimeStampedModel):
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    event = models.ForeignKey(
        "Booking",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="video_items",
    )
    platform = models.CharField(max_length=20, choices=VIDEO_PLATFORMS, default="youtube")
    video_url = models.URLField(blank=True)
    video_file = models.FileField(upload_to="videos/files/", null=True, blank=True)
    thumbnail = models.ImageField(upload_to="videos/", null=True, blank=True)
    thumbnail_url = models.URLField(blank=True)
    is_featured = models.BooleanField(default=True)
    is_visible = models.BooleanField(default=True)
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "-created_at"]

    def __str__(self):
        return self.title

    @property
    def thumbnail_link(self):
        if self.pk and (self.thumbnail or self.thumbnail_url):
            return reverse("studio:video_thumbnail", args=[self.pk])
        if self.thumbnail:
            return self.thumbnail.url
        return self.thumbnail_url

    @property
    def media_link(self):
        if self.video_file and self.pk:
            return reverse("studio:video_file", args=[self.pk])
        return self.video_file.url if self.video_file else self.video_url


class Service(TimeStampedModel):
    icon = models.CharField(max_length=50, default="fa-camera")
    title = models.CharField(max_length=200)
    description = models.TextField()
    is_enabled = models.BooleanField(default=True)
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "title"]

    def __str__(self):
        return self.title


class Package(TimeStampedModel):
    name = models.CharField(max_length=200)
    price = models.CharField(max_length=120)
    features = models.TextField(help_text="One feature per line")
    is_featured = models.BooleanField(default=False)
    is_visible = models.BooleanField(default=True)
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "name"]

    def __str__(self):
        return self.name

    @property
    def feature_list(self):
        return [line.strip() for line in self.features.splitlines() if line.strip()]


class Testimonial(TimeStampedModel):
    client_name = models.CharField(max_length=150)
    event_type = models.CharField(max_length=50, choices=EVENT_TYPES)
    rating = models.PositiveSmallIntegerField(default=5)
    feedback = models.TextField()
    is_visible = models.BooleanField(default=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.client_name} ({self.rating}/5)"


class WebsiteSetting(TimeStampedModel):
    website_name = models.CharField(max_length=150, default="Zyapu Grapy")
    hero_title = models.CharField(
        max_length=255,
        default="Capturing Love, Emotion, and Every Beautiful Moment",
    )
    hero_subtitle = models.TextField(
        default="Luxury wedding photography, cinematic videography, and editorial storytelling for timeless celebrations.",
    )
    about_text = models.TextField(blank=True)
    services_text = models.TextField(blank=True)
    package_text = models.TextField(blank=True)
    footer_text = models.CharField(max_length=255, blank=True)
    logo = models.ImageField(upload_to="branding/", null=True, blank=True)
    logo_url = models.URLField(blank=True)
    favicon = models.ImageField(upload_to="branding/", null=True, blank=True)
    header_phone_icon = models.ImageField(
        upload_to="branding/header/",
        null=True,
        blank=True,
        help_text="Optional call icon for the public header. Use a square transparent PNG or WebP for best results.",
    )
    header_email_icon = models.ImageField(
        upload_to="branding/header/",
        null=True,
        blank=True,
        help_text="Optional email icon for the public header. Use a square transparent PNG or WebP for best results.",
    )
    header_dashboard_icon = models.ImageField(
        upload_to="branding/header/",
        null=True,
        blank=True,
        help_text="Optional dashboard icon shown beside the dashboard action in the public header.",
    )
    header_logout_icon = models.ImageField(
        upload_to="branding/header/",
        null=True,
        blank=True,
        help_text="Optional logout or login icon shown beside the auth action in the public header.",
    )
    header_theme_light_icon = models.ImageField(
        upload_to="branding/header/",
        null=True,
        blank=True,
        help_text="Optional icon displayed by the theme toggle while the site is in light mode.",
    )
    header_theme_dark_icon = models.ImageField(
        upload_to="branding/header/",
        null=True,
        blank=True,
        help_text="Optional icon displayed by the theme toggle while the site is in dark mode.",
    )
    enable_photo_watermark = models.BooleanField(
        default=False,
        help_text="Automatically add a watermark to uploaded gallery, video thumbnail, and delivery photos.",
    )
    show_copyright_text = models.BooleanField(
        default=True,
        help_text="Show copyright text along with the watermark logo.",
    )
    watermark_text = models.CharField(
        max_length=255,
        blank=True,
        help_text="Optional custom copyright text. Leave blank to use the website name automatically.",
    )
    watermark_logo = models.ImageField(
        upload_to="branding/",
        null=True,
        blank=True,
        help_text="Optional copyright logo. If empty, the main site logo is used.",
    )
    watermark_position = models.CharField(
        max_length=20,
        choices=WATERMARK_POSITION_CHOICES,
        default="bottom_right",
        help_text="Choose where the watermark sits inside the image.",
    )
    watermark_opacity = models.PositiveSmallIntegerField(
        default=36,
        validators=[MinValueValidator(10), MaxValueValidator(100)],
        help_text="Watermark opacity as a percentage.",
    )
    primary_color = models.CharField(max_length=20, default="#0b1a3a")
    secondary_color = models.CharField(max_length=20, default="#1c1518")
    accent_color = models.CharField(max_length=20, default="#d4af37")
    background_color = models.CharField(max_length=20, default="#fdf6f0")
    surface_color = models.CharField(max_length=20, default="#ffffff")
    border_color = models.CharField(max_length=20, default="#e8d9c8")
    text_primary_color = models.CharField(max_length=20, default="#2b1d23")
    text_secondary_color = models.CharField(max_length=20, default="#7a626c")
    success_color = models.CharField(max_length=20, default="#2f9e6f")
    warning_color = models.CharField(max_length=20, default="#c48a2a")
    danger_color = models.CharField(max_length=20, default="#c94f5c")
    info_color = models.CharField(max_length=20, default="#4c7ec0")
    link_color = models.CharField(max_length=20, default="#c06a8a")
    hover_color = models.CharField(max_length=20, default="#d48aa5")
    sidebar_color = models.CharField(max_length=20, default="#fdf7f3")
    navbar_color = models.CharField(max_length=20, default="#fffaf6")
    footer_color = models.CharField(max_length=20, default="#1a1116")
    button_color = models.CharField(max_length=20, default="#d4af37")
    button_text_color = models.CharField(max_length=20, default="#ffffff")
    input_background_color = models.CharField(max_length=20, default="#ffffff")
    input_border_color = models.CharField(max_length=20, default="#e3d2c9")
    input_focus_color = models.CharField(max_length=20, default="#d4af37")
    body_font_family = models.CharField(max_length=80, default="Manrope")
    heading_font_family = models.CharField(max_length=80, default="Cormorant Garamond")
    button_font_family = models.CharField(max_length=80, default="Manrope")
    menu_font_family = models.CharField(max_length=80, default="DM Sans")
    form_font_family = models.CharField(max_length=80, default="Manrope")
    base_font_size = models.PositiveSmallIntegerField(default=16)
    container_width = models.PositiveIntegerField(default=1280)
    section_spacing = models.PositiveSmallIntegerField(default=72)
    button_radius = models.PositiveSmallIntegerField(default=12)
    heading_size_scale = models.DecimalField(max_digits=4, decimal_places=2, default=1.00)
    line_height = models.DecimalField(max_digits=4, decimal_places=2, default=1.65)
    heading_font_weight = models.PositiveSmallIntegerField(default=700)
    body_font_weight = models.PositiveSmallIntegerField(default=500)
    global_custom_css = models.TextField(blank=True)
    global_custom_js = models.TextField(blank=True)
    contact_email = models.EmailField(blank=True)
    contact_phone = models.CharField(max_length=40, blank=True)
    contact_address = models.CharField(max_length=255, blank=True)
    booking_button_link = models.CharField(max_length=200, default="/contact/")
    header_menu = models.ForeignKey(
        "NavigationMenu",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="header_settings",
    )
    footer_menu = models.ForeignKey(
        "NavigationMenu",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="footer_settings",
    )
    utility_menu = models.ForeignKey(
        "NavigationMenu",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="utility_settings",
    )
    seo_meta_title = models.CharField(max_length=200, blank=True)
    seo_meta_description = models.TextField(blank=True)

    def __str__(self):
        return "Website Settings"

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        from .watermark import clear_website_settings_cache

        clear_website_settings_cache()

    def _secure_asset_url(self, asset_key, file_field=None, raw_url=""):
        if self.pk and (file_field or resolve_local_media_name(raw_url)):
            return reverse("studio:site_asset", args=[asset_key])
        if file_field:
            return file_field.url
        return raw_url

    @property
    def logo_display_url(self):
        return self._secure_asset_url("logo", self.logo, self.logo_url)

    @property
    def favicon_display_url(self):
        fallback_url = self.logo_url if not self.favicon else ""
        if self.pk and (self.favicon or self.logo or resolve_local_media_name(fallback_url)):
            return reverse("studio:site_asset", args=["favicon"])
        if self.favicon:
            return self.favicon.url
        if self.logo:
            return self.logo.url
        return fallback_url

    @property
    def resolved_booking_button_link(self):
        value = (self.booking_button_link or "").strip()
        if not value or value == "/contact/":
            return "/booking/"
        return value


class ContactDetail(TimeStampedModel):
    title = models.CharField(max_length=120, default="Studio Contact")
    email = models.EmailField()
    phone = models.CharField(max_length=30)
    address = models.CharField(max_length=255)
    whatsapp_link = models.URLField(blank=True)

    def __str__(self):
        return self.title


class ThemePreset(TimeStampedModel):
    name = models.CharField(max_length=120, unique=True)
    slug = models.SlugField(max_length=140, unique=True, blank=True)
    description = models.CharField(max_length=255, blank=True)
    theme_data = models.JSONField(default=dict, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        base_slug = slugify(self.name) or "theme"
        slug = base_slug
        suffix = 2
        while ThemePreset.objects.exclude(pk=self.pk).filter(slug=slug).exists():
            slug = f"{base_slug}-{suffix}"
            suffix += 1
        self.slug = slug
        super().save(*args, **kwargs)


class SocialLink(TimeStampedModel):
    platform = models.CharField(max_length=60)
    url = models.URLField()
    icon_class = models.CharField(max_length=60, default="fa-brands fa-instagram")
    is_visible = models.BooleanField(default=True)
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "platform"]

    def __str__(self):
        return self.platform


class SiteContentBlock(TimeStampedModel):
    section = models.CharField(max_length=80)
    title = models.CharField(max_length=200)
    body = models.TextField(blank=True)
    is_visible = models.BooleanField(default=True)
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["section", "sort_order", "title"]

    def __str__(self):
        return f"{self.section}: {self.title}"


class MediaFile(TimeStampedModel):
    title = models.CharField(max_length=200)
    file = models.ImageField(upload_to="media-library/", null=True, blank=True)
    external_url = models.URLField(blank=True)
    media_type = models.CharField(max_length=50, default="image")
    alt_text = models.CharField(max_length=200, blank=True)
    is_visible = models.BooleanField(default=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title


class WebsitePage(TimeStampedModel):
    page_type = models.CharField(max_length=20, choices=PAGE_TYPES, default="system")
    system_key = models.CharField(max_length=50, unique=True, null=True, blank=True)
    name = models.CharField(max_length=150)
    title = models.CharField(max_length=200)
    slug = models.SlugField(max_length=160, unique=True)
    banner_title = models.CharField(max_length=255, blank=True)
    banner_subtitle = models.TextField(blank=True)
    banner_image = models.ImageField(upload_to="cms/pages/", null=True, blank=True)
    banner_image_url = models.URLField(blank=True)
    seo_title = models.CharField(max_length=200, blank=True)
    seo_description = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=CMS_STATUS, default="draft", db_index=True)
    scheduled_for = models.DateTimeField(null=True, blank=True)
    published_at = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    show_banner = models.BooleanField(default=True)
    show_in_header = models.BooleanField(default=False)
    show_in_footer = models.BooleanField(default=False)
    custom_css = models.TextField(blank=True)
    custom_js = models.TextField(blank=True)
    notes = models.TextField(blank=True)
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["page_type", "sort_order", "title"]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if self.system_key == "":
            self.system_key = None
        if not self.slug:
            self.slug = slugify(self.name)
        if self.status == "published" and not self.published_at:
            self.published_at = timezone.now()
        if self.status != "published" and self.status != "scheduled":
            self.published_at = None
        super().save(*args, **kwargs)

    @property
    def resolved_banner_title(self):
        return self.banner_title or self.title

    @property
    def resolved_banner_subtitle(self):
        return self.banner_subtitle or self.seo_description

    @property
    def banner_media(self):
        if self.pk and (self.banner_image or self.banner_image_url):
            return reverse("studio:page_banner_image", args=[self.pk])
        if self.banner_image:
            return self.banner_image.url
        return self.banner_image_url

    @property
    def meta_title(self):
        return self.seo_title or self.title

    def is_live(self, at_time=None):
        at_time = at_time or timezone.now()
        if not self.is_active:
            return False
        if self.status == "published":
            return True
        if self.status == "scheduled" and self.scheduled_for:
            return self.scheduled_for <= at_time
        return False

    def get_absolute_url(self):
        system_routes = {
            "home": "studio:home",
            "about": "studio:about",
            "services": "studio:services",
            "portfolio": "studio:portfolio",
            "films": "studio:films",
            "packages": "studio:packages",
            "testimonials": "studio:testimonials",
            "contact": "studio:contact",
        }
        if self.system_key in system_routes:
            return reverse(system_routes[self.system_key])
        return reverse("studio:dynamic_page", args=[self.slug])


class WebsiteSection(TimeStampedModel):
    page = models.ForeignKey(WebsitePage, on_delete=models.CASCADE, related_name="sections")
    name = models.CharField(max_length=150)
    section_type = models.CharField(max_length=40, choices=SECTION_TYPES, default="rich_text")
    eyebrow = models.CharField(max_length=120, blank=True)
    heading = models.CharField(max_length=255, blank=True)
    subheading = models.TextField(blank=True)
    body = models.TextField(blank=True)
    button_label = models.CharField(max_length=80, blank=True)
    button_url = models.CharField(max_length=255, blank=True)
    secondary_button_label = models.CharField(max_length=80, blank=True)
    secondary_button_url = models.CharField(max_length=255, blank=True)
    icon = models.CharField(max_length=80, blank=True)
    media = models.ImageField(upload_to="cms/sections/", null=True, blank=True)
    media_url = models.URLField(blank=True)
    video_url = models.URLField(blank=True)
    background_color = models.CharField(max_length=20, blank=True)
    text_color = models.CharField(max_length=20, blank=True)
    settings_json = models.JSONField(default=dict, blank=True)
    content_json = models.JSONField(default=dict, blank=True)
    status = models.CharField(max_length=20, choices=CMS_STATUS, default="draft", db_index=True)
    scheduled_for = models.DateTimeField(null=True, blank=True)
    published_at = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "created_at"]

    def __str__(self):
        return f"{self.page.name}: {self.name}"

    def save(self, *args, **kwargs):
        if self.status == "published" and not self.published_at:
            self.published_at = timezone.now()
        if self.status not in {"published", "scheduled"}:
            self.published_at = None
        super().save(*args, **kwargs)

    @property
    def media_link(self):
        if self.pk and (self.media or self.media_url):
            return reverse("studio:section_media_image", args=[self.pk])
        if self.media:
            return self.media.url
        return self.media_url

    def is_live(self, at_time=None):
        at_time = at_time or timezone.now()
        if not self.is_active:
            return False
        if self.status == "published":
            return True
        if self.status == "scheduled" and self.scheduled_for:
            return self.scheduled_for <= at_time
        return False


class NavigationMenu(TimeStampedModel):
    name = models.CharField(max_length=120)
    slug = models.SlugField(max_length=140, unique=True, blank=True)
    location = models.CharField(max_length=20, choices=MENU_LOCATIONS, default="header")
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["location", "name"]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)


class NavigationItem(TimeStampedModel):
    menu = models.ForeignKey(NavigationMenu, on_delete=models.CASCADE, related_name="items")
    parent = models.ForeignKey(
        "self",
        on_delete=models.CASCADE,
        related_name="children",
        null=True,
        blank=True,
    )
    page = models.ForeignKey(WebsitePage, on_delete=models.SET_NULL, null=True, blank=True, related_name="menu_items")
    label = models.CharField(max_length=120)
    url = models.CharField(max_length=255, blank=True)
    named_url = models.CharField(max_length=120, blank=True)
    icon = models.CharField(max_length=80, blank=True)
    sort_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    open_in_new_tab = models.BooleanField(default=False)

    class Meta:
        ordering = ["sort_order", "label"]

    def __str__(self):
        return f"{self.menu.name}: {self.label}"

    @property
    def resolved_url(self):
        if self.page:
            try:
                return self.page.get_absolute_url()
            except Exception:
                pass
        if self.named_url:
            try:
                return reverse(self.named_url)
            except NoReverseMatch:
                return self.url or "#"
        return self.url or "#"


class CMSRevision(TimeStampedModel):
    target_type = models.CharField(max_length=20, choices=REVISION_TARGETS)
    page = models.ForeignKey(WebsitePage, on_delete=models.CASCADE, null=True, blank=True, related_name="revisions")
    menu = models.ForeignKey(NavigationMenu, on_delete=models.CASCADE, null=True, blank=True, related_name="revisions")
    settings = models.ForeignKey(
        WebsiteSetting,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="revisions",
    )
    label = models.CharField(max_length=160, blank=True)
    snapshot = models.JSONField(default=dict)
    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="cms_revisions",
    )

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.label or f"{self.get_target_type_display()} revision"
