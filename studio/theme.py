import re
from copy import deepcopy
from decimal import Decimal, InvalidOperation


DEFAULT_PRIMARY_COLOR = "#0b1a3a"
DEFAULT_SECONDARY_COLOR = "#1c1518"
DEFAULT_ACCENT_COLOR = "#d4af37"
DEFAULT_BACKGROUND_COLOR = "#fdf6f0"
DEFAULT_SURFACE_COLOR = "#ffffff"
DEFAULT_BORDER_COLOR = "#e8d9c8"
DEFAULT_TEXT_PRIMARY_COLOR = "#2b1d23"
DEFAULT_TEXT_SECONDARY_COLOR = "#7a626c"
DEFAULT_SUCCESS_COLOR = "#2f9e6f"
DEFAULT_WARNING_COLOR = "#c48a2a"
DEFAULT_DANGER_COLOR = "#c94f5c"
DEFAULT_INFO_COLOR = "#4c7ec0"
DEFAULT_LINK_COLOR = "#c06a8a"
DEFAULT_HOVER_COLOR = "#d48aa5"
DEFAULT_SIDEBAR_COLOR = "#fdf7f3"
DEFAULT_NAVBAR_COLOR = "#fffaf6"
DEFAULT_FOOTER_COLOR = "#1a1116"
DEFAULT_BUTTON_COLOR = DEFAULT_ACCENT_COLOR
DEFAULT_BUTTON_TEXT_COLOR = "#ffffff"
DEFAULT_INPUT_BACKGROUND_COLOR = "#ffffff"
DEFAULT_INPUT_BORDER_COLOR = "#e3d2c9"
DEFAULT_INPUT_FOCUS_COLOR = DEFAULT_ACCENT_COLOR

DEFAULT_HEADING_FONT = "Cormorant Garamond"
DEFAULT_BODY_FONT = "Manrope"
DEFAULT_BUTTON_FONT = "Manrope"
DEFAULT_MENU_FONT = "DM Sans"
DEFAULT_FORM_FONT = "Manrope"
DEFAULT_BASE_FONT_SIZE = 16
DEFAULT_CONTAINER_WIDTH = 1280
DEFAULT_SECTION_SPACING = 72
DEFAULT_BUTTON_RADIUS = 12
DEFAULT_HEADING_SCALE = 1.0
DEFAULT_LINE_HEIGHT = 1.65
DEFAULT_HEADING_WEIGHT = 700
DEFAULT_BODY_WEIGHT = 500

SAFE_TEXT_COLOR = "#1f172a"
SAFE_BG_COLOR = "#fffaf8"
WHITE = "#ffffff"
BLACK = "#0f172a"

HEX_COLOR_RE = re.compile(r"^#?(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")

FONT_STACKS = {
    "Cormorant Garamond": '"Cormorant Garamond", Georgia, serif',
    "Playfair Display": '"Playfair Display", Georgia, serif',
    "Libre Baskerville": '"Libre Baskerville", Georgia, serif',
    "Lora": '"Lora", Georgia, serif',
    "Merriweather": '"Merriweather", Georgia, serif',
    "Manrope": '"Manrope", "Segoe UI", sans-serif',
    "Inter": '"Inter", "Segoe UI", sans-serif',
    "DM Sans": '"DM Sans", "Segoe UI", sans-serif',
    "Poppins": '"Poppins", "Segoe UI", sans-serif',
    "Montserrat": '"Montserrat", "Segoe UI", sans-serif',
    "Source Sans 3": '"Source Sans 3", "Segoe UI", sans-serif',
    "Work Sans": '"Work Sans", "Segoe UI", sans-serif',
    "Nunito Sans": '"Nunito Sans", "Segoe UI", sans-serif',
}

FONT_CHOICES = tuple((name, name) for name in FONT_STACKS)

THEME_COLOR_FIELDS = [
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
]

THEME_FONT_FIELDS = [
    "heading_font_family",
    "body_font_family",
    "button_font_family",
    "menu_font_family",
    "form_font_family",
]

