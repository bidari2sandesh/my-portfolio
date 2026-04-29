import json
from io import BytesIO
from uuid import uuid4

from django import forms
from django.contrib.auth import authenticate
from django.contrib.auth.forms import AuthenticationForm, PasswordChangeForm, UserCreationForm
from django.core.files.base import ContentFile
from django.forms import inlineformset_factory
from django.utils import timezone
from django.utils.text import slugify
from django.utils.translation import gettext_lazy as _
from PIL import Image, ImageOps

from core.forms import apply_form_control_styles

from .auth_utils import DEFAULT_STAFF_ROLE_PERMISSIONS
from .models import (
    Booking,
    ContactDetail,
    GalleryAsset,
    GalleryItem,
    Inquiry,
    MediaFile,
    NavigationItem,
    NavigationMenu,
    Package,
    Role,
    Service,
    SiteContentBlock,
    SocialLink,
    Testimonial,
    User,
    VideoItem,
    WebsitePage,
    WebsiteSection,
    WebsiteSetting,
    MODULE_CHOICES,
)
from .showcase import validate_image_upload, validate_video_upload
from .theme import (
    FONT_CHOICES,
    THEME_COLOR_FIELDS,
    THEME_FONT_FIELDS,
    THEME_NUMERIC_FIELD_RULES,
    normalize_hex_color,
    serialize_theme_settings,
    theme_defaults,
)

PROFILE_IMAGE_OUTPUT_SIZE = 480


class StyledFormMixin:
    def _apply_styles(self):
        apply_form_control_styles(self, select_multiple_size=8)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_styles()


class LoginForm(StyledFormMixin, AuthenticationForm):
    username = forms.CharField(label="Username or Email")
    remember_me = forms.BooleanField(required=False, label="Remember me")

    error_messages = {
        **AuthenticationForm.error_messages,
        "invalid_identifier": _("No account was found with that username or email."),
        "invalid_password": _("The password you entered is incorrect."),
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].widget.attrs.update(
            {
                "placeholder": "Enter your username or email",
                "autocomplete": "username",
                "autofocus": True,
            }
        )
        self.fields["password"].widget.attrs.update(
            {
                "placeholder": "Enter your password",
                "autocomplete": "current-password",
            }
        )
        self.fields["remember_me"].widget.attrs.update({"class": "form-check-input"})

    def _lookup_user(self, identifier):
        identifier = (identifier or "").strip()
        if not identifier:
            return None
        if "@" in identifier:
            return User.objects.filter(email__iexact=identifier).first() or User.objects.filter(
                username__iexact=identifier
            ).first()
        return User.objects.filter(username__iexact=identifier).first()

    def clean(self):
        identifier = self.cleaned_data.get("username", "").strip()
        password = self.cleaned_data.get("password")

        if identifier and password:
            matched_user = self._lookup_user(identifier)
            if not matched_user:
                raise forms.ValidationError(
                    self.error_messages["invalid_identifier"],
                    code="invalid_identifier",
                )

            if not matched_user.check_password(password):
                raise forms.ValidationError(
                    self.error_messages["invalid_password"],
                    code="invalid_password",
                )

            self.confirm_login_allowed(matched_user)
            self.user_cache = authenticate(
                self.request,
                username=matched_user.username,
                password=password,
            )
            if self.user_cache is None:
                raise forms.ValidationError(
                    self.error_messages["invalid_password"],
                    code="invalid_password",
                )

        return self.cleaned_data


