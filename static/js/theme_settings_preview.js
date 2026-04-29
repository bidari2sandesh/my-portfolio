(function () {
  const form = document.querySelector("[data-theme-settings]");
  if (!form) {
    return;
  }

  const root = document.documentElement;
  const defaultsNode = document.getElementById("theme-defaults-data");
  const currentNode = document.getElementById("theme-current-data");
  const defaults = defaultsNode ? JSON.parse(defaultsNode.textContent || "{}") : {};
  const currentTheme = currentNode ? JSON.parse(currentNode.textContent || "{}") : {};
  const themeInputs = Array.from(form.querySelectorAll("[data-theme-field]"));
  const resetButton = form.querySelector("[data-reset-theme-preview]");
  const presetForm = document.querySelector("[data-theme-preset-form]");
  const presetSnapshotInput =
    presetForm?.querySelector('input[name$="theme_snapshot"]') || null;
  const activeThemeName = form.dataset.themeActiveName || "Custom Live Theme";
  const saveStateNode = form.querySelector("[data-theme-save-state]");
  const bannerTitleNode = form.querySelector("[data-theme-banner-title]");
  const dirtyIndicators = Array.from(
    document.querySelectorAll("[data-theme-dirty-indicator], [data-theme-inline-dirty]")
  );
  const activeLabelNodes = Array.from(document.querySelectorAll("[data-theme-active-label]"));
  const activePaletteNodes = Array.from(
    document.querySelectorAll("[data-theme-active-palette] .theme-mini-swatch")
  );

  const colorInputs = new Map();
  const hexInputs = new Map();
  const valueLabels = new Map();
  const swatches = new Map();

  const safeTextColor = "#1f172a";
  const white = "#ffffff";
  const black = "#0f172a";
  const hexPattern = /^#?(?:[0-9a-f]{3}|[0-9a-f]{6})$/i;

  let isDirty = false;
  let isSubmitting = false;
  let initialFormState = "";

  const readValue = (name) => {
    const input = themeInputs.find((field) => field.dataset.themeField === name);
    if (!input) {
      return defaults[name];
    }
    return input.value;
  };

  const isValidHex = (value) => hexPattern.test(String(value || "").trim());

  const normalizeHex = (value, fallback) => {
    const candidate = String(value || "").trim();
    if (!isValidHex(candidate)) {
      return fallback;
    }
    const hex = candidate.replace("#", "");
    if (hex.length === 3) {
      return `#${hex
        .split("")
        .map((character) => `${character}${character}`)
        .join("")
        .toLowerCase()}`;
    }
    return `#${hex.toLowerCase()}`;
  };

  const hexToRgb = (value) => {
    const normalized = normalizeHex(value, black).slice(1);
    return [0, 2, 4].map((index) => Number.parseInt(normalized.slice(index, index + 2), 16));
  };

  const rgbToHex = (rgb) =>
    `#${rgb
      .map((channel) =>
        Math.max(0, Math.min(Math.round(channel), 255)).toString(16).padStart(2, "0")
      )
      .join("")}`;

  const rgbTriplet = (value) => hexToRgb(value).join(" ");

  const rgba = (value, alpha) => {
    const [red, green, blue] = hexToRgb(value);
    const normalizedAlpha = Math.max(0, Math.min(Number(alpha) || 0, 1));
    return `rgba(${red}, ${green}, ${blue}, ${normalizedAlpha.toFixed(3)})`;
  };

  const mixHex = (first, second, weight) => {
    const safeWeight = Math.max(0, Math.min(Number(weight) || 0, 1));
    const firstRgb = hexToRgb(first);
    const secondRgb = hexToRgb(second);
    return rgbToHex(
      firstRgb.map((channel, index) => (channel * (1 - safeWeight)) + (secondRgb[index] * safeWeight))
    );
  };

  const lighten = (value, amount) => mixHex(value, white, amount);
  const darken = (value, amount) => mixHex(value, "#000000", amount);

  const relativeLuminance = (value) => {
    const normalizeChannel = (channel) => {
      const normalized = channel / 255;
      if (normalized <= 0.03928) {
        return normalized / 12.92;
      }
      return ((normalized + 0.055) / 1.055) ** 2.4;
    };

    const [red, green, blue] = hexToRgb(value);
    return (
      0.2126 * normalizeChannel(red) +
      0.7152 * normalizeChannel(green) +
      0.0722 * normalizeChannel(blue)
    );
  };

  const contrastRatio = (first, second) => {
    const firstLuminance = relativeLuminance(first);
    const secondLuminance = relativeLuminance(second);
    const lighter = Math.max(firstLuminance, secondLuminance);
    const darker = Math.min(firstLuminance, secondLuminance);
    return (lighter + 0.05) / (darker + 0.05);
  };

  const bestTextColor = (background) =>
    contrastRatio(background, white) >= contrastRatio(background, safeTextColor) ? white : safeTextColor;

  const safeReadableColor = (foreground, background, minimumRatio, fallback) => {
    const normalizedBackground = normalizeHex(background, white);
    let normalizedForeground = normalizeHex(
      foreground,
      normalizeHex(fallback, bestTextColor(normalizedBackground))
    );
    let target = normalizeHex(fallback, bestTextColor(normalizedBackground));

    if (contrastRatio(normalizedForeground, normalizedBackground) >= minimumRatio) {
      return normalizedForeground;
    }
    if (contrastRatio(target, normalizedBackground) < minimumRatio) {
      target = bestTextColor(normalizedBackground);
    }
    if (target === normalizedForeground) {
      return target;
    }

    for (const step of [0.12, 0.24, 0.36, 0.48, 0.6, 0.72, 0.84, 1]) {
      const candidate = mixHex(normalizedForeground, target, step);
      if (contrastRatio(candidate, normalizedBackground) >= minimumRatio) {
        return candidate;
      }
    }
    return target;
  };

  const interactionColor = (value, amount) => {
    if (relativeLuminance(value) >= 0.54) {
      return darken(value, amount);
    }
    return lighten(value, Math.max(amount * 0.72, 0.08));
  };

  const normalizeInteger = (value, fallback, min, max) => {
    const numericValue = Number.parseInt(value, 10);
    if (Number.isNaN(numericValue)) {
      return fallback;
    }
    return Math.max(min, Math.min(max, numericValue));
  };

  const normalizeFloat = (value, fallback, min, max) => {
    const numericValue = Number.parseFloat(value);
    if (Number.isNaN(numericValue)) {
      return fallback;
    }
    return Math.max(min, Math.min(max, Number(numericValue.toFixed(2))));
  };

  const scaledSize = (value, scale) => `${(value * scale).toFixed(3)}rem`;

  const fontStacks = {
    "Cormorant Garamond": '"Cormorant Garamond", Georgia, serif',
    "Playfair Display": '"Playfair Display", Georgia, serif',
    "Libre Baskerville": '"Libre Baskerville", Georgia, serif',
    Lora: '"Lora", Georgia, serif',
    Merriweather: '"Merriweather", Georgia, serif',
    Manrope: '"Manrope", "Segoe UI", sans-serif',
    Inter: '"Inter", "Segoe UI", sans-serif',
    "DM Sans": '"DM Sans", "Segoe UI", sans-serif',
    Poppins: '"Poppins", "Segoe UI", sans-serif',
    Montserrat: '"Montserrat", "Segoe UI", sans-serif',
    "Source Sans 3": '"Source Sans 3", "Segoe UI", sans-serif',
    "Work Sans": '"Work Sans", "Segoe UI", sans-serif',
    "Nunito Sans": '"Nunito Sans", "Segoe UI", sans-serif',
  };

  const fontStack = (fontName, fallback) => fontStacks[fontName] || fontStacks[fallback];

  const buildConfig = () => ({
    primary_color: normalizeHex(readValue("primary_color"), defaults.primary_color || "#0b1a3a"),
    secondary_color: normalizeHex(readValue("secondary_color"), defaults.secondary_color || "#1c1518"),
    accent_color: normalizeHex(readValue("accent_color"), defaults.accent_color || "#d4af37"),
    background_color: normalizeHex(readValue("background_color"), defaults.background_color || "#fdf6f0"),
    surface_color: normalizeHex(readValue("surface_color"), defaults.surface_color || "#ffffff"),
    border_color: normalizeHex(readValue("border_color"), defaults.border_color || "#e8d9c8"),
    text_primary_color: normalizeHex(readValue("text_primary_color"), defaults.text_primary_color || "#2b1d23"),
    text_secondary_color: normalizeHex(
      readValue("text_secondary_color"),
      defaults.text_secondary_color || "#7a626c"
    ),
    success_color: normalizeHex(readValue("success_color"), defaults.success_color || "#2f9e6f"),
    warning_color: normalizeHex(readValue("warning_color"), defaults.warning_color || "#c48a2a"),
    danger_color: normalizeHex(readValue("danger_color"), defaults.danger_color || "#c94f5c"),
    info_color: normalizeHex(readValue("info_color"), defaults.info_color || "#4c7ec0"),
    link_color: normalizeHex(readValue("link_color"), defaults.link_color || "#c06a8a"),
    hover_color: normalizeHex(readValue("hover_color"), defaults.hover_color || "#d48aa5"),
    sidebar_color: normalizeHex(readValue("sidebar_color"), defaults.sidebar_color || "#fdf7f3"),
    navbar_color: normalizeHex(readValue("navbar_color"), defaults.navbar_color || "#fffaf6"),
    footer_color: normalizeHex(readValue("footer_color"), defaults.footer_color || "#1a1116"),
    button_color: normalizeHex(readValue("button_color"), defaults.button_color || "#d4af37"),
    button_text_color: normalizeHex(
      readValue("button_text_color"),
      defaults.button_text_color || "#ffffff"
    ),
    input_background_color: normalizeHex(
      readValue("input_background_color"),
      defaults.input_background_color || "#ffffff"
    ),
    input_border_color: normalizeHex(
      readValue("input_border_color"),
      defaults.input_border_color || "#e3d2c9"
    ),
    input_focus_color: normalizeHex(
      readValue("input_focus_color"),
      defaults.input_focus_color || "#d4af37"
    ),
    heading_font_family: readValue("heading_font_family") || defaults.heading_font_family || "Cormorant Garamond",
    body_font_family: readValue("body_font_family") || defaults.body_font_family || "Manrope",
    button_font_family: readValue("button_font_family") || defaults.button_font_family || "Manrope",
    menu_font_family: readValue("menu_font_family") || defaults.menu_font_family || "DM Sans",
    form_font_family: readValue("form_font_family") || defaults.form_font_family || "Manrope",
    base_font_size: normalizeInteger(readValue("base_font_size"), Number(defaults.base_font_size) || 16, 14, 22),
    container_width: normalizeInteger(
      readValue("container_width"),
      Number(defaults.container_width) || 1280,
      960,
      1680
    ),
    section_spacing: normalizeInteger(
      readValue("section_spacing"),
      Number(defaults.section_spacing) || 72,
      36,
      140
    ),
    button_radius: normalizeInteger(readValue("button_radius"), Number(defaults.button_radius) || 12, 0, 40),
    heading_size_scale: normalizeFloat(
      readValue("heading_size_scale"),
      Number(defaults.heading_size_scale) || 1,
      0.8,
      1.6
    ),
    line_height: normalizeFloat(readValue("line_height"), Number(defaults.line_height) || 1.65, 1.2, 2.1),
    heading_font_weight: normalizeInteger(
      readValue("heading_font_weight"),
      Number(defaults.heading_font_weight) || 700,
      400,
      900
    ),
    body_font_weight: normalizeInteger(
      readValue("body_font_weight"),
      Number(defaults.body_font_weight) || 500,
      300,
      800
    ),
  });

  const buildTokens = (config) => {
    const textPrimary = safeReadableColor(config.text_primary_color, config.background_color, 7, safeTextColor);
    const textSecondary = safeReadableColor(
      config.text_secondary_color,
      config.background_color,
      4.5,
      mixHex(textPrimary, config.background_color, 0.46)
    );
    const textMuted = safeReadableColor(
      mixHex(textSecondary, config.background_color, 0.18),
      config.background_color,
      3.6,
      mixHex(textPrimary, config.background_color, 0.58)
    );
    const linkColor = safeReadableColor(config.link_color, config.background_color, 4.5, config.primary_color);
    const buttonText = safeReadableColor(
      config.button_text_color,
      config.button_color,
      4.5,
      bestTextColor(config.button_color)
    );
    const surfaceText = safeReadableColor(textPrimary, config.surface_color, 7, safeTextColor);
    const surfaceTextSecondary = safeReadableColor(
      textSecondary,
      config.surface_color,
      4.5,
      mixHex(surfaceText, config.surface_color, 0.42)
    );
    const inputText = safeReadableColor(surfaceText, config.input_background_color, 7, surfaceText);
    const sidebarText = safeReadableColor(textPrimary, config.sidebar_color, 7, bestTextColor(config.sidebar_color));
    const navbarText = safeReadableColor(textPrimary, config.navbar_color, 7, bestTextColor(config.navbar_color));
    const footerText = safeReadableColor(textPrimary, config.footer_color, 7, bestTextColor(config.footer_color));
    const headingScale = config.heading_size_scale;
    const headingFont = fontStack(config.heading_font_family, "Cormorant Garamond");
    const bodyFont = fontStack(config.body_font_family, "Manrope");
    const buttonFont = fontStack(config.button_font_family, "Manrope");
    const menuFont = fontStack(config.menu_font_family, "DM Sans");
    const formFont = fontStack(config.form_font_family, "Manrope");
    const spacingMd = Math.max(12, Math.round(config.section_spacing / 4));
    const spacingSm = Math.max(8, Math.round(spacingMd * 0.66));
    const spacingLg = Math.max(spacingMd + 8, Math.round(config.section_spacing * 0.5));
    const radiusSm = Math.max(6, Math.round(config.button_radius * 0.75) + 4);
    const radiusMd = config.button_radius + 8;
    const radiusLg = config.button_radius + 16;

    return {
      "--primary-color": config.primary_color,
      "--secondary-color": config.secondary_color,
      "--accent-color": config.accent_color,
      "--background-color": config.background_color,
      "--surface-color": config.surface_color,
      "--border-color": config.border_color,
      "--text-primary": textPrimary,
      "--text-secondary": textSecondary,
      "--text-muted": textMuted,
      "--success-color": config.success_color,
      "--warning-color": config.warning_color,
      "--danger-color": config.danger_color,
      "--info-color": config.info_color,
      "--link-color": linkColor,
      "--hover-color": config.hover_color,
      "--sidebar-color": config.sidebar_color,
      "--navbar-color": config.navbar_color,
      "--footer-color": config.footer_color,
      "--button-color": config.button_color,
      "--button-text-color": buttonText,
      "--button-bg": config.button_color,
      "--button-text": buttonText,
      "--input-background-color": config.input_background_color,
      "--input-border-color": config.input_border_color,
      "--input-focus-color": config.input_focus_color,
      "--input-bg": config.input_background_color,
      "--input-border": config.input_border_color,
      "--primary-color-rgb": rgbTriplet(config.primary_color),
      "--secondary-color-rgb": rgbTriplet(config.secondary_color),
      "--accent-color-rgb": rgbTriplet(config.accent_color),
      "--background-color-rgb": rgbTriplet(config.background_color),
      "--surface-color-rgb": rgbTriplet(config.surface_color),
      "--button-color-rgb": rgbTriplet(config.button_color),
      "--sidebar-color-rgb": rgbTriplet(config.sidebar_color),
      "--navbar-color-rgb": rgbTriplet(config.navbar_color),
      "--footer-color-rgb": rgbTriplet(config.footer_color),
      "--success-color-rgb": rgbTriplet(config.success_color),
      "--warning-color-rgb": rgbTriplet(config.warning_color),
      "--danger-color-rgb": rgbTriplet(config.danger_color),
      "--info-color-rgb": rgbTriplet(config.info_color),
      "--color-primary": config.primary_color,
      "--color-primary-dark": darken(config.primary_color, 0.18),
      "--color-primary-light": lighten(config.primary_color, 0.36),
      "--color-secondary": config.secondary_color,
      "--color-secondary-dark": darken(config.secondary_color, 0.18),
      "--color-secondary-light": lighten(config.secondary_color, 0.34),
      "--color-bg-soft": mixHex(config.background_color, config.primary_color, 0.08),
      "--color-bg-blush": mixHex(config.background_color, config.accent_color, 0.12),
      "--color-surface": config.surface_color,
      "--color-text": textPrimary,
      "--color-text-secondary": textSecondary,
      "--color-text-muted": textMuted,
      "--color-border": config.border_color,
      "--bg": config.background_color,
      "--bg-soft": mixHex(config.background_color, config.primary_color, 0.08),
      "--surface": config.surface_color,
      "--surface-strong": config.surface_color,
      "--surface-muted": mixHex(config.surface_color, config.accent_color, 0.08),
      "--surface-tint": mixHex(config.surface_color, config.primary_color, 0.08),
      "--surface-dark": darken(config.secondary_color, 0.16),
      "--ink": surfaceText,
      "--ink-soft": surfaceTextSecondary,
      "--muted": textMuted,
      "--line": rgba(config.border_color, 0.48),
      "--line-strong": rgba(config.border_color, 0.78),
      "--primary": config.primary_color,
      "--primary-strong": darken(config.primary_color, 0.18),
      "--primary-hover": interactionColor(config.primary_color, 0.12),
      "--primary-active": interactionColor(config.primary_color, 0.2),
      "--primary-soft": rgba(config.primary_color, 0.12),
      "--primary-soft-strong": rgba(config.primary_color, 0.18),
      "--primary-contrast": bestTextColor(config.primary_color),
      "--primary-gradient-start": lighten(config.primary_color, 0.16),
      "--primary-gradient-end": darken(config.primary_color, 0.12),
      "--secondary-hover": interactionColor(config.secondary_color, 0.12),
      "--secondary-active": interactionColor(config.secondary_color, 0.2),
      "--secondary-soft": rgba(config.secondary_color, 0.1),
      "--secondary-soft-strong": rgba(config.secondary_color, 0.18),
      "--secondary-contrast": bestTextColor(config.secondary_color),
      "--accent": config.accent_color,
      "--accent-strong": darken(config.accent_color, 0.12),
      "--accent-hover": interactionColor(config.accent_color, 0.12),
      "--accent-soft": rgba(config.accent_color, 0.16),
      "--gold": lighten(config.accent_color, 0.24),
      "--gold-soft": rgba(config.accent_color, 0.2),
      "--focus-ring": rgba(config.input_focus_color, 0.18),
      "--focus-ring-strong": rgba(config.input_focus_color, 0.3),
      "--selection-bg": config.primary_color,
      "--selection-fg": bestTextColor(config.primary_color),
      "--button-hover": interactionColor(config.button_color, 0.14),
      "--button-active": interactionColor(config.button_color, 0.22),
      "--button-border": mixHex(config.button_color, config.border_color, 0.42),
      "--button-shadow": `0 18px 36px ${rgba(config.button_color, 0.22)}`,
      "--link-hover-color": safeReadableColor(
        config.hover_color,
        config.background_color,
        4.5,
        interactionColor(linkColor, 0.12)
      ),
      "--sidebar-text": sidebarText,
      "--sidebar-muted": safeReadableColor(
        mixHex(sidebarText, config.sidebar_color, 0.42),
        config.sidebar_color,
        4.5,
        sidebarText
      ),
      "--sidebar-hover": mixHex(config.sidebar_color, config.primary_color, 0.12),
      "--navbar-text": navbarText,
      "--navbar-border": mixHex(config.navbar_color, config.border_color, 0.52),
      "--footer-text": footerText,
      "--footer-muted": safeReadableColor(
        mixHex(footerText, config.footer_color, 0.36),
        config.footer_color,
        4.5,
        footerText
      ),
      "--footer-border": mixHex(config.footer_color, footerText, 0.24),
      "--surface-text": surfaceText,
      "--surface-text-secondary": surfaceTextSecondary,
      "--input-text-color": inputText,
      "--input-placeholder-color": safeReadableColor(
        mixHex(inputText, config.input_background_color, 0.38),
        config.input_background_color,
        3.2,
        inputText
      ),
      "--success-soft": rgba(config.success_color, 0.12),
      "--warning-soft": rgba(config.warning_color, 0.12),
      "--danger-soft": rgba(config.danger_color, 0.12),
      "--info-soft": rgba(config.info_color, 0.12),
      "--chart-color": config.primary_color,
      "--chart-accent": config.accent_color,
      "--chart-secondary": config.secondary_color,
      "--shadow-xs": `0 12px 30px ${rgba(config.primary_color, 0.06)}`,
      "--shadow-sm": `0 22px 56px ${rgba(config.primary_color, 0.12)}`,
      "--shadow-md": `0 28px 72px ${rgba(config.primary_color, 0.16)}`,
      "--shadow-lg": `0 34px 84px ${rgba(config.primary_color, 0.2)}`,
      "--admin-bg": config.background_color,
      "--admin-surface": config.surface_color,
      "--admin-surface-strong": config.surface_color,
      "--admin-panel": mixHex(config.surface_color, config.primary_color, 0.08),
      "--admin-hover": rgba(config.primary_color, 0.08),
      "--admin-border": rgba(config.border_color, 0.66),
      "--admin-text": surfaceText,
      "--admin-muted": surfaceTextSecondary,
      "--admin-primary": config.primary_color,
      "--admin-primary-strong": darken(config.primary_color, 0.18),
      "--admin-gold": lighten(config.accent_color, 0.24),
      "--admin-danger": config.danger_color,
      "--admin-success": config.success_color,
      "--admin-shadow": `0 28px 72px ${rgba(config.primary_color, 0.16)}`,
      "--heading-font": headingFont,
      "--body-font": bodyFont,
      "--button-font": buttonFont,
      "--menu-font": menuFont,
      "--form-font": formFont,
      "--font-heading": headingFont,
      "--font-body": bodyFont,
      "--font-button": buttonFont,
      "--font-menu": menuFont,
      "--font-form": formFont,
      "--base-font-size": `${config.base_font_size}px`,
      "--line-height": `${config.line_height}`,
      "--heading-scale": `${headingScale}`,
      "--heading-weight": `${config.heading_font_weight}`,
      "--body-weight": `${config.body_font_weight}`,
      "--container-width": `${config.container_width}px`,
      "--section-spacing": `${config.section_spacing}px`,
      "--button-radius": `${config.button_radius}px`,
      "--radius-sm": `${radiusSm}px`,
      "--radius-md": `${radiusMd}px`,
      "--radius-lg": `${radiusLg}px`,
      "--spacing-sm": `${spacingSm}px`,
      "--spacing-md": `${spacingMd}px`,
      "--spacing-lg": `${spacingLg}px`,
      "--display-min": scaledSize(3.0, headingScale),
      "--display-max": scaledSize(5.8, headingScale),
      "--h1-min": scaledSize(2.6, headingScale),
      "--h1-max": scaledSize(4.6, headingScale),
      "--h2-min": scaledSize(2.0, headingScale),
      "--h2-max": scaledSize(3.3, headingScale),
      "--h3-min": scaledSize(1.35, headingScale),
      "--h3-max": scaledSize(2.05, headingScale),
    };
  };

  const serializeFormState = (targetForm) => {
    const state = {};

    Array.from(targetForm.elements).forEach((element) => {
      if (!element.name || element.disabled) {
        return;
      }
      if (element.name === "csrfmiddlewaretoken") {
        return;
      }

      if (element.type === "file") {
        state[element.name] = Array.from(element.files || [])
          .map((file) => `${file.name}:${file.size}`)
          .join("|");
        return;
      }

      if (element.type === "checkbox") {
        state[element.name] = element.checked ? "1" : "0";
        return;
      }

      if (element.type === "radio") {
        if (!(element.name in state)) {
          state[element.name] = "";
        }
        if (element.checked) {
          state[element.name] = element.value;
        }
        return;
      }

      if (element.tagName === "SELECT" && element.multiple) {
        state[element.name] = Array.from(element.selectedOptions)
          .map((option) => option.value)
          .join("|");
        return;
      }

      state[element.name] = String(element.value || "").trim();
    });

    return JSON.stringify(state);
  };

  const syncColorWidgets = (fieldName, value) => {
    const normalizedValue = normalizeHex(value, defaults[fieldName] || "#000000");
    const colorInput = colorInputs.get(fieldName);
    const hexInput = hexInputs.get(fieldName);
    const valueLabel = valueLabels.get(fieldName);
    const swatch = swatches.get(fieldName);

    if (colorInput && colorInput.value.toLowerCase() !== normalizedValue.toLowerCase()) {
      colorInput.value = normalizedValue;
    }
    if (hexInput && hexInput.value.toLowerCase() !== normalizedValue.toLowerCase()) {
      hexInput.value = normalizedValue.toUpperCase();
    }
    if (valueLabel) {
      valueLabel.textContent = normalizedValue.toUpperCase();
    }
    if (swatch) {
      swatch.style.background = normalizedValue;
    }
  };

  const syncPresetSnapshot = (config) => {
    if (!presetSnapshotInput) {
      return;
    }
    presetSnapshotInput.value = JSON.stringify(config);
  };

  const updateActivePalette = (config) => {
    const colors = [
      config.primary_color,
      config.secondary_color,
      config.accent_color,
      config.surface_color,
      config.background_color,
    ];

    activePaletteNodes.forEach((node, index) => {
      node.style.setProperty("--theme-swatch", colors[index] || colors[0] || currentTheme.primary_color || "#0b1a3a");
    });
  };

  const setDirtyState = (nextDirty) => {
    isDirty = Boolean(nextDirty);
    dirtyIndicators.forEach((node) => {
      node.hidden = !isDirty;
    });

    if (saveStateNode) {
      saveStateNode.textContent = isDirty ? "Previewing unsaved changes" : "All changes saved";
    }
    if (bannerTitleNode) {
      bannerTitleNode.textContent = isDirty ? "Previewing unsaved theme" : activeThemeName;
    }
    activeLabelNodes.forEach((node) => {
      node.textContent = activeThemeName;
    });
  };

  const refreshDirtyState = () => {
    setDirtyState(serializeFormState(form) !== initialFormState);
  };

  const applyThemePreview = () => {
    const config = buildConfig();
    const tokens = buildTokens(config);

    Object.entries(tokens).forEach(([name, value]) => {
      root.style.setProperty(name, value);
    });

    Object.entries(config).forEach(([fieldName, value]) => {
      if (typeof value === "string" && value.startsWith("#")) {
        syncColorWidgets(fieldName, value);
      }
    });

    syncPresetSnapshot(config);
    updateActivePalette(config);
    refreshDirtyState();
  };

  const setButtonLoadingState = (button, isLoading) => {
    if (!button) {
      return;
    }
    const defaultLabel = button.dataset.defaultLabel || button.textContent.trim();
    button.dataset.defaultLabel = defaultLabel;
    button.textContent = isLoading ? button.dataset.loadingLabel || defaultLabel : defaultLabel;
    button.disabled = isLoading || button.hasAttribute("disabled");
  };

  form.querySelectorAll("[data-theme-color-input]").forEach((input) => {
    colorInputs.set(input.dataset.themeField, input);
    ["input", "change"].forEach((eventName) => {
      input.addEventListener(eventName, () => {
        syncColorWidgets(input.dataset.themeField, input.value);
        applyThemePreview();
      });
    });
  });

  form.querySelectorAll("[data-theme-hex-proxy]").forEach((input) => {
    hexInputs.set(input.dataset.themeHexProxy, input);
    ["input", "change", "blur"].forEach((eventName) => {
      input.addEventListener(eventName, () => {
        const normalizedValue = normalizeHex(
          input.value,
          defaults[input.dataset.themeHexProxy] || "#000000"
        );
        const colorInput = colorInputs.get(input.dataset.themeHexProxy);
        if (colorInput) {
          colorInput.value = normalizedValue;
        }
        syncColorWidgets(input.dataset.themeHexProxy, normalizedValue);
        applyThemePreview();
      });
    });
  });

  form.querySelectorAll("[data-theme-value]").forEach((node) => {
    valueLabels.set(node.dataset.themeValue, node);
  });

  form.querySelectorAll("[data-theme-swatch]").forEach((node) => {
    swatches.set(node.dataset.themeSwatch, node);
  });

  themeInputs.forEach((input) => {
    if (input.dataset.themeColorInput === "true") {
      return;
    }

    ["input", "change"].forEach((eventName) => {
      input.addEventListener(eventName, applyThemePreview);
    });
  });

  resetButton?.addEventListener("click", () => {
    themeInputs.forEach((input) => {
      const fieldName = input.dataset.themeField;
      if (!fieldName || !(fieldName in defaults)) {
        return;
      }
      input.value = defaults[fieldName];
    });
    hexInputs.forEach((input, fieldName) => {
      input.value = String(defaults[fieldName] || "").toUpperCase();
    });
    applyThemePreview();
  });

  document.querySelectorAll("form").forEach((targetForm) => {
    const submitButtons = Array.from(targetForm.querySelectorAll("[data-theme-submit]"));
    if (!submitButtons.length) {
      return;
    }

    targetForm.addEventListener("submit", (event) => {
      const submitter = event.submitter || submitButtons[0];
      isSubmitting = true;

      submitButtons.forEach((button) => {
        if (button === submitter) {
          setButtonLoadingState(button, true);
          return;
        }
        button.disabled = true;
      });

      if (targetForm === form) {
        setDirtyState(false);
        if (saveStateNode) {
          saveStateNode.textContent = submitter?.dataset.loadingLabel || "Saving changes...";
        }
      }
    });
  });

  window.addEventListener("beforeunload", (event) => {
    if (!isDirty || isSubmitting) {
      return;
    }
    event.preventDefault();
    event.returnValue = "";
  });

  if (form.querySelector(".field-error") && !document.querySelector("[data-toast]") && window.siteUI?.toast) {
    window.siteUI.toast("Please review the highlighted theme settings before saving.", "error");
  }

  initialFormState = serializeFormState(form);
  syncPresetSnapshot(buildConfig());
  applyThemePreview();
  initialFormState = serializeFormState(form);
  setDirtyState(false);
})();