THEME_LAYOUT_FIELDS = [
    "base_font_size",
    "container_width",
    "section_spacing",
    "button_radius",
    "heading_size_scale",
    "line_height",
    "heading_font_weight",
    "body_font_weight",
]

THEME_SETTING_FIELDS = THEME_COLOR_FIELDS + THEME_FONT_FIELDS + THEME_LAYOUT_FIELDS

THEME_NUMERIC_FIELD_RULES = {
    "base_font_size": {"min": 14, "max": 22, "step": 1},
    "container_width": {"min": 960, "max": 1680, "step": 20},
    "section_spacing": {"min": 36, "max": 140, "step": 2},
    "button_radius": {"min": 0, "max": 40, "step": 1},
    "heading_size_scale": {"min": 0.8, "max": 1.6, "step": 0.05},
    "line_height": {"min": 1.2, "max": 2.1, "step": 0.05},
    "heading_font_weight": {"min": 400, "max": 900, "step": 100},
    "body_font_weight": {"min": 300, "max": 800, "step": 100},
}

DEFAULT_THEME_NAME = "Default Theme"
CUSTOM_THEME_NAME = "Custom Live Theme"

DEFAULT_THEME_SETTINGS = {
    "primary_color": DEFAULT_PRIMARY_COLOR,
    "secondary_color": DEFAULT_SECONDARY_COLOR,
    "accent_color": DEFAULT_ACCENT_COLOR,
    "background_color": DEFAULT_BACKGROUND_COLOR,
    "surface_color": DEFAULT_SURFACE_COLOR,
    "border_color": DEFAULT_BORDER_COLOR,
    "text_primary_color": DEFAULT_TEXT_PRIMARY_COLOR,
    "text_secondary_color": DEFAULT_TEXT_SECONDARY_COLOR,
    "success_color": DEFAULT_SUCCESS_COLOR,
    "warning_color": DEFAULT_WARNING_COLOR,
    "danger_color": DEFAULT_DANGER_COLOR,
    "info_color": DEFAULT_INFO_COLOR,
    "link_color": DEFAULT_LINK_COLOR,
    "hover_color": DEFAULT_HOVER_COLOR,
    "sidebar_color": DEFAULT_SIDEBAR_COLOR,
    "navbar_color": DEFAULT_NAVBAR_COLOR,
    "footer_color": DEFAULT_FOOTER_COLOR,
    "button_color": DEFAULT_BUTTON_COLOR,
    "button_text_color": DEFAULT_BUTTON_TEXT_COLOR,
    "input_background_color": DEFAULT_INPUT_BACKGROUND_COLOR,
    "input_border_color": DEFAULT_INPUT_BORDER_COLOR,
    "input_focus_color": DEFAULT_INPUT_FOCUS_COLOR,
    "heading_font_family": DEFAULT_HEADING_FONT,
    "body_font_family": DEFAULT_BODY_FONT,
    "button_font_family": DEFAULT_BUTTON_FONT,
    "menu_font_family": DEFAULT_MENU_FONT,
    "form_font_family": DEFAULT_FORM_FONT,
    "base_font_size": DEFAULT_BASE_FONT_SIZE,
    "container_width": DEFAULT_CONTAINER_WIDTH,
    "section_spacing": DEFAULT_SECTION_SPACING,
    "button_radius": DEFAULT_BUTTON_RADIUS,
    "heading_size_scale": DEFAULT_HEADING_SCALE,
    "line_height": DEFAULT_LINE_HEIGHT,
    "heading_font_weight": DEFAULT_HEADING_WEIGHT,
    "body_font_weight": DEFAULT_BODY_WEIGHT,
}


def is_valid_hex_color(value):
    return bool(HEX_COLOR_RE.fullmatch((value or "").strip()))


def normalize_hex_color(value):
    value = (value or "").strip()
    if not HEX_COLOR_RE.fullmatch(value):
        return ""
    value = value.lstrip("#")
    if len(value) == 3:
        value = "".join(character * 2 for character in value)
    return f"#{value.lower()}"