class SignupForm(StyledFormMixin, UserCreationForm):
    account_type = forms.ChoiceField(
        label="Role",
        choices=[("client", "Client"), ("staff", "Staff")],
    )

    class Meta:
        model = User
        fields = ["full_name", "username", "email", "account_type"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["full_name"].label = "Name"
        self.fields["full_name"].required = True
        self.fields["full_name"].widget.attrs.update({"placeholder": "Enter your full name"})
        self.fields["username"].widget.attrs.update(
            {
                "placeholder": "Choose a username",
                "autocomplete": "username",
            }
        )
        self.fields["email"].widget.attrs.update(
            {
                "placeholder": "Enter your email address",
                "autocomplete": "email",
            }
        )
        self.fields["password1"].widget.attrs.update(
            {
                "placeholder": "Create a password",
                "autocomplete": "new-password",
            }
        )
        self.fields["password2"].widget.attrs.update(
            {
                "placeholder": "Confirm your password",
                "autocomplete": "new-password",
            }
        )
        self.fields["account_type"].widget.attrs.update({"class": "form-select"})

    def clean_full_name(self):
        return (self.cleaned_data.get("full_name") or "").strip()

    def clean_email(self):
        email = (self.cleaned_data.get("email") or "").strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("An account with this email already exists.")
        return email

    def _default_staff_role(self):
        role, created = Role.objects.get_or_create(
            name="Staff",
            defaults={"permissions": DEFAULT_STAFF_ROLE_PERMISSIONS},
        )
        if created and not role.slug:
            role.slug = slugify(role.name)
            role.save(update_fields=["slug"])
        if not role.permissions:
            role.permissions = DEFAULT_STAFF_ROLE_PERMISSIONS
            role.save(update_fields=["permissions", "updated_at"])
        return role

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data["email"]
        user.full_name = self.cleaned_data["full_name"]
        user.account_type = self.cleaned_data["account_type"]
        user.status = "active"
        user.is_active = True
        if user.account_type == "staff":
            user.role = self._default_staff_role()
        else:
            user.role = None
        if commit:
            user.save()
        return user


class BookingForm(forms.ModelForm, StyledFormMixin):
    class Meta:
        model = Booking
        fields = [
            "client_name",
            "email",
            "phone",
            "event_type",
            "event_date",
            "location",
            "message",
        ]
        widgets = {
            "event_date": forms.DateInput(attrs={"type": "date"}),
            "message": forms.Textarea(attrs={"rows": 4}),
        }


class InquiryForm(forms.ModelForm, StyledFormMixin):
    class Meta:
        model = Inquiry
        fields = ["name", "email", "phone", "inquiry_type", "message"]
        widgets = {"message": forms.Textarea(attrs={"rows": 4})}


class BookingStatusForm(forms.ModelForm, StyledFormMixin):
    class Meta:
        model = Booking
        fields = ["status", "assigned_staff"]


class InquiryStatusForm(forms.ModelForm, StyledFormMixin):
    class Meta:
        model = Inquiry
        fields = ["status"]


class MultipleFileInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class MultipleFileField(forms.FileField):
    widget = MultipleFileInput

    def clean(self, data, initial=None):
        single_file_clean = super().clean
        if not data:
            return []
        if not isinstance(data, (list, tuple)):
            data = [data]
        return [single_file_clean(item, initial) for item in data]


class GalleryForm(forms.ModelForm, StyledFormMixin):
    bulk_images = MultipleFileField(required=False)

    class Meta:
        model = GalleryItem
        fields = [
            "title",
            "description",
            "category",
            "event",
            "project_date",
            "image",
            "image_url",
            "video_url",
            "is_featured",
            "is_visible",
            "sort_order",
        ]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 3}),
            "project_date": forms.DateInput(attrs={"type": "date"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["bulk_images"].widget.attrs.update(
            {
                "accept": ".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp",
                "multiple": True,
            }
        )

    def clean_image(self):
        image = self.cleaned_data.get("image")
        if image:
            validate_image_upload(image)
        return image

    def clean_bulk_images(self):
        bulk_images = self.cleaned_data.get("bulk_images") or []
        for image in bulk_images:
            validate_image_upload(image)
        return bulk_images

    def clean(self):
        cleaned_data = super().clean()
        has_primary_media = bool(
            cleaned_data.get("image")
            or cleaned_data.get("image_url")
            or cleaned_data.get("video_url")
            or cleaned_data.get("bulk_images")
            or self.instance.pk
        )
        if not has_primary_media:
            raise forms.ValidationError("Add at least one image, media URL, or bulk image upload.")
        return cleaned_data


class GalleryAssetForm(forms.ModelForm, StyledFormMixin):
    class Meta:
        model = GalleryAsset
        fields = [
            "title",
            "caption",
            "image",
            "image_url",
            "video_url",
            "thumbnail",
            "sort_order",
            "is_visible",
        ]

    def clean(self):
        cleaned_data = super().clean()
        if not any(cleaned_data.get(field) for field in ["title", "caption", "image", "image_url", "video_url", "thumbnail"]):
            return cleaned_data
        if not any(cleaned_data.get(field) for field in ["image", "image_url", "video_url"]):
            raise forms.ValidationError("Each gallery asset needs an image, external image URL, or video URL.")
        if cleaned_data.get("image"):
            validate_image_upload(cleaned_data["image"])
        if cleaned_data.get("thumbnail"):
            validate_image_upload(cleaned_data["thumbnail"])
        return cleaned_data


GalleryAssetFormSet = inlineformset_factory(
    GalleryItem,
    GalleryAsset,
    form=GalleryAssetForm,
    extra=1,
    can_delete=True,
)


class VideoForm(forms.ModelForm, StyledFormMixin):
    class Meta:
        model = VideoItem
        fields = [
            "title",
            "description",
            "event",
            "platform",
            "video_file",
            "video_url",
            "thumbnail",
            "thumbnail_url",
            "is_featured",
            "is_visible",
            "sort_order",
        ]
        widgets = {"description": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["video_file"].widget.attrs.update({"accept": ".mp4,.mov,.webm,.m4v,video/*"})
        self.fields["thumbnail"].widget.attrs.update({"accept": ".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp"})

    def clean(self):
        cleaned_data = super().clean()
        video_file = cleaned_data.get("video_file")
        video_url = cleaned_data.get("video_url")
        thumbnail = cleaned_data.get("thumbnail")

        if not video_file and not video_url:
            raise forms.ValidationError("Add either a video file or an embedded/direct video URL.")
        if video_file:
            validate_video_upload(video_file)
            cleaned_data["platform"] = "direct"
        if thumbnail:
            validate_image_upload(thumbnail)
        return cleaned_data


class ServiceForm(forms.ModelForm, StyledFormMixin):
    class Meta:
        model = Service
        fields = "__all__"
        widgets = {"description": forms.Textarea(attrs={"rows": 3})}


class PackageForm(forms.ModelForm, StyledFormMixin):
    class Meta:
        model = Package
        fields = "__all__"
        widgets = {"features": forms.Textarea(attrs={"rows": 5})}


class TestimonialForm(forms.ModelForm, StyledFormMixin):
    class Meta:
        model = Testimonial
        fields = "__all__"
        widgets = {"feedback": forms.Textarea(attrs={"rows": 4})}


class ContentBlockForm(forms.ModelForm, StyledFormMixin):
    class Meta:
        model = SiteContentBlock
        fields = "__all__"
        widgets = {"body": forms.Textarea(attrs={"rows": 4})}


class MediaForm(forms.ModelForm, StyledFormMixin):
    class Meta:
        model = MediaFile
        fields = "__all__"


THEME_FIELD_HELP_TEXT = {
    "primary_color": "Main brand color for primary buttons, active navigation, strong highlights, focus states, and headline accents.",
    "secondary_color": "Support brand color for supporting actions, chips, badges, subtle borders, and decorative contrast.",
    "accent_color": "A third accent used for premium decorative notes, chart highlights, and elegant supporting emphasis.",
    "background_color": "Overall page canvas color for public pages, dashboards, and authentication screens.",
    "surface_color": "Card, modal, dropdown, and table surface color layered above the main background.",
    "border_color": "Base border and divider color used across cards, forms, tables, and tabs.",
    "text_primary_color": "Main text color for headings, labels, and high-priority content. Low-contrast choices are auto-balanced.",
    "text_secondary_color": "Secondary text color for subtitles, helper text, metadata, and quieter interface copy.",
    "success_color": "Status color used for success alerts, positive badges, and completion states.",
    "warning_color": "Status color used for warnings, caution states, and review-needed feedback.",
    "danger_color": "Status color used for destructive actions, errors, and overdue indicators.",
    "info_color": "Status color used for informational alerts, neutral notices, and supplemental emphasis.",
    "link_color": "Default link color. Hover and active states are auto-derived for readability.",
    "hover_color": "Shared hover accent used when controls need a lighter or more decorative interactive response.",
    "sidebar_color": "Sidebar background for the admin, staff, and client workspaces.",
    "navbar_color": "Header and navbar background for public pages and shared top navigation.",
    "footer_color": "Footer background color for the public website and supporting content areas.",
    "button_color": "Base button fill color for primary actions and strong calls to action.",
    "button_text_color": "Text color displayed on filled buttons. Low-contrast choices are auto-adjusted.",
    "input_background_color": "Input, textarea, and select background color.",
    "input_border_color": "Default input border color used across forms.",
    "input_focus_color": "Focus ring and active form highlight color.",
    "heading_font_family": "Font used for headings, hero titles, section titles, and card titles.",
    "body_font_family": "Font used for paragraphs, tables, meta text, and most body copy.",
    "button_font_family": "Font applied to buttons, pills, CTA actions, and compact action controls.",
    "menu_font_family": "Font used for navigation, tabs, menu items, and workspace links.",
    "form_font_family": "Font used inside inputs, dropdowns, labels, and form help text.",
    "base_font_size": "Base font size applied across the entire system.",
    "heading_size_scale": "Scales all heading sizes together while keeping responsive clamps intact.",
    "line_height": "Global text line-height for readability across body copy and forms.",
    "heading_font_weight": "Font weight used for headings and section titles.",
    "body_font_weight": "Font weight used for paragraphs, labels, and default text.",
    "container_width": "Maximum width used by the public site container.",
    "section_spacing": "Vertical spacing applied to major public sections.",
    "button_radius": "Corner radius used for buttons and several rounded controls.",
}

THEME_SECTION_DEFINITIONS = [
    {
        "slug": "brand-colors",
        "title": "Brand Colors",
        "description": "Primary visual identity, accent layers, links, and interactive brand tones.",
        "fields": ["primary_color", "secondary_color", "accent_color", "link_color", "hover_color"],
        "kind": "color",
    },
    {
        "slug": "layout-colors",
        "title": "Layout Colors",
        "description": "Page, card, border, navigation, footer, and status colors used across the whole system.",
        "fields": [
            "background_color",
            "surface_color",
            "border_color",
            "sidebar_color",
            "navbar_color",
            "footer_color",
            "success_color",
            "warning_color",
            "danger_color",
            "info_color",
        ],
        "kind": "color",
    },
    {
        "slug": "text-colors",
        "title": "Text Colors",
        "description": "Primary and supporting text colors used across headings, paragraphs, helper text, and labels.",
        "fields": ["text_primary_color", "text_secondary_color"],
        "kind": "color",
    },
    {
        "slug": "button-colors",
        "title": "Button Colors",
        "description": "Main action button colors and the text that sits on top of them.",
        "fields": ["button_color", "button_text_color"],
        "kind": "color",
    },
    {
        "slug": "form-colors",
        "title": "Form Colors",
        "description": "Input surfaces, borders, and focus behavior for forms across dashboards and public pages.",
        "fields": ["input_background_color", "input_border_color", "input_focus_color"],
        "kind": "color",
    },
    {
        "slug": "fonts",
        "title": "Fonts",
        "description": "Separate typography controls for headings, body, buttons, navigation, and forms.",
        "fields": [
            "heading_font_family",
            "body_font_family",
            "button_font_family",
            "menu_font_family",
            "form_font_family",
            "base_font_size",
            "heading_size_scale",
            "line_height",
            "heading_font_weight",
            "body_font_weight",
        ],
        "kind": "mixed",
    },
    {
        "slug": "layout-metrics",
        "title": "Layout Metrics",
        "description": "Responsive sizing controls that shape spacing, radius, and page width from the same settings panel.",
        "fields": ["container_width", "section_spacing", "button_radius"],
        "kind": "mixed",
    },
]


class WebsiteSettingForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = WebsiteSetting
        fields = "__all__"
        widgets = {
            "hero_subtitle": forms.Textarea(attrs={"rows": 3}),
            "about_text": forms.Textarea(attrs={"rows": 4}),
            "services_text": forms.Textarea(attrs={"rows": 3}),
            "package_text": forms.Textarea(attrs={"rows": 3}),
            "global_custom_css": forms.Textarea(attrs={"rows": 5}),
            "global_custom_js": forms.Textarea(attrs={"rows": 5}),
            "seo_meta_description": forms.Textarea(attrs={"rows": 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        default_theme = theme_defaults()
        image_fields = [
            "logo",
            "favicon",
            "header_phone_icon",
            "header_email_icon",
            "header_dashboard_icon",
            "header_logout_icon",
            "header_theme_light_icon",
            "header_theme_dark_icon",
            "watermark_logo",
        ]
        for field_name in image_fields:
            field = self.fields.get(field_name)
            if field:
                field.widget.attrs.update({"accept": "image/png,image/jpeg,image/webp"})

        for field_name in THEME_COLOR_FIELDS:
            field = self.fields.get(field_name)
            if not field:
                continue
            field.help_text = THEME_FIELD_HELP_TEXT.get(field_name, field.help_text)
            field.widget.attrs.update(
                {
                    "type": "color",
                    "value": getattr(self.instance, field_name, "") or default_theme[field_name],
                    "data-theme-field": field_name,
                    "data-theme-color-input": "true",
                    "aria-label": field.label,
                }
            )

        for field_name in THEME_FONT_FIELDS:
            field = self.fields.get(field_name)
            if not field:
                continue
            current_value = getattr(self.instance, field_name, "") or default_theme[field_name]
            choices = list(FONT_CHOICES)
            if current_value and current_value not in dict(choices):
                choices.append((current_value, current_value))
            field.widget = forms.Select(choices=choices)
            field.help_text = THEME_FIELD_HELP_TEXT.get(field_name, field.help_text)
            field.widget.attrs.update(
                {
                    "class": "form-select",
                    "data-theme-field": field_name,
                    "data-theme-font-input": "true",
                    "aria-label": field.label,
                }
            )

        numeric_config = THEME_NUMERIC_FIELD_RULES
        custom_labels = {
            "base_font_size": "Font Size Base",
            "heading_size_scale": "Heading Size Scale",
            "heading_font_weight": "Font Weight for Headings",
            "body_font_weight": "Font Weight for Body Text",
            "menu_font_family": "Menu / Navigation Font Family",
            "form_font_family": "Form Font Family",
        }
        for field_name, attrs in numeric_config.items():
            field = self.fields.get(field_name)
            if not field:
                continue
            field.help_text = THEME_FIELD_HELP_TEXT.get(field_name, field.help_text)
            field.widget.attrs.update(
                {
                    "data-theme-field": field_name,
                    "data-theme-range-input": "true",
                    "aria-label": field.label,
                    **{key: str(value) for key, value in attrs.items()},
                }
            )
        for field_name, label in custom_labels.items():
            if field_name in self.fields:
                self.fields[field_name].label = label

        self.order_fields(
            [
                "website_name",
                "logo",
                "logo_url",
                "favicon",
                "header_phone_icon",
                "header_email_icon",
                "header_dashboard_icon",
                "header_logout_icon",
                "header_theme_light_icon",
                "header_theme_dark_icon",
                "hero_title",
                "hero_subtitle",
                "about_text",
                "services_text",
                "package_text",
                "footer_text",
                "booking_button_link",
                *[field_name for section in THEME_SECTION_DEFINITIONS for field_name in section["fields"]],
                "header_menu",
                "footer_menu",
                "utility_menu",
                "global_custom_css",
                "global_custom_js",
                "contact_email",
                "contact_phone",
                "contact_address",
                "seo_meta_title",
                "seo_meta_description",
                "enable_photo_watermark",
                "show_copyright_text",
                "watermark_text",
                "watermark_logo",
                "watermark_position",
                "watermark_opacity",
            ]
        )

    @property
    def theme_field_names(self):
        return {field_name for section in THEME_SECTION_DEFINITIONS for field_name in section["fields"]}

    @property
    def theme_sections(self):
        sections = []
        for section in THEME_SECTION_DEFINITIONS:
            sections.append(
                {
                    **section,
                    "fields": [self[field_name] for field_name in section["fields"] if field_name in self.fields],
                }
            )
        return sections

    @property
    def non_theme_fields(self):
        return [
            self[field_name]
            for field_name in self.fields
            if field_name not in self.theme_field_names and not self.fields[field_name].widget.is_hidden
        ]

    def clean(self):
        cleaned_data = super().clean()
        defaults = theme_defaults()
        for field_name in THEME_COLOR_FIELDS:
            raw_value = cleaned_data.get(field_name)
            if raw_value in ("", None):
                cleaned_data[field_name] = defaults[field_name]
                continue
            value = normalize_hex_color(raw_value)
            if not value:
                self.add_error(field_name, "Enter a valid hex color.")
                continue
            cleaned_data[field_name] = value

        for field_name in THEME_FONT_FIELDS:
            value = (cleaned_data.get(field_name) or "").strip()
            if not value:
                cleaned_data[field_name] = defaults[field_name]
        for field_name, rules in THEME_NUMERIC_FIELD_RULES.items():
            if field_name not in cleaned_data:
                continue
            value = cleaned_data.get(field_name)
            if value in ("", None):
                cleaned_data[field_name] = defaults[field_name]
                continue
            if float(value) < rules["min"] or float(value) > rules["max"]:
                self.add_error(field_name, f'Use a value between {rules["min"]} and {rules["max"]}.')
        return cleaned_data


class ThemePresetSaveForm(StyledFormMixin, forms.Form):
    name = forms.CharField(max_length=120, label="Theme Name")
    description = forms.CharField(
        max_length=255,
        required=False,
        widget=forms.TextInput(attrs={"placeholder": "Optional note about this preset"}),
    )
    theme_snapshot = forms.CharField(required=False, widget=forms.HiddenInput())

    def clean(self):
        cleaned_data = super().clean()
        raw_snapshot = (self.data.get(self.add_prefix("theme_snapshot")) or "").strip()
        if not raw_snapshot:
            cleaned_data["theme_snapshot"] = None
            return cleaned_data

        try:
            payload = json.loads(raw_snapshot)
        except json.JSONDecodeError as error:
            raise forms.ValidationError(
                f"Couldn't save the live preview state. Refresh and try again ({error.msg})."
            ) from error

        if not isinstance(payload, dict):
            raise forms.ValidationError("The live preview snapshot must be a valid theme object.")

        cleaned_data["theme_snapshot"] = serialize_theme_settings(payload)
        return cleaned_data


class ThemeImportForm(StyledFormMixin, forms.Form):
    theme_json = forms.CharField(
        label="Theme JSON",
        widget=forms.Textarea(
            attrs={
                "rows": 10,
                "placeholder": '{"primary_color": "#0b1a3a", "button_color": "#d4af37", "heading_font_family": "Cormorant Garamond"}',
            }
        ),
    )

    def clean_theme_json(self):
        raw_value = (self.cleaned_data.get("theme_json") or "").strip()
        if not raw_value:
            raise forms.ValidationError("Paste a theme JSON payload to import.")
        try:
            payload = json.loads(raw_value)
        except json.JSONDecodeError as error:
            raise forms.ValidationError(f"Invalid JSON: {error.msg}.") from error
        if not isinstance(payload, dict):
            raise forms.ValidationError("Theme JSON must be an object with key/value pairs.")
        return serialize_theme_settings(payload)


class WebsitePageForm(forms.ModelForm, StyledFormMixin):
    class Meta:
        model = WebsitePage
        fields = [
            "page_type",
            "system_key",
            "name",
            "title",
            "slug",
            "banner_title",
            "banner_subtitle",
            "banner_image",
            "banner_image_url",
            "seo_title",
            "seo_description",
            "status",
            "scheduled_for",
            "is_active",
            "show_banner",
            "show_in_header",
            "show_in_footer",
            "custom_css",
            "custom_js",
            "notes",
            "sort_order",
        ]
        widgets = {
            "banner_subtitle": forms.Textarea(attrs={"rows": 3}),
            "seo_description": forms.Textarea(attrs={"rows": 3}),
            "custom_css": forms.Textarea(attrs={"rows": 5}),
            "custom_js": forms.Textarea(attrs={"rows": 5}),
            "notes": forms.Textarea(attrs={"rows": 3}),
            "scheduled_for": forms.DateTimeInput(attrs={"type": "datetime-local"}),
        }

    def clean(self):
        cleaned_data = super().clean()
        status = cleaned_data.get("status")
        scheduled_for = cleaned_data.get("scheduled_for")
        if status == "scheduled" and not scheduled_for:
            self.add_error("scheduled_for", "Choose when this page should go live.")
        if status == "scheduled" and scheduled_for and scheduled_for <= timezone.now():
            self.add_error("scheduled_for", "Choose a future time for scheduled publishing.")
        return cleaned_data

    def clean_system_key(self):
        value = (self.cleaned_data.get("system_key") or "").strip()
        return value or None

    def clean_slug(self):
        slug = (self.cleaned_data.get("slug") or "").strip()
        if not slug:
            slug = slugify(self.cleaned_data.get("name") or "")
        return slug


class WebsiteSectionForm(forms.ModelForm, StyledFormMixin):
    class Meta:
        model = WebsiteSection
        fields = [
            "name",
            "section_type",
            "eyebrow",
            "heading",
            "subheading",
            "body",
            "button_label",
            "button_url",
            "secondary_button_label",
            "secondary_button_url",
            "icon",
            "media",
            "media_url",
            "video_url",
            "background_color",
            "text_color",
            "settings_json",
            "content_json",
            "status",
            "scheduled_for",
            "is_active",
            "sort_order",
        ]
        widgets = {
            "subheading": forms.Textarea(attrs={"rows": 3}),
            "body": forms.Textarea(attrs={"rows": 4}),
            "settings_json": forms.Textarea(attrs={"rows": 5}),
            "content_json": forms.Textarea(attrs={"rows": 5}),
            "scheduled_for": forms.DateTimeInput(attrs={"type": "datetime-local"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["icon"].widget.attrs.update(
            {"list": "builder-icon-options", "placeholder": "sparkles, camera, gift, heart"}
        )

    def clean(self):
        cleaned_data = super().clean()
        status = cleaned_data.get("status")
        scheduled_for = cleaned_data.get("scheduled_for")
        if status == "scheduled" and not scheduled_for:
            self.add_error("scheduled_for", "Choose when this section should go live.")
        if status == "scheduled" and scheduled_for and scheduled_for <= timezone.now():
            self.add_error("scheduled_for", "Choose a future time for scheduled publishing.")
        return cleaned_data


WebsiteSectionFormSet = inlineformset_factory(
    WebsitePage,
    WebsiteSection,
    form=WebsiteSectionForm,
    extra=1,
    can_delete=True,
)


class NavigationMenuForm(forms.ModelForm, StyledFormMixin):
    class Meta:
        model = NavigationMenu
        fields = ["name", "slug", "location", "description", "is_active"]
        widgets = {"description": forms.Textarea(attrs={"rows": 3})}


class NavigationItemForm(forms.ModelForm, StyledFormMixin):
    class Meta:
        model = NavigationItem
        fields = [
            "parent",
            "page",
            "label",
            "url",
            "named_url",
            "icon",
            "sort_order",
            "is_active",
            "open_in_new_tab",
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["icon"].widget.attrs.update(
            {"list": "builder-icon-options", "placeholder": "home, mail, image, camera"}
        )

    def clean(self):
        cleaned_data = super().clean()
        if cleaned_data.get("is_active") and not any(
            [cleaned_data.get("page"), cleaned_data.get("url"), cleaned_data.get("named_url")]
        ):
            raise forms.ValidationError("Provide a linked page, a named URL, or a direct URL.")
        return cleaned_data


NavigationItemFormSet = inlineformset_factory(
    NavigationMenu,
    NavigationItem,
    form=NavigationItemForm,
    extra=1,
    can_delete=True,
)


class ContactDetailForm(forms.ModelForm, StyledFormMixin):
    class Meta:
        model = ContactDetail
        fields = "__all__"


class SocialLinkForm(forms.ModelForm, StyledFormMixin):
    class Meta:
        model = SocialLink
        fields = "__all__"


class RoleForm(forms.ModelForm, StyledFormMixin):
    permissions = forms.MultipleChoiceField(
        choices=[(f"{module}:read", f"{name} Read") for module, name in MODULE_CHOICES]
        + [(f"{module}:write", f"{name} Write") for module, name in MODULE_CHOICES],
        widget=forms.CheckboxSelectMultiple,
        required=False,
    )

    class Meta:
        model = Role
        fields = ["name", "description", "permissions"]
        widgets = {"description": forms.Textarea(attrs={"rows": 3})}


class StaffCreateForm(StyledFormMixin, UserCreationForm):
    class Meta:
        model = User
        fields = [
            "username",
            "full_name",
            "email",
            "role",
            "profile_photo",
            "phone",
            "status",
            "is_active",
        ]

    def save(self, commit=True):
        user = super().save(commit=False)
        user.account_type = "staff"
        if commit:
            user.save()
        return user


class StaffUpdateForm(forms.ModelForm, StyledFormMixin):
    class Meta:
        model = User
        fields = [
            "username",
            "full_name",
            "email",
            "role",
            "profile_photo",
            "phone",
            "status",
            "is_active",
        ]

    def save(self, commit=True):
        user = super().save(commit=False)
        user.account_type = "staff"
        if commit:
            user.save()
        return user


class ProfileForm(forms.ModelForm, StyledFormMixin):
    profile_crop_x = forms.FloatField(required=False, widget=forms.HiddenInput())
    profile_crop_y = forms.FloatField(required=False, widget=forms.HiddenInput())
    profile_crop_size = forms.FloatField(required=False, widget=forms.HiddenInput())

    class Meta:
        model = User
        fields = ["full_name", "email", "phone", "profile_image"]
        widgets = {
            "profile_image": forms.FileInput(attrs={"accept": "image/*"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["full_name"].widget.attrs.update({"placeholder": "Enter your full name", "autocomplete": "name"})
        self.fields["email"].widget.attrs.update({"placeholder": "Enter your email address", "autocomplete": "email"})
        self.fields["phone"].widget.attrs.update({"placeholder": "Enter your phone number", "autocomplete": "tel"})
        self.fields["profile_image"].label = "Profile photo"
        self.fields["profile_image"].help_text = "Upload a clear JPG, PNG, or WebP image, then drag inside the frame to crop it."
        self.fields["profile_image"].widget.attrs.update({"data-profile-photo-input": "true"})

    def _has_new_profile_upload(self):
        uploaded_image = self.cleaned_data.get("profile_image")
        return bool(uploaded_image and not getattr(uploaded_image, "_committed", False))

    def clean_profile_image(self):
        uploaded_image = self.cleaned_data.get("profile_image")
        if uploaded_image and not getattr(uploaded_image, "_committed", False):
            validate_image_upload(uploaded_image)
        return uploaded_image

    def _crop_payload(self):
        crop_size = self.cleaned_data.get("profile_crop_size")
        if not crop_size:
            return None
        return {
            "x": max(0.0, float(self.cleaned_data.get("profile_crop_x") or 0.0)),
            "y": max(0.0, float(self.cleaned_data.get("profile_crop_y") or 0.0)),
            "size": max(1.0, float(crop_size)),
        }

    def _build_profile_image(self, uploaded_image):
        crop_payload = self._crop_payload()
        if hasattr(uploaded_image, "seek"):
            uploaded_image.seek(0)

        with Image.open(uploaded_image) as source_image:
            source_image = ImageOps.exif_transpose(source_image)
            width, height = source_image.size
            if crop_payload:
                crop_size = min(crop_payload["size"], width, height)
                crop_x = min(crop_payload["x"], max(width - crop_size, 0))
                crop_y = min(crop_payload["y"], max(height - crop_size, 0))
            else:
                crop_size = min(width, height)
                crop_x = max((width - crop_size) / 2, 0)
                crop_y = max((height - crop_size) / 2, 0)

            crop_box = (
                int(round(crop_x)),
                int(round(crop_y)),
                int(round(crop_x + crop_size)),
                int(round(crop_y + crop_size)),
            )
            cropped_image = source_image.crop(crop_box).resize(
                (PROFILE_IMAGE_OUTPUT_SIZE, PROFILE_IMAGE_OUTPUT_SIZE),
                Image.Resampling.LANCZOS,
            )
            has_alpha = "A" in cropped_image.getbands()
            output_format = "PNG" if has_alpha else "JPEG"
            file_extension = "png" if has_alpha else "jpg"
            if output_format == "JPEG" and cropped_image.mode != "RGB":
                cropped_image = cropped_image.convert("RGB")
            elif output_format == "PNG" and cropped_image.mode not in {"RGBA", "RGB"}:
                cropped_image = cropped_image.convert("RGBA")

            buffer = BytesIO()
            save_kwargs = {"format": output_format, "optimize": True}
            if output_format == "JPEG":
                save_kwargs["quality"] = 92
            cropped_image.save(buffer, **save_kwargs)

        buffer.seek(0)
        base_name = slugify(self.cleaned_data.get("full_name") or self.instance.display_name or self.instance.username)
        file_name = f"{base_name or 'profile'}-{uuid4().hex[:12]}.{file_extension}"
        return file_name, ContentFile(buffer.getvalue())

    def save(self, commit=True):
        previous_image_name = getattr(self.instance.profile_image, "name", "")
        has_new_upload = self._has_new_profile_upload()
        uploaded_image = self.cleaned_data.get("profile_image")
        user = super().save(commit=False)

        if has_new_upload and uploaded_image:
            file_name, image_content = self._build_profile_image(uploaded_image)
            user.profile_image.save(file_name, image_content, save=False)

        if commit:
            user.save()
            if has_new_upload and previous_image_name and previous_image_name != user.profile_image.name:
                user.profile_image.storage.delete(previous_image_name)
            if hasattr(self, "save_m2m"):
                self.save_m2m()
        return user


class StyledPasswordChangeForm(StyledFormMixin, PasswordChangeForm):
    pass
