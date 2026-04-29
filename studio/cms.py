from copy import deepcopy
from decimal import Decimal

from django.http import Http404
from django.utils.dateparse import parse_datetime
from django.shortcuts import get_object_or_404, render
from django.utils import timezone

from .models import CMSRevision, NavigationMenu, NavigationItem, WebsitePage, WebsiteSection, WebsiteSetting
from .theme import THEME_SETTING_FIELDS


PAGE_SNAPSHOT_FIELDS = [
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

SECTION_SNAPSHOT_FIELDS = [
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

MENU_SNAPSHOT_FIELDS = ["name", "slug", "location", "description", "is_active"]
MENU_ITEM_SNAPSHOT_FIELDS = [
    "label",
    "url",
    "named_url",
    "icon",
    "sort_order",
    "is_active",
    "open_in_new_tab",
]

SETTINGS_SNAPSHOT_FIELDS = [
    "website_name",
    "hero_title",
    "hero_subtitle",
    "about_text",
    "services_text",
    "package_text",
    "footer_text",
    "logo",
    "logo_url",
    "favicon",
    *THEME_SETTING_FIELDS,
    "global_custom_css",
    "global_custom_js",
    "contact_email",
    "contact_phone",
    "contact_address",
    "booking_button_link",
    "seo_meta_title",
    "seo_meta_description",
    "header_menu",
    "footer_menu",
    "utility_menu",
]

DEFAULT_SYSTEM_PAGES = {
    "home": {
        "name": "Homepage",
        "title": "Wedding Homepage",
        "slug": "",
        "banner_title": "Wedding stories with cinematic grace",
        "banner_subtitle": "Dynamic sections for hero storytelling, galleries, films, collections, testimonials, and booking CTAs.",
        "show_in_header": True,
        "sections": [
            {"name": "Hero", "section_type": "hero", "eyebrow": "Wedding Stories", "heading": "A premium wedding experience for luminous photography, films, and private delivery.", "subheading": "Shape the hero copy, imagery, and booking CTAs from the Website Builder while keeping the platform elegant and conversion-focused.", "button_label": "View Portfolio", "button_url": "/portfolio/", "secondary_button_label": "Check Availability", "secondary_button_url": "/booking/", "status": "published", "is_active": True, "sort_order": 10},
            {"name": "Featured Weddings", "section_type": "gallery_grid", "eyebrow": "Featured Weddings", "heading": "Editorial wedding stories designed to feel immersive and beautifully paced.", "subheading": "This section pulls from your live gallery library while remaining fully manageable from the CMS.", "status": "published", "is_active": True, "sort_order": 20},
            {"name": "Signature Services", "section_type": "services_grid", "eyebrow": "Signature Services", "heading": "Coverage, films, albums, and planning support presented with clarity and warmth.", "subheading": "Guide couples through your core offerings with polished service cards and strong call-to-action placement.", "status": "published", "is_active": True, "sort_order": 30},
            {"name": "Cinematic Films", "section_type": "videos_grid", "eyebrow": "Cinematic Films", "heading": "Highlight films that preserve atmosphere, movement, and emotion.", "subheading": "Feature recent film work with the same elevated rhythm as the still photography experience.", "status": "published", "is_active": True, "sort_order": 40},
            {"name": "Featured Packages", "section_type": "packages_grid", "eyebrow": "Signature Collections", "heading": "Wedding collections that feel elegant, transparent, and easy to compare.", "subheading": "Promote your published collections with premium cards, gentle pricing cues, and refined inquiry actions.", "status": "published", "is_active": True, "sort_order": 50},
            {"name": "Testimonials", "section_type": "testimonials_grid", "eyebrow": "Love Notes", "heading": "Client words that build trust before the first inquiry is sent.", "subheading": "Use social proof to reinforce warmth, professionalism, and the emotional quality of your work.", "status": "published", "is_active": True, "sort_order": 60},
            {"name": "Studio Team", "section_type": "team_grid", "eyebrow": "Behind The Scenes", "heading": "Introduce the people shaping the calm, polished experience behind every celebration.", "subheading": "Show the team or creative direction that supports the wedding day from planning through delivery.", "status": "published", "is_active": True, "sort_order": 70},
            {"name": "Final CTA", "section_type": "cta", "eyebrow": "Ready To Begin", "heading": "Invite couples into a clear, luxurious next step.", "subheading": "Close the homepage with a warm call to action for date checks, consultations, and tailored planning.", "button_label": "Schedule Consultation", "button_url": "/booking/", "secondary_button_label": "Explore Packages", "secondary_button_url": "/packages/", "status": "published", "is_active": True, "sort_order": 80},
        ],
    },
    "about": {
        "name": "About Page",
        "title": "About",
        "slug": "about",
        "banner_title": "About the studio",
        "banner_subtitle": "Editable hero, story blocks, team highlights, and thoughtful trust-building sections.",
        "show_in_header": True,
        "sections": [
            {"name": "About Hero", "section_type": "hero", "eyebrow": "Our Philosophy", "heading": "Tell the story behind the wedding brand with warmth and authority.", "subheading": "Every banner, paragraph, button, and media element can be edited from the builder while preserving a polished editorial feel.", "button_label": "Start Your Inquiry", "button_url": "/booking/", "status": "published", "is_active": True, "sort_order": 10},
            {"name": "Story Block", "section_type": "rich_text", "eyebrow": "Studio Story", "heading": "Share the values, process, and promise behind the experience.", "subheading": "Use this section for the core brand story, planning philosophy, or creative direction.", "body": "Replace this text from the builder panel.", "status": "published", "is_active": True, "sort_order": 20},
            {"name": "Team Grid", "section_type": "team_grid", "eyebrow": "Meet The Team", "heading": "Introduce the people creating a calm, elevated wedding-day presence.", "subheading": "This grid reuses the existing team context but can be shown, hidden, duplicated, or reordered.", "status": "published", "is_active": True, "sort_order": 30},
            {"name": "About CTA", "section_type": "cta", "eyebrow": "Next Step", "heading": "Guide couples toward the next beautiful action.", "button_label": "Schedule Consultation", "button_url": "/booking/", "status": "published", "is_active": True, "sort_order": 40},
        ],
    },
    "services": {
        "name": "Services Page",
        "title": "Services",
        "slug": "services",
        "banner_title": "Services and experiences",
        "banner_subtitle": "Dynamic service blocks, collection pairings, and consultation-focused CTA areas.",
        "show_in_header": True,
        "sections": [
            {"name": "Services Hero", "section_type": "hero", "eyebrow": "Services", "heading": "Present your wedding offerings with elegance, clarity, and emotional warmth.", "subheading": "Manage service hero copy, media, and booking actions from the builder.", "status": "published", "is_active": True, "sort_order": 10},
            {"name": "Services Grid", "section_type": "services_grid", "eyebrow": "Offerings", "heading": "Service cards", "subheading": "Rendered from existing Service records with dynamic section controls.", "status": "published", "is_active": True, "sort_order": 20},
            {"name": "Packages Upsell", "section_type": "packages_grid", "eyebrow": "Collections", "heading": "Pair services with signature collections", "subheading": "Promote packages from the services page with consultation-focused CTAs and polished presentation.", "status": "published", "is_active": True, "sort_order": 30},
        ],
    },
    "portfolio": {
        "name": "Portfolio Page",
        "title": "Portfolio",
        "slug": "portfolio",
        "banner_title": "Portfolio showcase",
        "banner_subtitle": "Dynamic story grids, filters, and promotional sections for your wedding photography work.",
        "show_in_header": True,
        "sections": [
            {"name": "Portfolio Hero", "section_type": "hero", "eyebrow": "Portfolio", "heading": "A curated gallery of weddings, engagements, and heartfelt celebrations.", "subheading": "The page header, SEO copy, and CTAs remain fully managed from the CMS.", "status": "published", "is_active": True, "sort_order": 10},
            {"name": "Gallery Grid", "section_type": "gallery_grid", "eyebrow": "Stories", "heading": "Gallery items", "subheading": "Pulls from existing gallery content and obeys draft/publish rules for this section.", "status": "published", "is_active": True, "sort_order": 20},
        ],
    },
    "films": {
        "name": "Films Page",
        "title": "Films",
        "slug": "films",
        "banner_title": "Films showcase",
        "banner_subtitle": "Dynamic film rows and cinematic feature sections for wedding highlight work.",
        "show_in_header": True,
        "sections": [
            {"name": "Films Hero", "section_type": "hero", "eyebrow": "Films", "heading": "Present cinematic wedding films with the same grace as the photo gallery.", "subheading": "Control the films page hero and supporting sections from the CMS.", "status": "published", "is_active": True, "sort_order": 10},
            {"name": "Film Grid", "section_type": "videos_grid", "eyebrow": "Cinematic Stories", "heading": "Highlight films and motion pieces", "subheading": "Displays the current video library through a dynamic CMS section.", "status": "published", "is_active": True, "sort_order": 20},
        ],
    },
    "packages": {
        "name": "Packages Page",
        "title": "Packages",
        "slug": "packages",
        "banner_title": "Signature wedding collections",
        "banner_subtitle": "Dynamic package rows, supporting text, and consultation-focused CTA blocks.",
        "show_in_header": True,
        "sections": [
            {"name": "Packages Hero", "section_type": "hero", "eyebrow": "Packages", "heading": "Wedding collections composed for clarity, warmth, and confident planning.", "subheading": "Manage package-page banners, CTA labels, and supporting SEO copy here.", "status": "published", "is_active": True, "sort_order": 10},
            {"name": "Packages Grid", "section_type": "packages_grid", "eyebrow": "Collections", "heading": "Package cards", "subheading": "Existing package records rendered through a CMS-managed section.", "status": "published", "is_active": True, "sort_order": 20},
        ],
    },
    "testimonials": {
        "name": "Testimonials Page",
        "title": "Testimonials",
        "slug": "testimonials",
        "banner_title": "Love notes",
        "banner_subtitle": "Dynamic testimonial grids and supporting CTA sections.",
        "show_in_header": True,
        "sections": [
            {"name": "Testimonials Hero", "section_type": "hero", "eyebrow": "Testimonials", "heading": "Let heartfelt client words reinforce trust and emotional connection.", "subheading": "Superadmin can fully control the text, CTAs, and publishing schedule.", "status": "published", "is_active": True, "sort_order": 10},
            {"name": "Testimonials Grid", "section_type": "testimonials_grid", "eyebrow": "Love Notes", "heading": "Testimonials feed", "subheading": "Reuses the current testimonial records with CMS workflow controls.", "status": "published", "is_active": True, "sort_order": 20},
        ],
    },
    "contact": {
        "name": "Contact Page",
        "title": "Contact",
        "slug": "contact",
        "banner_title": "Contact and booking",
        "banner_subtitle": "Dynamic contact, booking, inquiry, and consultation-focused CTA sections.",
        "show_in_header": True,
        "sections": [
            {"name": "Contact Hero", "section_type": "hero", "eyebrow": "Contact", "heading": "Start planning with a calm, premium booking experience.", "subheading": "Control contact banner text and media from the builder.", "status": "published", "is_active": True, "sort_order": 10},
            {"name": "Contact Panel", "section_type": "contact_panel", "eyebrow": "Contact Info", "heading": "Editable studio support panel", "subheading": "Contact details still come from global settings, but this section placement is fully dynamic.", "status": "published", "is_active": True, "sort_order": 20},
            {"name": "Booking Form", "section_type": "booking_form", "eyebrow": "Booking Form", "heading": "Primary booking form", "subheading": "Show, hide, draft, or schedule the existing booking form.", "status": "published", "is_active": True, "sort_order": 30},
            {"name": "Inquiry Form", "section_type": "inquiry_form", "eyebrow": "Quick Enquiry", "heading": "Secondary enquiry form", "subheading": "Keep a shorter form for questions, date checks, and lead capture.", "status": "published", "is_active": True, "sort_order": 40},
        ],
    },
    "global-promo": {
        "name": "Global Promo",
        "title": "Global Promo",
        "slug": "global-promo",
        "page_type": "global",
        "sections": [
            {"name": "Promo Banner", "section_type": "cta", "eyebrow": "Featured Note", "heading": "A reusable planning banner for every managed wedding page", "subheading": "Edit once and display it across the site whenever you want to highlight availability, seasonal offers, or planning guidance.", "button_label": "Explore Packages", "button_url": "/packages/", "status": "published", "is_active": True, "sort_order": 10},
        ],
    },
    "global-cta": {
        "name": "Global CTA",
        "title": "Global CTA",
        "slug": "global-cta",
        "page_type": "global",
        "sections": [
            {"name": "Global CTA Banner", "section_type": "cta", "eyebrow": "Global CTA", "heading": "A reusable sitewide invitation to begin planning", "subheading": "This global section can sit under any managed page and guide couples toward inquiry or consultation.", "button_label": "Schedule Consultation", "button_url": "/booking/", "status": "published", "is_active": True, "sort_order": 10},
        ],
    },
}

DEFAULT_MENUS = {
    "header": {
        "name": "Primary Header Menu",
        "description": "Main website navigation controlled from Website Builder.",
        "items": [
            {"label": "Home", "page_system_key": "home", "sort_order": 10},
            {"label": "About", "page_system_key": "about", "sort_order": 20},
            {"label": "Services", "page_system_key": "services", "sort_order": 30},
            {"label": "Portfolio", "page_system_key": "portfolio", "sort_order": 40},
            {"label": "Films", "page_system_key": "films", "sort_order": 50},
            {"label": "Packages", "page_system_key": "packages", "sort_order": 60},
            {"label": "Testimonials", "page_system_key": "testimonials", "sort_order": 70},
            {"label": "Contact", "page_system_key": "contact", "sort_order": 80},
        ],
    },
    "footer": {
        "name": "Footer Menu",
        "description": "Footer navigation links for the public website.",
        "items": [
            {"label": "Home", "page_system_key": "home", "sort_order": 10},
            {"label": "Portfolio", "page_system_key": "portfolio", "sort_order": 20},
            {"label": "Packages", "page_system_key": "packages", "sort_order": 30},
            {"label": "Contact", "page_system_key": "contact", "sort_order": 40},
            {"label": "Staff Login", "named_url": "studio:login", "sort_order": 50},
            {"label": "Client Portal", "named_url": "face_delivery:client_login", "sort_order": 60},
        ],
    },
    "utility": {
        "name": "Utility Menu",
        "description": "Top utility links shown above the main website header.",
        "items": [
            {"label": "Client Gallery", "named_url": "face_delivery:client_login", "sort_order": 10},
            {"label": "Signature Packages", "page_system_key": "packages", "sort_order": 20},
            {"label": "Check Availability", "page_system_key": "contact", "sort_order": 30},
        ],
    },
}


def _field_value(instance, field_name):
    field = instance._meta.get_field(field_name)
    value = getattr(instance, field_name)
    if field.is_relation:
        return getattr(instance, f"{field_name}_id")
    if isinstance(value, Decimal):
        return float(value)
    if hasattr(value, "name"):
        return value.name
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return deepcopy(value)


def _restore_value(instance, field_name, value):
    field = instance._meta.get_field(field_name)
    if value in ("", None):
        setattr(instance, field_name, None if field.null else "")
        return
    if field.get_internal_type() == "DateTimeField" and isinstance(value, str):
        parsed = parse_datetime(value)
        setattr(instance, field_name, parsed or value)
        return
    if field.is_relation and value:
        setattr(instance, f"{field_name}_id", value)
        return
    setattr(instance, field_name, value)


def capture_page_snapshot(page):
    return {
        "page": {field: _field_value(page, field) for field in PAGE_SNAPSHOT_FIELDS},
        "sections": [
            {field: _field_value(section, field) for field in SECTION_SNAPSHOT_FIELDS}
            for section in page.sections.order_by("sort_order", "created_at")
        ],
    }


def capture_menu_snapshot(menu):
    ordered_items = list(menu.items.order_by("sort_order", "created_at"))
    return {
        "menu": {field: _field_value(menu, field) for field in MENU_SNAPSHOT_FIELDS},
        "items": [
            {
                **{field: _field_value(item, field) for field in MENU_ITEM_SNAPSHOT_FIELDS},
                "page_id": item.page_id,
                "parent_index": ordered_items.index(item.parent) if item.parent_id and item.parent in ordered_items else None,
            }
            for item in ordered_items
        ],
    }


def capture_settings_snapshot(settings_obj):
    return {field: _field_value(settings_obj, field) for field in SETTINGS_SNAPSHOT_FIELDS}


def record_page_revision(page, user=None, label=""):
    return CMSRevision.objects.create(
        target_type="page",
        page=page,
        label=label or f"{page.name} revision",
        snapshot=capture_page_snapshot(page),
        created_by=user,
    )


def record_menu_revision(menu, user=None, label=""):
    return CMSRevision.objects.create(
        target_type="menu",
        menu=menu,
        label=label or f"{menu.name} revision",
        snapshot=capture_menu_snapshot(menu),
        created_by=user,
    )


def record_settings_revision(settings_obj, user=None, label=""):
    return CMSRevision.objects.create(
        target_type="settings",
        settings=settings_obj,
        label=label or "Website settings revision",
        snapshot=capture_settings_snapshot(settings_obj),
        created_by=user,
    )


def restore_revision(revision):
    if revision.target_type == "page" and revision.page_id:
        page = revision.page
        page_data = revision.snapshot.get("page", {})
        for field_name, value in page_data.items():
            _restore_value(page, field_name, value)
        page.save()
        page.sections.all().delete()
        for section_data in revision.snapshot.get("sections", []):
            section = WebsiteSection(page=page)
            for field_name, value in section_data.items():
                _restore_value(section, field_name, value)
            section.save()
        return page

    if revision.target_type == "menu" and revision.menu_id:
        menu = revision.menu
        menu_data = revision.snapshot.get("menu", {})
        for field_name, value in menu_data.items():
            _restore_value(menu, field_name, value)
        menu.save()
        menu.items.all().delete()
        created_items = []
        item_payloads = revision.snapshot.get("items", [])
        for item_data in item_payloads:
            item = NavigationItem(menu=menu)
            payload = deepcopy(item_data)
            page_id = payload.pop("page_id", None)
            payload.pop("parent_index", None)
            for field_name, value in payload.items():
                _restore_value(item, field_name, value)
            item.page_id = page_id
            item.save()
            created_items.append(item)
        for index, item_data in enumerate(item_payloads):
            parent_index = item_data.get("parent_index")
            if parent_index is None or parent_index >= len(created_items):
                continue
            item = created_items[index]
            item.parent = created_items[parent_index]
            item.save(update_fields=["parent", "updated_at"])
        return menu

    if revision.target_type == "settings" and revision.settings_id:
        settings_obj = revision.settings
        for field_name, value in revision.snapshot.items():
            _restore_value(settings_obj, field_name, value)
        settings_obj.save()
        return settings_obj
    return None


def ensure_default_pages():
    for system_key, config in DEFAULT_SYSTEM_PAGES.items():
        page_defaults = {
            "page_type": config.get("page_type", "system"),
            "name": config["name"],
            "title": config["title"],
            "slug": config["slug"] or ("home" if system_key == "home" else system_key),
            "banner_title": config.get("banner_title", config["title"]),
            "banner_subtitle": config.get("banner_subtitle", ""),
            "show_in_header": config.get("show_in_header", False),
            "show_in_footer": config.get("show_in_footer", False),
            "status": "published",
            "is_active": True,
        }
        page, created = WebsitePage.objects.get_or_create(system_key=system_key, defaults=page_defaults)
        updated = False
        for field_name, field_value in page_defaults.items():
            if getattr(page, field_name) in ("", None) and field_value not in ("", None):
                setattr(page, field_name, field_value)
                updated = True
        if updated:
            page.save()
        if created or not page.sections.exists():
            if page.sections.exists():
                page.sections.all().delete()
            for section_defaults in config.get("sections", []):
                WebsiteSection.objects.create(page=page, **section_defaults)


def ensure_default_menus():
    ensure_default_pages()
    menu_map = {}
    for location, config in DEFAULT_MENUS.items():
        menu = NavigationMenu.objects.filter(location=location).order_by("id").first()
        created = False
        if not menu:
            menu = NavigationMenu.objects.create(
                name=config["name"],
                location=location,
                description=config.get("description", ""),
                is_active=True,
            )
            created = True
        updated = False
        if not menu.name:
            menu.name = config["name"]
            updated = True
        if not menu.description and config.get("description"):
            menu.description = config["description"]
            updated = True
        if updated:
            menu.save()
        if created or not menu.items.exists():
            if menu.items.exists():
                menu.items.all().delete()
            for item_defaults in config.get("items", []):
                page = None
                page_system_key = item_defaults.get("page_system_key")
                if page_system_key:
                    page = WebsitePage.objects.filter(system_key=page_system_key).first()
                NavigationItem.objects.create(
                    menu=menu,
                    page=page,
                    label=item_defaults["label"],
                    named_url=item_defaults.get("named_url", ""),
                    url=item_defaults.get("url", ""),
                    icon=item_defaults.get("icon", ""),
                    sort_order=item_defaults.get("sort_order", 0),
                    is_active=True,
                )
        menu_map[location] = menu

    settings_obj = WebsiteSetting.objects.order_by("id").first()
    if settings_obj:
        changed_fields = []
        if not settings_obj.header_menu_id and menu_map.get("header"):
            settings_obj.header_menu = menu_map["header"]
            changed_fields.append("header_menu")
        if not settings_obj.footer_menu_id and menu_map.get("footer"):
            settings_obj.footer_menu = menu_map["footer"]
            changed_fields.append("footer_menu")
        if not settings_obj.utility_menu_id and menu_map.get("utility"):
            settings_obj.utility_menu = menu_map["utility"]
            changed_fields.append("utility_menu")
        if changed_fields:
            settings_obj.save(update_fields=changed_fields + ["updated_at"])
    return menu_map


def get_managed_page(*, system_key=None, slug=None, include_inactive=False):
    ensure_default_pages()
    queryset = WebsitePage.objects.prefetch_related("sections")
    if system_key:
        page = get_object_or_404(queryset, system_key=system_key)
    else:
        page = get_object_or_404(queryset, slug=slug)
    if not include_inactive and not page.is_live():
        raise Http404("Page not found.")
    return page


def live_sections(page, preview=False):
    sections = page.sections.order_by("sort_order", "created_at")
    if preview:
        return sections.filter(is_active=True)
    now = timezone.now()
    return [section for section in sections if section.is_live(now)]


def global_sections(system_key, preview=False):
    try:
        page = WebsitePage.objects.prefetch_related("sections").get(system_key=system_key, page_type="global")
    except WebsitePage.DoesNotExist:
        return []
    if not preview and not page.is_live():
        return []
    return live_sections(page, preview=preview)


def render_managed_page(request, system_key, context=None, template_name="public/cms/page.html", preview=False):
    context = context or {}
    preview_mode = preview or bool(
        request.user.is_authenticated
        and getattr(request.user, "is_admin_account", False)
        and request.GET.get("preview") == "1"
    )
    page = get_managed_page(system_key=system_key, include_inactive=preview_mode)
    context.update(
        {
            "cms_page": page,
            "cms_sections": live_sections(page, preview=preview_mode),
            "cms_preview_mode": preview_mode,
            "cms_global_promo_sections": global_sections("global-promo", preview=preview_mode),
            "cms_global_cta_sections": global_sections("global-cta", preview=preview_mode),
        }
    )
    return render(request, template_name, context)


def render_custom_page(request, slug, context=None, template_name="public/cms/page.html", preview=False):
    context = context or {}
    preview_mode = preview or bool(
        request.user.is_authenticated
        and getattr(request.user, "is_admin_account", False)
        and request.GET.get("preview") == "1"
    )
    page = get_managed_page(slug=slug, include_inactive=preview_mode)
    context.update(
        {
            "cms_page": page,
            "cms_sections": live_sections(page, preview=preview_mode),
            "cms_preview_mode": preview_mode,
            "cms_global_promo_sections": global_sections("global-promo", preview=preview_mode),
            "cms_global_cta_sections": global_sections("global-cta", preview=preview_mode),
        }
    )
    return render(request, template_name, context)