def hex_to_rgb(value):
    normalized = normalize_hex_color(value)
    if not normalized:
        normalized = BLACK
    return tuple(int(normalized[index : index + 2], 16) for index in (1, 3, 5))


def rgb_to_hex(rgb):
    red, green, blue = (max(0, min(int(channel), 255)) for channel in rgb)
    return f"#{red:02x}{green:02x}{blue:02x}"


def rgb_triplet(value):
    return " ".join(str(channel) for channel in hex_to_rgb(value))


def rgba(value, alpha):
    red, green, blue = hex_to_rgb(value)
    alpha = max(0.0, min(float(alpha), 1.0))
    return f"rgba({red}, {green}, {blue}, {alpha:.3f})"


def mix_hex(first, second, weight):
    weight = max(0.0, min(float(weight), 1.0))
    first_rgb = hex_to_rgb(first)
    second_rgb = hex_to_rgb(second)
    return rgb_to_hex(
        round((first_rgb[index] * (1.0 - weight)) + (second_rgb[index] * weight))
        for index in range(3)
    )


def lighten(value, amount):
    return mix_hex(value, WHITE, amount)


def darken(value, amount):
    return mix_hex(value, "#000000", amount)


def relative_luminance(value):
    def channel_luminance(channel):
        channel = channel / 255
        if channel <= 0.03928:
            return channel / 12.92
        return ((channel + 0.055) / 1.055) ** 2.4

    red, green, blue = hex_to_rgb(value)
    return (
        (0.2126 * channel_luminance(red))
        + (0.7152 * channel_luminance(green))
        + (0.0722 * channel_luminance(blue))
    )


def contrast_ratio(first, second):
    first_luminance = relative_luminance(first)
    second_luminance = relative_luminance(second)
    lighter = max(first_luminance, second_luminance)
    darker = min(first_luminance, second_luminance)
    return (lighter + 0.05) / (darker + 0.05)


def best_text_color(background, *, light=WHITE, dark=SAFE_TEXT_COLOR):
    light_contrast = contrast_ratio(background, light)
    dark_contrast = contrast_ratio(background, dark)
    return light if light_contrast >= dark_contrast else dark


def ensure_contrast(foreground, background, minimum_ratio, fallback):
    if contrast_ratio(foreground, background) >= minimum_ratio:
        return foreground
    return fallback


def safe_readable_color(foreground, background, minimum_ratio=4.5, fallback=None):
    foreground = normalize_hex_color(foreground) or normalize_hex_color(fallback) or best_text_color(background)
    background = normalize_hex_color(background) or WHITE
    if contrast_ratio(foreground, background) >= minimum_ratio:
        return foreground
    target = normalize_hex_color(fallback) or best_text_color(background)
    if contrast_ratio(target, background) < minimum_ratio:
        target = best_text_color(background)
    if target == foreground:
        return target
    for step in [0.12, 0.24, 0.36, 0.48, 0.6, 0.72, 0.84, 1.0]:
        candidate = mix_hex(foreground, target, step)
        if contrast_ratio(candidate, background) >= minimum_ratio:
            return candidate
    return target


def interaction_color(value, amount):
    if relative_luminance(value) >= 0.54:
        return darken(value, amount)
    return lighten(value, max(amount * 0.72, 0.08))


def normalize_font_choice(value, fallback):
    value = (value or "").strip()
    return value if value in FONT_STACKS else fallback


def font_stack(name, fallback):
    return FONT_STACKS.get(normalize_font_choice(name, fallback), FONT_STACKS[fallback])


def _normalize_int(value, default, minimum, maximum):
    try:
        value = int(value)
    except (TypeError, ValueError):
        value = default
    return max(minimum, min(value, maximum))


def _normalize_decimal(value, default, minimum, maximum):
    try:
        value = float(Decimal(str(value)))
    except (InvalidOperation, TypeError, ValueError):
        value = default
    value = max(minimum, min(value, maximum))
    return round(value, 2)


def theme_defaults():
    defaults = deepcopy(DEFAULT_THEME_SETTINGS)
    defaults["primary"] = defaults["primary_color"]
    defaults["secondary"] = defaults["secondary_color"]
    return defaults


