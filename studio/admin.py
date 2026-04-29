from django.contrib import admin
from django.utils.html import format_html

from .models import (
    Booking,
    CMSRevision,
    ContactDetail,
    DashboardNotification,
    GalleryItem,
    Inquiry,
    MediaFile,
    NavigationItem,
    NavigationMenu,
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


@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    list_display = ("username", "email", "account_type", "role", "status", "is_active")
    list_filter = ("account_type", "role", "status", "is_active")
    search_fields = ("username", "email", "full_name", "booking_reference")


@admin.register(Role)
class RoleAdmin(admin.ModelAdmin):
    list_display = ("name", "slug")


@admin.register(NotificationTypeSetting)
class NotificationTypeSettingAdmin(admin.ModelAdmin):
    list_display = ("type_key", "is_enabled", "updated_at")
    list_filter = ("is_enabled", "type_key")
    search_fields = ("type_key",)


@admin.register(DashboardNotification)
class DashboardNotificationAdmin(admin.ModelAdmin):
    list_display = ("title", "notification_type", "is_active", "published_at", "expires_at", "created_by")
    list_filter = ("notification_type", "is_active", "published_at")
    search_fields = ("title", "message", "target_url")
    autocomplete_fields = ("created_by",)
    readonly_fields = ("created_at", "updated_at")
    fieldsets = (
        (
            "Notification",
            {
                "fields": (
                    "notification_type",
                    "title",
                    "message",
                    "target_url",
                    "is_active",
                )
            },
        ),
        (
            "Delivery",
            {
                "fields": (
                    "published_at",
                    "expires_at",
                    "created_by",
                    "created_at",
                    "updated_at",
                )
            },
        ),
    )

    def save_model(self, request, obj, form, change):
        if not obj.created_by_id:
            obj.created_by = request.user
        super().save_model(request, obj, form, change)


@admin.register(NotificationReadState)
class NotificationReadStateAdmin(admin.ModelAdmin):
    list_display = ("user", "notification_key", "read_at")
    list_filter = ("read_at",)
    search_fields = ("user__username", "user__email", "notification_key")
    autocomplete_fields = ("user",)


@admin.register(WebsiteSetting)
class WebsiteSettingAdmin(admin.ModelAdmin):
    list_display = ("website_name", "contact_email", "contact_phone", "updated_at")
    fieldsets = (
        (
            "Brand Identity",
            {
                "fields": (
                    "website_name",
                    "logo",
                    "logo_url",
                    "favicon",
                    "header_asset_preview",
                )
            },
        ),
        (
            "Premium Header Icons",
            {
                "description": (
                    "These optional assets only swap the logo and icon imagery. "
                    "The navigation structure and spacing stay locked in code so the layout remains stable."
                ),
                "fields": (
                    "header_phone_icon",
                    "header_email_icon",
                    "header_dashboard_icon",
                    "header_logout_icon",
                    "header_theme_light_icon",
                    "header_theme_dark_icon",
                ),
            },
        ),
        (
            "Public Website Copy",
            {
                "fields": (
                    "hero_title",
                    "hero_subtitle",
                    "about_text",
                    "services_text",
                    "package_text",
                    "footer_text",
                    "booking_button_link",
                    "seo_meta_title",
                    "seo_meta_description",
                )
            },
        ),
        (
            "Theme System",
            {
                "fields": (
                    "primary_color",
                    "secondary_color",
                    "accent_color",
                    "background_color",
                    "surface_color",
                    "border_color",
                    "text_primary_color",
                    "text_secondary_color",
                    "success_color",
                    "warning_color",
                    "danger_color",
                    "info_color",
                    "link_color",
                    "hover_color",
                    "sidebar_color",
                    "navbar_color",
                    "footer_color",
                    "button_color",
                    "button_text_color",
                    "input_background_color",
                    "input_border_color",
                    "input_focus_color",
                    "heading_font_family",
                    "body_font_family",
                    "button_font_family",
                    "menu_font_family",
                    "form_font_family",
                    "base_font_size",
                    "container_width",
                    "section_spacing",
                    "button_radius",
                    "heading_size_scale",
                    "line_height",
                    "heading_font_weight",
                    "body_font_weight",
                )
            },
        ),
        (
            "Contact",
            {"fields": ("contact_email", "contact_phone", "contact_address")},
        ),
        (
            "Watermark",
            {
                "fields": (
                    "enable_photo_watermark",
                    "show_copyright_text",
                    "watermark_text",
                    "watermark_logo",
                    "watermark_position",
                    "watermark_opacity",
                )
            },
        ),
    )
    readonly_fields = ("header_asset_preview",)

    def header_asset_preview(self, obj):
        assets = [
            ("Logo", getattr(obj.logo, "url", "")),
            ("Phone", getattr(obj.header_phone_icon, "url", "")),
            ("Email", getattr(obj.header_email_icon, "url", "")),
            ("Dashboard", getattr(obj.header_dashboard_icon, "url", "")),
            ("Logout", getattr(obj.header_logout_icon, "url", "")),
            ("Theme Light", getattr(obj.header_theme_light_icon, "url", "")),
            ("Theme Dark", getattr(obj.header_theme_dark_icon, "url", "")),
        ]
        visible_assets = [(label, url) for label, url in assets if url]
        if not visible_assets:
            return "Upload a logo or header icon asset to preview it here."
        cards = "".join(
            (
                "<div style='display:grid;gap:8px;justify-items:center;padding:12px;"
                "border:1px solid #ead7df;border-radius:16px;background:#fff8fb;'>"
                f"<img src='{url}' alt='{label}' style='width:48px;height:48px;object-fit:contain;' />"
                f"<strong style='font-size:12px;color:#7a4b5d;'>{label}</strong>"
                "</div>"
            )
            for label, url in visible_assets
        )
        return format_html(
            "<div style='display:grid;grid-template-columns:repeat(auto-fit,minmax(96px,1fr));gap:12px;max-width:760px;'>{}</div>",
            format_html(cards),
        )

    header_asset_preview.short_description = "Header Asset Preview"


class WebsiteSectionInline(admin.StackedInline):
    model = WebsiteSection
    extra = 0


@admin.register(WebsitePage)
class WebsitePageAdmin(admin.ModelAdmin):
    list_display = ("name", "page_type", "system_key", "status", "is_active", "updated_at")
    list_filter = ("page_type", "status", "is_active")
    search_fields = ("name", "title", "slug", "system_key")
    inlines = [WebsiteSectionInline]


class NavigationItemInline(admin.TabularInline):
    model = NavigationItem
    extra = 0


@admin.register(NavigationMenu)
class NavigationMenuAdmin(admin.ModelAdmin):
    list_display = ("name", "location", "is_active", "updated_at")
    list_filter = ("location", "is_active")
    search_fields = ("name", "slug")
    inlines = [NavigationItemInline]


@admin.register(CMSRevision)
class CMSRevisionAdmin(admin.ModelAdmin):
    list_display = ("label", "target_type", "created_by", "created_at")
    list_filter = ("target_type",)
    search_fields = ("label",)
    readonly_fields = ("snapshot",)


@admin.register(ThemePreset)
class ThemePresetAdmin(admin.ModelAdmin):
    list_display = ("name", "is_active", "updated_at")
    list_filter = ("is_active",)
    search_fields = ("name", "description", "slug")


admin.site.register(
    [
        Booking,
        Inquiry,
        GalleryItem,
        VideoItem,
        Service,
        Package,
        Testimonial,
        ContactDetail,
        SocialLink,
        SiteContentBlock,
        MediaFile,
    ]
)
