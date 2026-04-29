from .cms import ensure_default_menus, ensure_default_pages
from .models import ContactDetail, NavigationMenu, SocialLink, WebsiteSetting
from .theme import build_theme_tokens, serialize_theme_settings, theme_defaults


def site_context(request):
    ensure_default_pages()
    ensure_default_menus()
    site_settings = WebsiteSetting.objects.order_by("id").first() or WebsiteSetting(
        website_name="Wedding Studio",
        booking_button_link="/booking/",
    )
    contact_detail = ContactDetail.objects.order_by("id").first() or ContactDetail(
        title="Studio Contact",
        email="",
        phone="",
        address="",
    )
    menus = NavigationMenu.objects.prefetch_related("items__children").filter(is_active=True)
    header_menu = menus.filter(pk=site_settings.header_menu_id).first() if site_settings.header_menu_id else None
    footer_menu = menus.filter(pk=site_settings.footer_menu_id).first() if site_settings.footer_menu_id else None
    utility_menu = menus.filter(pk=site_settings.utility_menu_id).first() if site_settings.utility_menu_id else None
    header_menu = header_menu or menus.filter(location="header").first()
    footer_menu = footer_menu or menus.filter(location="footer").first()
    utility_menu = utility_menu or menus.filter(location="utility").first()
    theme_colors = theme_defaults()
    theme_tokens = build_theme_tokens(site_settings)
    return {
        "site_settings": site_settings,
        "contact_detail": contact_detail,
        "social_links": SocialLink.objects.filter(is_visible=True),
        "cms_header_menu": header_menu,
        "cms_footer_menu": footer_menu,
        "cms_utility_menu": utility_menu,
        "theme_defaults": theme_colors,
        "theme_settings_payload": serialize_theme_settings(site_settings),
        "theme_tokens": theme_tokens,
    }