def theme_setting_fields():
    return list(THEME_SETTING_FIELDS)


def serialize_theme_settings(source=None):
    payload = deepcopy(DEFAULT_THEME_SETTINGS)
    if source is None:
        return payload

    for field_name in THEME_SETTING_FIELDS:
        if isinstance(source, dict):
            if field_name not in source:
                continue
            value = source.get(field_name)
        else:
            if not hasattr(source, field_name):
                continue
            value = getattr(source, field_name)
        if value in ("", None):
            continue
        payload[field_name] = value

    for field_name in THEME_COLOR_FIELDS:
        payload[field_name] = normalize_hex_color(payload.get(field_name)) or DEFAULT_THEME_SETTINGS[field_name]
    for field_name in THEME_FONT_FIELDS:
        payload[field_name] = normalize_font_choice(payload.get(field_name), DEFAULT_THEME_SETTINGS[field_name])

    payload["base_font_size"] = _normalize_int(payload.get("base_font_size"), DEFAULT_BASE_FONT_SIZE, 14, 22)
    payload["container_width"] = _normalize_int(payload.get("container_width"), DEFAULT_CONTAINER_WIDTH, 960, 1680)
    payload["section_spacing"] = _normalize_int(payload.get("section_spacing"), DEFAULT_SECTION_SPACING, 36, 140)
    payload["button_radius"] = _normalize_int(payload.get("button_radius"), DEFAULT_BUTTON_RADIUS, 0, 40)
    payload["heading_size_scale"] = _normalize_decimal(payload.get("heading_size_scale"), DEFAULT_HEADING_SCALE, 0.8, 1.6)
    payload["line_height"] = _normalize_decimal(payload.get("line_height"), DEFAULT_LINE_HEIGHT, 1.2, 2.1)
    payload["heading_font_weight"] = _normalize_int(payload.get("heading_font_weight"), DEFAULT_HEADING_WEIGHT, 400, 900)
    payload["body_font_weight"] = _normalize_int(payload.get("body_font_weight"), DEFAULT_BODY_WEIGHT, 300, 800)
    return payload


def apply_theme_settings(instance, payload):
    normalized = serialize_theme_settings(payload)
    for field_name in THEME_SETTING_FIELDS:
        setattr(instance, field_name, normalized[field_name])
    return instance


def theme_palette(source=None):
    payload = serialize_theme_settings(source)
    return [
        payload["primary_color"],
        payload["secondary_color"],
        payload["accent_color"],
        payload["surface_color"],
        payload["background_color"],
    ]


def resolve_active_theme(source=None, presets=None):
    current = serialize_theme_settings(source)
    if current == serialize_theme_settings(theme_defaults()):
        return {"name": DEFAULT_THEME_NAME, "kind": "default", "preset_id": None}

    for preset in presets or []:
        if serialize_theme_settings(getattr(preset, "theme_data", preset)) == current:
            return {
                "name": getattr(preset, "name", DEFAULT_THEME_NAME),
                "kind": "preset",
                "preset_id": getattr(preset, "id", None),
            }

    return {"name": CUSTOM_THEME_NAME, "kind": "custom", "preset_id": None}


def _scaled_size(rem_value, scale):
    return f"{rem_value * scale:.3f}rem"


def build_theme_tokens(source=None, secondary=None):
    if secondary is not None:
        config = serialize_theme_settings(
            {
                "primary_color": source,
                "secondary_color": secondary,
            }
        )
    else:
        config = serialize_theme_settings(source)

    primary = config["primary_color"]
    secondary_color = config["secondary_color"]
    accent = config["accent_color"]
    background = config["background_color"]
    surface = config["surface_color"]
    border = config["border_color"]
    success = config["success_color"]
    warning = config["warning_color"]
    danger = config["danger_color"]
    info = config["info_color"]
    sidebar = config["sidebar_color"]
    navbar = config["navbar_color"]
    footer = config["footer_color"]
    button = config["button_color"]
    hover = config["hover_color"]
    input_background = config["input_background_color"]
    input_border = config["input_border_color"]
    input_focus = config["input_focus_color"]

    text_primary = safe_readable_color(
        config["text_primary_color"],
        background,
        minimum_ratio=7,
        fallback=SAFE_TEXT_COLOR,
    )
    text_secondary = safe_readable_color(
        config["text_secondary_color"],
        background,
        minimum_ratio=4.5,
        fallback=mix_hex(text_primary, background, 0.46),
    )
    link = safe_readable_color(
        config["link_color"],
        background,
        minimum_ratio=4.5,
        fallback=primary,
    )
    button_text = safe_readable_color(
        config["button_text_color"],
        button,
        minimum_ratio=4.5,
        fallback=best_text_color(button),
    )
    surface_text = safe_readable_color(text_primary, surface, minimum_ratio=7, fallback=SAFE_TEXT_COLOR)
    surface_text_secondary = safe_readable_color(
        text_secondary,
        surface,
        minimum_ratio=4.5,
        fallback=mix_hex(surface_text, surface, 0.42),
    )
    input_text = safe_readable_color(surface_text, input_background, minimum_ratio=7, fallback=surface_text)
    sidebar_text = safe_readable_color(text_primary, sidebar, minimum_ratio=7, fallback=best_text_color(sidebar))
    navbar_text = safe_readable_color(text_primary, navbar, minimum_ratio=7, fallback=best_text_color(navbar))
    footer_text = safe_readable_color(text_primary, footer, minimum_ratio=7, fallback=best_text_color(footer))

    primary_hover = interaction_color(primary, 0.12)
    primary_active = interaction_color(primary, 0.2)
    secondary_hover = interaction_color(secondary_color, 0.12)
    secondary_active = interaction_color(secondary_color, 0.2)
    accent_hover = interaction_color(accent, 0.12)
    button_hover = interaction_color(button, 0.14)
    button_active = interaction_color(button, 0.22)
    link_hover = safe_readable_color(
        hover,
        background,
        minimum_ratio=4.5,
        fallback=interaction_color(link, 0.12),
    )
    sidebar_hover = mix_hex(sidebar, primary, 0.12)
    navbar_border = mix_hex(navbar, border, 0.52)
    footer_border = mix_hex(footer, footer_text, 0.24)
    card_shadow = f"0 22px 56px {rgba(primary, 0.12)}"
    panel_shadow = f"0 28px 72px {rgba(primary, 0.16)}"

    surface_tint = mix_hex(surface, primary, 0.08)
    surface_muted = mix_hex(surface, accent, 0.08)
    bg_soft = mix_hex(background, primary, 0.08)
    bg_blush = mix_hex(background, accent, 0.12)
    surface_dark = darken(secondary_color, 0.16)
    heading_scale = config["heading_size_scale"]
    spacing_md = max(12, round(config["section_spacing"] / 4))
    spacing_sm = max(8, round(spacing_md * 0.66))
    spacing_lg = max(spacing_md + 8, round(config["section_spacing"] * 0.5))
    radius_md = config["button_radius"] + 8
    radius_sm = max(6, round(config["button_radius"] * 0.75) + 4)
    radius_lg = config["button_radius"] + 16
    heading_font = font_stack(config["heading_font_family"], DEFAULT_HEADING_FONT)
    body_font = font_stack(config["body_font_family"], DEFAULT_BODY_FONT)
    button_font = font_stack(config["button_font_family"], DEFAULT_BUTTON_FONT)
    menu_font = font_stack(config["menu_font_family"], DEFAULT_MENU_FONT)
    form_font = font_stack(config["form_font_family"], DEFAULT_FORM_FONT)

    return {
        "--primary-color": primary,
        "--secondary-color": secondary_color,
        "--accent-color": accent,
        "--background-color": background,
        "--surface-color": surface,
        "--border-color": border,
        "--text-primary": text_primary,
        "--text-secondary": text_secondary,
        "--text-muted": safe_readable_color(
            mix_hex(text_secondary, background, 0.18),
            background,
            minimum_ratio=3.6,
            fallback=mix_hex(text_primary, background, 0.58),
        ),
        "--success-color": success,
        "--warning-color": warning,
        "--danger-color": danger,
        "--info-color": info,
        "--link-color": link,
        "--hover-color": hover,
        "--sidebar-color": sidebar,
        "--navbar-color": navbar,
        "--footer-color": footer,
        "--button-color": button,
        "--button-text-color": button_text,
        "--button-bg": button,
        "--button-text": button_text,
        "--input-background-color": input_background,
        "--input-border-color": input_border,
        "--input-focus-color": input_focus,
        "--input-bg": input_background,
        "--input-border": input_border,
        "--primary-color-rgb": rgb_triplet(primary),
        "--secondary-color-rgb": rgb_triplet(secondary_color),
        "--accent-color-rgb": rgb_triplet(accent),
        "--background-color-rgb": rgb_triplet(background),
        "--surface-color-rgb": rgb_triplet(surface),
        "--button-color-rgb": rgb_triplet(button),
        "--sidebar-color-rgb": rgb_triplet(sidebar),
        "--navbar-color-rgb": rgb_triplet(navbar),
        "--footer-color-rgb": rgb_triplet(footer),
        "--success-color-rgb": rgb_triplet(success),
        "--warning-color-rgb": rgb_triplet(warning),
        "--danger-color-rgb": rgb_triplet(danger),
        "--info-color-rgb": rgb_triplet(info),
        "--color-primary": primary,
        "--color-primary-dark": darken(primary, 0.18),
        "--color-primary-light": lighten(primary, 0.36),
        "--color-secondary": secondary_color,
        "--color-secondary-dark": darken(secondary_color, 0.18),
        "--color-secondary-light": lighten(secondary_color, 0.34),
        "--color-bg-soft": bg_soft,
        "--color-bg-blush": bg_blush,
        "--color-surface": surface,
        "--color-text": text_primary,
        "--color-text-secondary": text_secondary,
        "--color-text-muted": safe_readable_color(
            mix_hex(text_secondary, background, 0.18),
            background,
            minimum_ratio=3.6,
            fallback=mix_hex(text_primary, background, 0.58),
        ),
        "--color-border": border,
        "--bg": background,
        "--bg-soft": bg_soft,
        "--surface": surface,
        "--surface-strong": surface,
        "--surface-muted": surface_muted,
        "--surface-tint": surface_tint,
        "--surface-dark": surface_dark,
        "--ink": surface_text,
        "--ink-soft": surface_text_secondary,
        "--muted": safe_readable_color(
            mix_hex(text_secondary, background, 0.18),
            background,
            minimum_ratio=3.6,
            fallback=mix_hex(text_primary, background, 0.58),
        ),
        "--line": rgba(border, 0.48),
        "--line-strong": rgba(border, 0.78),
        "--primary": primary,
        "--primary-strong": darken(primary, 0.18),
        "--primary-hover": primary_hover,
        "--primary-active": primary_active,
        "--primary-soft": rgba(primary, 0.12),
        "--primary-soft-strong": rgba(primary, 0.18),
        "--primary-contrast": best_text_color(primary),
        "--primary-gradient-start": lighten(primary, 0.16),
        "--primary-gradient-end": darken(primary, 0.12),
        "--secondary-hover": secondary_hover,
        "--secondary-active": secondary_active,
        "--secondary-soft": rgba(secondary_color, 0.1),
        "--secondary-soft-strong": rgba(secondary_color, 0.18),
        "--secondary-contrast": best_text_color(secondary_color),
        "--accent": accent,
        "--accent-strong": darken(accent, 0.12),
        "--accent-hover": accent_hover,
        "--accent-soft": rgba(accent, 0.16),
        "--gold": lighten(accent, 0.24),
        "--gold-soft": rgba(accent, 0.2),
        "--focus-ring": rgba(input_focus, 0.18),
        "--focus-ring-strong": rgba(input_focus, 0.3),
        "--selection-bg": primary,
        "--selection-fg": best_text_color(primary),
        "--button-hover": button_hover,
        "--button-active": button_active,
        "--button-border": mix_hex(button, border, 0.42),
        "--button-shadow": f"0 18px 36px {rgba(button, 0.22)}",
        "--link-hover-color": link_hover,
        "--sidebar-text": sidebar_text,
        "--sidebar-muted": safe_readable_color(mix_hex(sidebar_text, sidebar, 0.42), sidebar, 4.5, sidebar_text),
        "--sidebar-hover": sidebar_hover,
        "--navbar-text": navbar_text,
        "--navbar-border": navbar_border,
        "--footer-text": footer_text,
        "--footer-muted": safe_readable_color(mix_hex(footer_text, footer, 0.36), footer, 4.5, footer_text),
        "--footer-border": footer_border,
        "--surface-text": surface_text,
        "--surface-text-secondary": surface_text_secondary,
        "--input-text-color": input_text,
        "--input-placeholder-color": safe_readable_color(
            mix_hex(input_text, input_background, 0.38),
            input_background,
            minimum_ratio=3.2,
            fallback=input_text,
        ),
        "--success-soft": rgba(success, 0.12),
        "--warning-soft": rgba(warning, 0.12),
        "--danger-soft": rgba(danger, 0.12),
        "--info-soft": rgba(info, 0.12),
        "--success-contrast": best_text_color(success),
        "--warning-contrast": best_text_color(warning),
        "--danger-contrast": best_text_color(danger),
        "--info-contrast": best_text_color(info),
        "--chart-color": primary,
        "--chart-accent": accent,
        "--chart-secondary": secondary_color,
        "--shadow-xs": f"0 12px 30px {rgba(primary, 0.06)}",
        "--shadow-sm": card_shadow,
        "--shadow-md": panel_shadow,
        "--shadow-lg": f"0 34px 84px {rgba(primary, 0.2)}",
        "--admin-bg": background,
        "--admin-surface": surface,
        "--admin-surface-strong": surface,
        "--admin-panel": surface_tint,
        "--admin-hover": rgba(primary, 0.08),
        "--admin-border": rgba(border, 0.66),
        "--admin-text": surface_text,
        "--admin-muted": surface_text_secondary,
        "--admin-primary": primary,
        "--admin-primary-strong": darken(primary, 0.18),
        "--admin-gold": lighten(accent, 0.24),
        "--admin-danger": danger,
        "--admin-success": success,
        "--admin-shadow": panel_shadow,
        "--heading-font": heading_font,
        "--body-font": body_font,
        "--button-font": button_font,
        "--menu-font": menu_font,
        "--form-font": form_font,
        "--font-heading": heading_font,
        "--font-body": body_font,
        "--font-button": button_font,
        "--font-menu": menu_font,
        "--font-form": form_font,
        "--base-font-size": f'{config["base_font_size"]}px',
        "--line-height": f'{config["line_height"]}',
        "--heading-scale": f'{heading_scale}',
        "--heading-weight": str(config["heading_font_weight"]),
        "--body-weight": str(config["body_font_weight"]),
        "--container-width": f'{config["container_width"]}px',
        "--section-spacing": f'{config["section_spacing"]}px',
        "--button-radius": f'{config["button_radius"]}px',
        "--radius-sm": f"{radius_sm}px",
        "--radius-md": f"{radius_md}px",
        "--radius-lg": f"{radius_lg}px",
        "--spacing-sm": f"{spacing_sm}px",
        "--spacing-md": f"{spacing_md}px",
        "--spacing-lg": f"{spacing_lg}px",
        "--display-min": _scaled_size(3.0, heading_scale),
        "--display-max": _scaled_size(5.8, heading_scale),
        "--h1-min": _scaled_size(2.6, heading_scale),
        "--h1-max": _scaled_size(4.6, heading_scale),
        "--h2-min": _scaled_size(2.0, heading_scale),
        "--h2-max": _scaled_size(3.3, heading_scale),
        "--h3-min": _scaled_size(1.35, heading_scale),
        "--h3-max": _scaled_size(2.05, heading_scale),
    }
