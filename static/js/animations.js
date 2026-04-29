(function () {
  const body = document.body;
  const root = document.documentElement;
  const prefersReducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const prefersCoarsePointer = window.matchMedia("(pointer: coarse)").matches;
  const prefersFinePointer = window.matchMedia("(pointer: fine)").matches;
  const PETAL_STORAGE_KEY = "site-petals-enabled";
  const toastHost =
    document.querySelector(".toast-stack--dashboard") ||
    document.querySelector(".toast-stack") ||
    null;
  const clamp = (value, min, max) => Math.min(Math.max(value, min), max);
  const randomBetween = (min, max) => min + Math.random() * (max - min);
  const petalPalette = [
    {
      fill: "#f9a8d4",
      edge: "rgba(225, 29, 72, 0.22)",
      highlight: "rgba(255, 255, 255, 0.72)",
      vein: "rgba(255, 255, 255, 0.3)",
    },
    {
      fill: "#e11d48",
      edge: "rgba(136, 19, 55, 0.28)",
      highlight: "rgba(255, 228, 238, 0.44)",
      vein: "rgba(255, 240, 245, 0.22)",
    },
    {
      fill: "#fce7f3",
      edge: "rgba(225, 29, 72, 0.12)",
      highlight: "rgba(255, 255, 255, 0.92)",
      vein: "rgba(225, 29, 72, 0.14)",
    },
  ];
  const petalShapes =
    typeof window.Path2D === "function"
      ? [
          new window.Path2D("M0 -11C6 -10.5 10 -4 9 2C8 8 3 13 0 16C-3 13 -8 8 -9 2C-10 -4 -6 -10.5 0 -11Z"),
          new window.Path2D("M0 -12C5 -12 9 -5.5 8 1.5C7 8 2 12.5 0 15C-2 12.5 -7 8 -8 1.5C-9 -5.5 -5 -12 0 -12Z"),
          new window.Path2D("M0 -10C6 -11 10 -5 10 0C10 7 5 12 0 15C-5 12 -10 7 -10 0C-10 -5 -6 -11 0 -10Z"),
        ]
      : [];

  class FallingPetalField {
    constructor(host) {
      this.host = host;
      this.variant = host.dataset.petalVariant || "romantic";
      this.count = Number.parseInt(host.dataset.petalCount || "20", 10);
      this.mobileCount = Number.parseInt(host.dataset.petalMobileCount || "10", 10);
      this.scale = Number.parseFloat(host.dataset.petalScale || "1");
      this.petals = [];
      this.wind = 0;
      this.windTarget = 0;
      this.nextGust = 0;
      this.width = 0;
      this.height = 0;
      this.dpr = 1;
      this.running = false;
      this.raf = null;
      this.lastTime = 0;
      this.canvas = document.createElement("canvas");
      this.canvas.className = "petal-layer__canvas";
      this.host.appendChild(this.canvas);
      this.ctx = this.canvas.getContext("2d", { alpha: true });
      if (!this.ctx) {
        return;
      }
      this.frame = this.frame.bind(this);
      this.handleResize = () => this.resize();
      this.resize();
      window.addEventListener("resize", this.handleResize, { passive: true });
    }

    preferredCount() {
      const compactViewport = window.innerWidth <= 720 || prefersCoarsePointer;
      return compactViewport ? this.mobileCount : this.count;
    }

    resize() {
      if (!this.ctx) {
        return;
      }
      this.width = window.innerWidth;
      this.height = window.innerHeight;
      this.dpr = Math.min(window.devicePixelRatio || 1, 2);
      this.canvas.width = Math.max(1, Math.round(this.width * this.dpr));
      this.canvas.height = Math.max(1, Math.round(this.height * this.dpr));
      this.canvas.style.width = `${this.width}px`;
      this.canvas.style.height = `${this.height}px`;
      this.ctx.setTransform(this.dpr, 0, 0, this.dpr, 0, 0);
      this.syncPetals();
    }

    syncPetals() {
      const targetCount = this.preferredCount();
      while (this.petals.length < targetCount) {
        this.petals.push(this.createPetal(true));
      }
      if (this.petals.length > targetCount) {
        this.petals.length = targetCount;
      }
    }

    createPetal(initial) {
      const petal = {};
      this.resetPetal(petal, initial);
      return petal;
    }

    resetPetal(petal, initial = false) {
      const variantScale = this.variant === "subtle" ? 0.82 : 1;
      const depth = randomBetween(0.72, 1.28) * variantScale;
      const largerPetal = Math.random() < 0.12 ? 1.36 : 1;
      const palette = petalPalette[Math.floor(Math.random() * petalPalette.length)];

      petal.shape = petalShapes[Math.floor(Math.random() * petalShapes.length)] || null;
      petal.size = randomBetween(12, 28) * depth * largerPetal * this.scale;
      petal.x = randomBetween(-60, this.width + 60);
      petal.y = initial ? randomBetween(-this.height, this.height * 0.85) : randomBetween(-this.height * 0.3, -24);
      petal.life = initial ? randomBetween(0.3, 3.4) : 0;
      petal.speed = randomBetween(28, 58) * depth * variantScale;
      petal.horizontalVelocity = randomBetween(-8, 8) * variantScale;
      petal.drift = randomBetween(10, 36) * depth * variantScale;
      petal.swaySpeed = randomBetween(0.45, 1.08);
      petal.phase = randomBetween(0, Math.PI * 2);
      petal.rotation = randomBetween(0, Math.PI * 2);
      petal.rotationSpeed = randomBetween(-0.55, 0.55) * variantScale;
      petal.opacity = randomBetween(0.42, 0.88) * (this.variant === "subtle" ? 0.74 : 1);
      petal.blur = Math.random() < 0.24 ? randomBetween(0.3, 1.45) : 0;
      petal.windFactor = randomBetween(0.6, 1.4);
      petal.color = palette.fill;
      petal.edge = palette.edge;
      petal.highlight = palette.highlight;
      petal.vein = palette.vein;
    }

    update(deltaTime, time) {
      if (time >= this.nextGust) {
        this.windTarget = randomBetween(-10, 10) * (this.variant === "subtle" ? 0.55 : 1);
        this.nextGust = time + randomBetween(2.6, 5.3);
      }

      this.wind += (this.windTarget - this.wind) * deltaTime * 0.65;

      this.petals.forEach((petal) => {
        petal.life += deltaTime;
        petal.y += petal.speed * deltaTime;
        petal.x += (petal.horizontalVelocity + this.wind * petal.windFactor) * deltaTime;
        petal.rotation += petal.rotationSpeed * deltaTime;

        if (
          petal.y - petal.size > this.height + 48 ||
          petal.x < -100 ||
          petal.x > this.width + 100
        ) {
          this.resetPetal(petal);
        }
      });
    }

    drawPetal(petal) {
      if (!this.ctx || !petal.shape) {
        return;
      }

      const wave = Math.sin(petal.life * petal.swaySpeed + petal.phase) * petal.drift;
      const x = petal.x + wave;
      const fadeIn = Math.min(petal.life / 1.1, 1);
      const fadeOutStart = this.height * 0.82;
      const fadeOut = petal.y <= fadeOutStart ? 1 : 1 - (petal.y - fadeOutStart) / (this.height * 0.24);
      const opacity = petal.opacity * fadeIn * clamp(fadeOut, 0, 1);

      if (opacity <= 0.01) {
        return;
      }

      this.ctx.save();
      if ("filter" in this.ctx && petal.blur > 0.1) {
        this.ctx.filter = `blur(${petal.blur}px)`;
      }
      this.ctx.translate(x, petal.y);
      this.ctx.rotate(petal.rotation + wave * 0.015);
      this.ctx.scale(petal.size / 24, petal.size / 24);
      this.ctx.globalAlpha = opacity;
      this.ctx.fillStyle = petal.color;
      this.ctx.fill(petal.shape);
      this.ctx.lineWidth = 0.9;
      this.ctx.strokeStyle = petal.edge;
      this.ctx.stroke(petal.shape);

      this.ctx.globalAlpha = opacity * 0.2;
      this.ctx.fillStyle = petal.highlight;
      this.ctx.beginPath();
      this.ctx.ellipse(-1.4, -2.4, 4.6, 8.4, -0.44, 0, Math.PI * 2);
      this.ctx.fill();

      this.ctx.globalAlpha = opacity * 0.18;
      this.ctx.strokeStyle = petal.vein;
      this.ctx.lineWidth = 0.78;
      this.ctx.beginPath();
      this.ctx.moveTo(-0.5, -8.6);
      this.ctx.quadraticCurveTo(1.2, 0.5, -0.1, 10.8);
      this.ctx.stroke();
      this.ctx.restore();
    }

    draw() {
      if (!this.ctx) {
        return;
      }
      this.ctx.clearRect(0, 0, this.width, this.height);
      this.petals
        .slice()
        .sort((left, right) => left.size - right.size)
        .forEach((petal) => this.drawPetal(petal));
      if ("filter" in this.ctx) {
        this.ctx.filter = "none";
      }
    }

    frame(time) {
      if (!this.running) {
        return;
      }
      if (!this.lastTime) {
        this.lastTime = time;
      }
      const deltaTime = Math.min((time - this.lastTime) / 1000, 0.034);
      this.lastTime = time;
      this.update(deltaTime, time / 1000);
      this.draw();
      this.raf = window.requestAnimationFrame(this.frame);
    }

    start() {
      if (this.running || !this.ctx) {
        return;
      }
      this.running = true;
      this.lastTime = 0;
      this.raf = window.requestAnimationFrame(this.frame);
    }

    stop(clearCanvas = false) {
      this.running = false;
      if (this.raf) {
        window.cancelAnimationFrame(this.raf);
      }
      this.raf = null;
      this.lastTime = 0;
      if (clearCanvas && this.ctx) {
        this.ctx.clearRect(0, 0, this.width, this.height);
      }
    }
  }

  const isDashboardShell = body.classList.contains("dashboard-body");
  const AUDIO_CONTEXT = window.AudioContext || window.webkitAudioContext;
  let dashboardAudioContext = null;
  const escapeHtml = (value) =>
    String(value ?? "").replace(/[&<>"']/g, (character) => ({
      "&": "&amp;",
      "<": "&lt;",
      ">": "&gt;",
      '"': "&quot;",
      "'": "&#39;",
    })[character]);
  const getCookie = (name) =>
    document.cookie
      .split(";")
      .map((item) => item.trim())
      .find((item) => item.startsWith(`${name}=`))
      ?.slice(name.length + 1) || "";

  const getDashboardAudioContext = () => {
    if (!isDashboardShell || !AUDIO_CONTEXT) {
      return null;
    }
    if (!dashboardAudioContext) {
      dashboardAudioContext = new AUDIO_CONTEXT();
    }
    return dashboardAudioContext;
  };

  const unlockDashboardAudio = () => {
    const context = getDashboardAudioContext();
    if (!context || context.state !== "suspended") {
      return;
    }
    context.resume().catch(() => {});
  };

  const setupDashboardAudio = () => {
    if (!isDashboardShell || !AUDIO_CONTEXT) {
      return;
    }
    ["pointerdown", "keydown", "touchstart"].forEach((eventName) => {
      window.addEventListener(eventName, unlockDashboardAudio, { once: true, passive: true });
    });
  };

  const playDashboardChime = (tone = "info") => {
    if (!isDashboardShell || prefersReducedMotion) {
      return;
    }

    const context = getDashboardAudioContext();
    if (!context || context.state !== "running") {
      return;
    }

    const now = context.currentTime + 0.01;
    const tones = {
      info: [440, 554.37],
      success: [523.25, 659.25],
      warning: [392, 329.63],
      error: [220, 196, 174.61],
    };
    const sequence = tones[tone] || tones.info;

    sequence.forEach((frequency, index) => {
      const oscillator = context.createOscillator();
      const gain = context.createGain();
      const startAt = now + index * 0.09;

      oscillator.type = tone === "error" ? "triangle" : "sine";
      oscillator.frequency.setValueAtTime(frequency, startAt);
      gain.gain.setValueAtTime(0.0001, startAt);
      gain.gain.exponentialRampToValueAtTime(0.08, startAt + 0.01);
      gain.gain.exponentialRampToValueAtTime(0.0001, startAt + 0.18);

      oscillator.connect(gain);
      gain.connect(context.destination);
      oscillator.start(startAt);
      oscillator.stop(startAt + 0.2);
    });
  };

  const createToast = (message, type = "info") => {
    if (!toastHost) {
      return;
    }

    const toast = document.createElement("div");
    toast.className = `toast toast--${type}`;
    toast.setAttribute("data-toast", "");
    toast.innerHTML = `
      <div class="toast__content">
        <strong>${escapeHtml(type)}</strong>
        <span>${escapeHtml(message)}</span>
      </div>
      <button class="toast__close" type="button" data-dismiss-alert aria-label="Dismiss message">&times;</button>
    `;
    toastHost.appendChild(toast);
    bindToast(toast);
    playDashboardChime(type);
  };

  window.siteUI = { toast: createToast, playChime: playDashboardChime };

  const hideLoader = () => {
    document.querySelectorAll("[data-page-loader]").forEach((loader) => {
      loader.classList.add("is-hidden");
      window.setTimeout(() => loader.remove(), 320);
    });
  };

  const setupScrollProgress = () => {
    const bars = Array.from(document.querySelectorAll("[data-scroll-progress]"));
    if (!bars.length) {
      return;
    }

    const sync = () => {
      const scrollable = document.documentElement.scrollHeight - window.innerHeight;
      const progress = scrollable > 0 ? clamp(window.scrollY / scrollable, 0, 1) : 0;
      bars.forEach((bar) => {
        bar.style.transform = `scaleX(${progress})`;
      });
    };

    sync();
    window.addEventListener("scroll", sync, { passive: true });
    window.addEventListener("resize", sync);
  };

  const setupThemeToggle = () => {
    try {
      const storedTheme = window.localStorage.getItem("site-theme");
      if (storedTheme === "light" || storedTheme === "dark") {
        root.setAttribute("data-theme", storedTheme);
      }
    } catch (error) {
      // Ignore storage errors and keep the current theme state.
    }

    const syncThemeControls = () => {
      const activeTheme = root.getAttribute("data-theme") === "dark" ? "dark" : "light";
      const nextThemeLabel = activeTheme === "dark" ? "Switch to light mode" : "Switch to dark mode";
      const modeCopy = activeTheme === "dark" ? "Dark mode" : "Light mode";

      document.querySelectorAll("[data-theme-toggle]").forEach((button) => {
        button.setAttribute("aria-pressed", String(activeTheme === "dark"));
        button.setAttribute("aria-label", nextThemeLabel);
        button.title = nextThemeLabel;
      });

      document.querySelectorAll("[data-theme-mode-label]").forEach((label) => {
        label.textContent = modeCopy;
      });
    };

    syncThemeControls();

    document.querySelectorAll("[data-theme-toggle]").forEach((button) => {
      button.addEventListener("click", () => {
        const nextTheme = root.getAttribute("data-theme") === "dark" ? "light" : "dark";
        root.setAttribute("data-theme", nextTheme);
        try {
          window.localStorage.setItem("site-theme", nextTheme);
        } catch (error) {
          // Ignore storage errors and keep the in-memory theme state.
        }
        syncThemeControls();
      });
    });
  };

  const setupFallingPetals = () => {
    const hosts = Array.from(document.querySelectorAll("[data-petal-layer]"));
    const toggles = Array.from(document.querySelectorAll("[data-petal-toggle]"));

    if (!hosts.length) {
      return;
    }

    if (prefersReducedMotion || !("requestAnimationFrame" in window) || !petalShapes.length) {
      hosts.forEach((host) => host.classList.add("is-hidden"));
      toggles.forEach((button) => button.remove());
      return;
    }

    const fields = hosts.map((host) => new FallingPetalField(host)).filter((field) => field.ctx);
    if (!fields.length) {
      toggles.forEach((button) => button.remove());
      return;
    }

    let enabled = true;
    try {
      enabled = window.localStorage.getItem(PETAL_STORAGE_KEY) !== "false";
    } catch (error) {
      enabled = true;
    }

    const syncButtons = () => {
      toggles.forEach((button) => {
        button.classList.toggle("is-disabled", !enabled);
        button.setAttribute("aria-pressed", String(enabled));
        const label = enabled ? "Disable falling petals" : "Enable falling petals";
        button.setAttribute("aria-label", label);
        button.title = label;
      });
    };

    const applyState = () => {
      hosts.forEach((host) => host.classList.toggle("is-hidden", !enabled));
      fields.forEach((field) => {
        if (enabled && !document.hidden) {
          field.start();
        } else {
          field.stop(true);
        }
      });
      syncButtons();
    };

    toggles.forEach((button) => {
      button.addEventListener("click", () => {
        enabled = !enabled;
        try {
          window.localStorage.setItem(PETAL_STORAGE_KEY, enabled ? "true" : "false");
        } catch (error) {
          // Ignore storage errors and keep the current in-memory state.
        }
        applyState();
      });
    });

    document.addEventListener("visibilitychange", () => {
      if (document.hidden) {
        fields.forEach((field) => field.stop());
      } else if (enabled) {
        fields.forEach((field) => field.start());
      }
    });

    applyState();
  };

  const bindToast = (toast) => {
    const close = toast.querySelector("[data-dismiss-alert]");
    let timer = null;

    const removeToast = () => {
      toast.classList.add("is-removing");
      window.setTimeout(() => toast.remove(), 220);
    };

    close?.addEventListener("click", removeToast);

    if (!prefersReducedMotion) {
      timer = window.setTimeout(removeToast, 4200);
      toast.addEventListener("mouseenter", () => window.clearTimeout(timer));
      toast.addEventListener("mouseleave", () => {
        timer = window.setTimeout(removeToast, 2800);
      });
    }
  };

  const setupToasts = () => {
    document.querySelectorAll("[data-toast]").forEach(bindToast);
  };

  const setupDashboardNotifications = () => {
    const widget = document.querySelector("[data-dashboard-notify]");
    if (!widget) {
      return;
    }

    const endpoint = widget.getAttribute("data-notifications-endpoint");
    const readEndpoint = widget.getAttribute("data-notifications-read-endpoint");
    const defaultViewAllUrl = widget.getAttribute("data-notifications-view-all") || "#";
    const toggle = widget.querySelector("[data-dashboard-notify-toggle]");
    const panel = widget.querySelector("[data-dashboard-notify-panel]");
    const count = widget.querySelector("[data-dashboard-notify-count]");
    const list = widget.querySelector("[data-dashboard-notify-list]");
    const loadingIndicator = widget.querySelector("[data-dashboard-notify-loading]");
    const markAllButton = widget.querySelector("[data-dashboard-notify-mark-all]");
    const viewAllLink = widget.querySelector("[data-dashboard-notify-view-all]");
    const pollInterval = Number.parseInt(widget.getAttribute("data-notifications-poll") || "45000", 10);
    let hasLoaded = false;
    let loading = false;
    let previousUnreadIds = new Set();

    if (
      !endpoint ||
      !readEndpoint ||
      !toggle ||
      !panel ||
      !count ||
      !list ||
      !loadingIndicator ||
      !markAllButton ||
      !viewAllLink
    ) {
      return;
    }

    const notificationIcons = {
      booking: `
        <svg viewBox="0 0 24 24" fill="none">
          <rect x="4" y="6" width="16" height="14" rx="3" stroke="currentColor" stroke-width="1.8"/>
          <path d="M8 4v4M16 4v4M4 10h16" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/>
        </svg>
      `,
      payment: `
        <svg viewBox="0 0 24 24" fill="none">
          <path d="M12 3v18M16 7.5c0-1.7-1.8-3-4-3s-4 1.3-4 3 1.8 3 4 3 4 1.3 4 3-1.8 3-4 3-4-1.3-4-3" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>
        </svg>
      `,
      gallery: `
        <svg viewBox="0 0 24 24" fill="none">
          <rect x="4" y="5" width="16" height="14" rx="3" stroke="currentColor" stroke-width="1.8"/>
          <circle cx="9" cy="10" r="1.5" fill="currentColor"/>
          <path d="m7 17 4-4 3 3 3-4 2 5" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>
        </svg>
      `,
      delivery: `
        <svg viewBox="0 0 24 24" fill="none">
          <path d="M12 5v14M5 12h14M7.5 7.5l9 9M16.5 7.5l-9 9" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/>
        </svg>
      `,
      inquiry: `
        <svg viewBox="0 0 24 24" fill="none">
          <path d="M7 18h10a4 4 0 0 0 4-4V9a4 4 0 0 0-4-4H7a4 4 0 0 0-4 4v5a4 4 0 0 0 4 4Z" stroke="currentColor" stroke-width="1.8"/>
          <path d="m7 9 5 4 5-4" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>
        </svg>
      `,
      general: `
        <svg viewBox="0 0 24 24" fill="none">
          <path d="M12 4.5 14 9l5 .7-3.6 3.5.9 4.8-4.3-2.3-4.3 2.3.9-4.8L5 9.7 10 9l2-4.5Z" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/>
        </svg>
      `,
    };

    const normalizeType = (type) =>
      Object.prototype.hasOwnProperty.call(notificationIcons, type) ? type : "general";

    const setLoading = (nextState) => {
      loadingIndicator.hidden = !nextState;
    };

    const setOpen = (nextState) => {
      widget.classList.toggle("is-open", nextState);
      toggle.setAttribute("aria-expanded", String(nextState));
      panel.setAttribute("aria-hidden", String(!nextState));
      if (nextState && !hasLoaded) {
        fetchNotifications({ force: true });
      }
    };

    const emptyStateMarkup = `
      <div class="dashboard-notify__empty">
        <span class="dashboard-notify__empty-icon" aria-hidden="true">
          <svg viewBox="0 0 24 24" fill="currentColor">
            <path d="M12 2.75a5.75 5.75 0 0 0-5.75 5.75v3.12l-1.86 2.33a1.75 1.75 0 0 0 1.37 2.84h12.48a1.75 1.75 0 0 0 1.37-2.84l-1.86-2.33V8.5A5.75 5.75 0 0 0 12 2.75Zm0 18.5a2.7 2.7 0 0 0 2.65-2.15H9.35A2.7 2.7 0 0 0 12 21.25Z"/>
          </svg>
        </span>
        <strong>No new notifications &#10024;</strong>
      </div>
    `;

    const renderItems = (items) => {
      if (!items.length) {
        list.innerHTML = emptyStateMarkup;
        return;
      }

      list.innerHTML = items
        .map(
          (item) => `
            <a
              class="dashboard-notify__item ${item.is_read ? "is-read" : "is-unread"}"
              href="${escapeHtml(item.url || "#")}"
              data-dashboard-notify-item
              data-notification-id="${escapeHtml(item.id)}"
            >
              <span class="dashboard-notify__item-avatar dashboard-notify__item-avatar--${escapeHtml(
                normalizeType(item.type)
              )}" aria-hidden="true">
                ${notificationIcons[normalizeType(item.type)]}
              </span>
              <span class="dashboard-notify__item-body">
                <span class="dashboard-notify__item-head">
                  <span class="dashboard-notify__item-title">${escapeHtml(item.title)}</span>
                  <span class="dashboard-notify__item-time">${escapeHtml(item.time || "")}</span>
                </span>
                <span class="dashboard-notify__item-message">${escapeHtml(item.message || "")}</span>
                <span class="dashboard-notify__item-label">${escapeHtml(item.type_label || "Update")}</span>
              </span>
            </a>
          `
        )
        .join("");
    };

    const unreadNotificationIds = (items) =>
      items.filter((item) => !item.is_read).map((item) => item.id);

    const pulseWidget = () => {
      widget.classList.remove("is-pulsing");
      void widget.offsetWidth;
      widget.classList.add("is-pulsing");
      window.setTimeout(() => widget.classList.remove("is-pulsing"), 1700);
    };

    const syncWidget = (payload, options = {}) => {
      const items = Array.isArray(payload.notifications) ? payload.notifications : [];
      const unreadCount = Number.parseInt(payload.unread_count || 0, 10) || 0;
      const unreadIds = unreadNotificationIds(items);
      const incomingUnreadIds = unreadIds.filter((id) => !previousUnreadIds.has(id));

      count.textContent = unreadCount > 99 ? "99+" : String(unreadCount);
      count.hidden = unreadCount < 1;
      markAllButton.disabled = unreadCount < 1;
      widget.classList.toggle("has-unread", unreadCount > 0);
      viewAllLink.setAttribute("href", payload.view_all_url || defaultViewAllUrl);
      renderItems(items);

      if (!options.silent && hasLoaded && incomingUnreadIds.length) {
        const newestItem = items.find((item) => incomingUnreadIds.includes(item.id));
        pulseWidget();
        if (newestItem) {
          createToast(`${newestItem.type_label || "Update"}: ${newestItem.title}`, "info");
        }
      }

      previousUnreadIds = new Set(unreadIds);
    };

    const postReadState = async (body, { keepalive = false } = {}) => {
      const response = await window.fetch(readEndpoint, {
        method: "POST",
        credentials: "same-origin",
        keepalive,
        headers: {
          "Content-Type": "application/json",
          "X-CSRFToken": getCookie("csrftoken"),
          "X-Requested-With": "XMLHttpRequest",
        },
        body: JSON.stringify(body),
      });

      if (!response.ok) {
        throw new Error(`Notifications update failed with status ${response.status}.`);
      }

      return response.json();
    };

    const applyOptimisticReadState = (notificationIds) => {
      const idSet = new Set(notificationIds);
      widget
        .querySelectorAll("[data-dashboard-notify-item]")
        .forEach((itemNode) => {
          if (!idSet.has(itemNode.getAttribute("data-notification-id"))) {
            return;
          }
          itemNode.classList.remove("is-unread");
          itemNode.classList.add("is-read");
        });

      const nextUnreadCount = Math.max(
        0,
        (Number.parseInt(count.textContent || "0", 10) || 0) - notificationIds.length
      );
      count.textContent = nextUnreadCount > 99 ? "99+" : String(nextUnreadCount);
      count.hidden = nextUnreadCount < 1;
      widget.classList.toggle("has-unread", nextUnreadCount > 0);
      markAllButton.disabled = nextUnreadCount < 1;
      previousUnreadIds = new Set([...previousUnreadIds].filter((id) => !idSet.has(id)));
    };

    const fetchNotifications = async ({ force = false, silent = false } = {}) => {
      if ((loading && !force) || document.hidden) {
        return;
      }

      loading = true;
      setLoading(!silent);

      try {
        const response = await window.fetch(endpoint, {
          credentials: "same-origin",
          headers: { "X-Requested-With": "XMLHttpRequest" },
        });

        if (!response.ok) {
          throw new Error(`Notifications request failed with status ${response.status}.`);
        }

        const payload = await response.json();
        syncWidget(payload, { silent });
        hasLoaded = true;
      } catch (error) {
        if (!hasLoaded) {
          list.innerHTML = '<div class="dashboard-notify__empty">Notifications are unavailable right now.</div>';
        }
      } finally {
        setLoading(false);
        loading = false;
      }
    };

    toggle.addEventListener("click", (event) => {
      event.stopPropagation();
      setOpen(!widget.classList.contains("is-open"));
    });

    markAllButton.addEventListener("click", async () => {
      if (markAllButton.disabled) {
        return;
      }

      markAllButton.disabled = true;
      widget
        .querySelectorAll(".dashboard-notify__item.is-unread")
        .forEach((itemNode) => {
          itemNode.classList.remove("is-unread");
          itemNode.classList.add("is-read");
        });
      count.textContent = "0";
      count.hidden = true;
      widget.classList.remove("has-unread");
      previousUnreadIds = new Set();

      try {
        const payload = await postReadState({ mark_all: true });
        syncWidget(payload, { silent: true });
      } catch (error) {
        fetchNotifications({ force: true, silent: true });
      }
    });

    list.addEventListener("click", (event) => {
      const itemLink = event.target.closest("[data-dashboard-notify-item]");
      if (!itemLink) {
        return;
      }

      const notificationId = itemLink.getAttribute("data-notification-id");
      const href = itemLink.getAttribute("href") || "#";
      const alreadyRead = itemLink.classList.contains("is-read");

      if (event.metaKey || event.ctrlKey || event.shiftKey || event.button === 1) {
        if (!alreadyRead && notificationId) {
          applyOptimisticReadState([notificationId]);
          postReadState({ id: notificationId }, { keepalive: true }).catch(() => {
            fetchNotifications({ force: true, silent: true });
          });
        }
        return;
      }

      event.preventDefault();

      const navigate = () => {
        if (href && href !== "#") {
          window.location.href = href;
        }
      };

      if (!notificationId || alreadyRead) {
        navigate();
        return;
      }

      applyOptimisticReadState([notificationId]);

      Promise.race([
        postReadState({ id: notificationId }, { keepalive: true }),
        new Promise((resolve) => window.setTimeout(resolve, 180)),
      ])
        .catch(() => {
          fetchNotifications({ force: true, silent: true });
        })
        .finally(navigate);
    });

    document.addEventListener("click", (event) => {
      if (!widget.contains(event.target)) {
        setOpen(false);
      }
    });
    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape") {
        setOpen(false);
      }
    });
    document.addEventListener("visibilitychange", () => {
      if (!document.hidden) {
        fetchNotifications({ force: true, silent: true });
      }
    });

    fetchNotifications({ silent: true });
    window.setInterval(() => fetchNotifications({ silent: true }), Math.max(pollInterval, 10000));
  };

  const setupRipples = () => {
    document.querySelectorAll(".btn").forEach((button) => {
      button.addEventListener("click", (event) => {
        const rect = button.getBoundingClientRect();
        const ripple = document.createElement("span");
        ripple.className = "btn__ripple";
        ripple.style.left = `${event.clientX - rect.left}px`;
        ripple.style.top = `${event.clientY - rect.top}px`;
        button.appendChild(ripple);
        window.setTimeout(() => ripple.remove(), 520);
      });
    });
  };

  const setupPublicNav = () => {
    const header = document.querySelector("[data-site-header]");
    const nav = document.querySelector(".premium-nav");

    if (!header) {
      return;
    }

    const onScroll = () => {
      header.classList.toggle("is-condensed", window.scrollY > 18);
      header.classList.toggle("is-scrolled", window.scrollY > 6);
    };

    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });

    const revealActiveLink = () => {
      if (window.innerWidth > 1180 || !nav) {
        return;
      }
      const activeLink = nav.querySelector(".active");
      activeLink?.scrollIntoView({ behavior: "smooth", block: "nearest", inline: "center" });
    };

    window.addEventListener("load", revealActiveLink, { once: true });
    window.addEventListener("resize", revealActiveLink);
  };

  const setupDashboardNav = () => {
    const sidebar = document.querySelector("[data-dashboard-sidebar]");
    const openButton = document.querySelector("[data-dashboard-toggle]");
    const closeButton = document.querySelector("[data-dashboard-close]");
    const backdrop = document.querySelector("[data-dashboard-backdrop]");
    const desktopToggle = document.querySelector("[data-sidebar-desktop-toggle]");
    const collapseState =
      !!desktopToggle && window.localStorage.getItem("dashboard-sidebar-collapsed") === "true";

    if (collapseState) {
      body.classList.add("sidebar-collapsed");
    } else if (!desktopToggle) {
      body.classList.remove("sidebar-collapsed");
    }

    const closeMobileNav = () => {
      sidebar?.classList.remove("is-open");
      backdrop?.classList.remove("is-visible");
      body.classList.remove("dashboard-nav-open");
    };

    openButton?.addEventListener("click", () => {
      sidebar?.classList.add("is-open");
      backdrop?.classList.add("is-visible");
      body.classList.add("dashboard-nav-open");
    });

    closeButton?.addEventListener("click", closeMobileNav);
    backdrop?.addEventListener("click", closeMobileNav);

    desktopToggle?.addEventListener("click", () => {
      body.classList.toggle("sidebar-collapsed");
      window.localStorage.setItem(
        "dashboard-sidebar-collapsed",
        body.classList.contains("sidebar-collapsed") ? "true" : "false"
      );
    });

    window.addEventListener("resize", () => {
      if (window.innerWidth > 980) {
        closeMobileNav();
      }
    });
  };

  const setupRevealAnimations = () => {
    const selectors = [
      ".page-hero",
      ".card",
      ".section-card",
      ".story-card",
      ".hero-editorial-card",
      ".footer-banner",
      ".dashboard-chart",
      ".dashboard-activity-card",
      ".portal-card",
      ".delivery-panel",
      ".showcase-card",
      ".service-card",
      ".package-card",
      ".team-card",
      ".testimonial-card",
      ".stats-card",
      ".stat-card",
    ];

    const nodes = Array.from(document.querySelectorAll(selectors.join(",")));
    if (!nodes.length || prefersReducedMotion || !("IntersectionObserver" in window)) {
      nodes.forEach((node) => node.classList.add("is-visible"));
      return;
    }

    nodes.forEach((node) => node.classList.add("reveal-on-scroll"));
    document
      .querySelectorAll(
        ".curation-strip, .story-points, .showcase-grid, .service-grid, .package-grid, .team-grid, .testimonial-grid, .portal-grid, .delivery-grid, .cards, .dashboard-chart-grid, .dashboard-activity-grid"
      )
      .forEach((group) => {
        Array.from(group.children).forEach((child, index) => {
          child.style.transitionDelay = `${Math.min(index * 70, 320)}ms`;
        });
      });

    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            entry.target.classList.add("is-visible");
            observer.unobserve(entry.target);
          }
        });
      },
      { threshold: 0.16 }
    );
    nodes.forEach((node) => observer.observe(node));
  };

  const setupCounters = () => {
    const counters = document.querySelectorAll("[data-countup]");
    if (!counters.length) {
      return;
    }

    const runCounter = (element) => {
      const rawTarget = element.getAttribute("data-countup") || element.textContent || "0";
      const target = Number.parseFloat(String(rawTarget).replace(/,/g, ""));
      if (Number.isNaN(target)) {
        return;
      }
      if (prefersReducedMotion) {
        element.textContent = rawTarget;
        return;
      }

      const duration = 1100;
      const started = performance.now();
      const hasDecimals = String(rawTarget).includes(".");

      const tick = (time) => {
        const progress = Math.min((time - started) / duration, 1);
        const eased = 1 - Math.pow(1 - progress, 3);
        const value = target * eased;
        element.textContent = hasDecimals ? value.toFixed(2) : Math.round(value).toLocaleString();
        if (progress < 1) {
          window.requestAnimationFrame(tick);
        } else {
          element.textContent = hasDecimals ? target.toFixed(2) : target.toLocaleString();
        }
      };

      window.requestAnimationFrame(tick);
    };

    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            runCounter(entry.target);
            observer.unobserve(entry.target);
          }
        });
      },
      { threshold: 0.35 }
    );

    counters.forEach((counter) => observer.observe(counter));
  };

  const setupFloatingFields = () => {
    document.querySelectorAll(".input-shell").forEach((shell) => {
      const field = shell.querySelector("input, select, textarea");
      if (!field) {
        return;
      }

      const syncValue = () => {
        const hasValue =
          field.type === "file"
            ? Boolean(field.files && field.files.length)
            : Boolean(field.value && String(field.value).trim().length);
        shell.classList.toggle("has-value", hasValue);
      };

      field.addEventListener("focus", () => shell.classList.add("is-active"));
      field.addEventListener("blur", () => shell.classList.remove("is-active"));
      field.addEventListener("input", syncValue);
      field.addEventListener("change", syncValue);
      syncValue();
    });
  };

  const setupPasswordToggles = () => {
    document.querySelectorAll("[data-password-toggle]").forEach((toggle) => {
      toggle.addEventListener("click", () => {
        const field = toggle.parentElement?.querySelector("input");
        if (!field) {
          return;
        }
        const showing = field.type === "text";
        field.type = showing ? "password" : "text";
        toggle.textContent = showing ? "Show" : "Hide";
        toggle.setAttribute("aria-label", showing ? "Show password" : "Hide password");
      });
    });
  };

  const setupCarousels = () => {
    document.querySelectorAll("[data-carousel]").forEach((carousel) => {
      const viewport = carousel.querySelector("[data-carousel-viewport]");
      const track = carousel.querySelector("[data-carousel-track]");
      const slides = Array.from(carousel.querySelectorAll("[data-carousel-slide]"));
      const prev = carousel.querySelector("[data-carousel-prev]");
      const next = carousel.querySelector("[data-carousel-next]");
      const dots = Array.from(carousel.querySelectorAll("[data-carousel-dot]"));
      const autoplayDelay = Number.parseInt(carousel.getAttribute("data-carousel-autoplay") || "0", 10);
      let index = 0;
      let timer = null;

      if (!track || !slides.length) {
        return;
      }

      const sync = () => {
        const gap = 24;
        const width = slides[0].getBoundingClientRect().width + gap;
        track.style.transform = `translateX(-${index * width}px)`;
        dots.forEach((dot, dotIndex) => dot.classList.toggle("is-active", dotIndex === index));
      };

      const goTo = (nextIndex) => {
        index = (nextIndex + slides.length) % slides.length;
        sync();
      };

      prev?.addEventListener("click", () => goTo(index - 1));
      next?.addEventListener("click", () => goTo(index + 1));
      dots.forEach((dot, dotIndex) => dot.addEventListener("click", () => goTo(dotIndex)));
      window.addEventListener("resize", sync);

      if (autoplayDelay > 0 && !prefersReducedMotion) {
        const stop = () => window.clearInterval(timer);
        const start = () => {
          stop();
          timer = window.setInterval(() => goTo(index + 1), autoplayDelay);
        };
        carousel.addEventListener("mouseenter", stop);
        carousel.addEventListener("mouseleave", start);
        start();
      }

      sync();
    });
  };

  const setupMultiStepForms = () => {
    document.querySelectorAll("[data-multistep-form]").forEach((form) => {
      const steps = Array.from(form.querySelectorAll("[data-form-step]"));
      const indicators = Array.from(form.querySelectorAll("[data-step-indicator]"));
      let current = 0;

      const sync = () => {
        steps.forEach((step, stepIndex) => step.classList.toggle("is-active", stepIndex === current));
        indicators.forEach((indicator, indicatorIndex) => {
          indicator.classList.toggle("is-active", indicatorIndex === current);
          indicator.classList.toggle("is-complete", indicatorIndex < current);
        });
      };

      const validateStep = () => {
        const fields = Array.from(steps[current].querySelectorAll("input, select, textarea")).filter(
          (field) => field.type !== "hidden" && !field.disabled
        );
        const invalidField = fields.find((field) => !field.checkValidity());
        if (invalidField) {
          invalidField.reportValidity();
          invalidField.focus();
          return false;
        }
        return true;
      };

      form.querySelectorAll("[data-step-next]").forEach((button) => {
        button.addEventListener("click", () => {
          if (!validateStep()) {
            return;
          }
          current = Math.min(current + 1, steps.length - 1);
          sync();
        });
      });

      form.querySelectorAll("[data-step-prev]").forEach((button) => {
        button.addEventListener("click", () => {
          current = Math.max(current - 1, 0);
          sync();
        });
      });

      sync();
    });
  };

  const setupParallax = () => {
    if (prefersReducedMotion) {
      return;
    }

    const nodes = Array.from(document.querySelectorAll("[data-parallax]"));
    if (!nodes.length) {
      return;
    }

    const onScroll = () => {
      const offset = window.scrollY;
      nodes.forEach((node, index) => {
        const speed = 0.04 + index * 0.02;
        node.style.transform = `translateY(${offset * speed}px)`;
      });
    };

    window.addEventListener("scroll", onScroll, { passive: true });
  };

  const setupCursorGlow = () => {
    if (prefersReducedMotion || prefersCoarsePointer || !prefersFinePointer) {
      return;
    }

    const glows = Array.from(document.querySelectorAll("[data-cursor-glow]"));
    if (!glows.length) {
      return;
    }

    const move = (event) => {
      glows.forEach((glow) => {
        glow.style.opacity = "1";
        glow.style.transform = `translate3d(${event.clientX}px, ${event.clientY}px, 0)`;
      });
    };

    const hide = () => {
      glows.forEach((glow) => {
        glow.style.opacity = "0";
      });
    };

    window.addEventListener("pointermove", move, { passive: true });
    window.addEventListener("pointerleave", hide, { passive: true });
  };

  const setupLightbox = () => {
    const modal = document.querySelector("[data-lightbox-modal]");
    const image = document.querySelector("[data-lightbox-image]");
    const close = document.querySelector("[data-lightbox-close]");
    if (!modal || !image) {
      return;
    }

    const open = (src, alt) => {
      image.src = src;
      image.alt = alt || "Preview image";
      modal.classList.add("is-visible");
      body.style.overflow = "hidden";
    };

    const hide = () => {
      modal.classList.remove("is-visible");
      body.style.overflow = "";
    };

    document.querySelectorAll("[data-lightbox-src]").forEach((trigger) => {
      trigger.addEventListener("click", (event) => {
        if (trigger.tagName === "BUTTON") {
          event.preventDefault();
        }
        open(trigger.getAttribute("data-lightbox-src"), trigger.getAttribute("data-lightbox-alt"));
      });
    });

    close?.addEventListener("click", hide);
    modal.addEventListener("click", (event) => {
      if (event.target === modal) {
        hide();
      }
    });
    window.addEventListener("keydown", (event) => {
      if (event.key === "Escape") {
        hide();
      }
    });
  };

  const setupCopyActions = () => {
    document.querySelectorAll("[data-copy-text], [data-copy-target]").forEach((button) => {
      button.addEventListener("click", async () => {
        const explicit = button.getAttribute("data-copy-text");
        const targetSelector = button.getAttribute("data-copy-target");
        const target = targetSelector ? document.querySelector(targetSelector) : null;
        const text = explicit || target?.value || target?.textContent || "";
        if (!text) {
          return;
        }
        try {
          await navigator.clipboard.writeText(text.trim());
          createToast("Copied to clipboard.", "success");
        } catch (error) {
          createToast("Clipboard copy failed.", "error");
        }
      });
    });

    document.querySelectorAll("[data-print-action]").forEach((button) => {
      button.addEventListener("click", () => window.print());
    });

    document.querySelectorAll("[data-history-back]").forEach((button) => {
      button.addEventListener("click", () => {
        if (window.history.length > 1) {
          window.history.back();
        }
      });
    });
  };

  const setupDashboardCharts = () => {
    document.querySelectorAll("[data-bar-size]").forEach((bar) => {
      bar.style.setProperty("--bar-size", `${bar.getAttribute("data-bar-size")}%`);
      const row = bar.closest(".dashboard-chart__row");
      window.setTimeout(() => row?.classList.add("is-visible"), 100);
    });
  };

  const setupTablePagination = () => {
    document.querySelectorAll(".table-wrap table").forEach((table) => {
      const tbody = table.querySelector("tbody");
      if (!tbody) {
        return;
      }

      const rows = Array.from(tbody.querySelectorAll("tr"));
      if (rows.length <= 8) {
        return;
      }

      const rowsPerPage = 8;
      const pageCount = Math.ceil(rows.length / rowsPerPage);
      let page = 0;

      const pager = document.createElement("div");
      pager.className = "dashboard-pagination";
      const prev = document.createElement("button");
      prev.className = "btn btn-sm btn-outline";
      prev.type = "button";
      prev.textContent = "Previous";
      const next = document.createElement("button");
      next.className = "btn btn-sm btn-outline";
      next.type = "button";
      next.textContent = "Next";
      const label = document.createElement("span");
      label.className = "badge";
      pager.append(prev, label, next);
      table.parentElement?.after(pager);

      const sync = () => {
        rows.forEach((row, index) => {
          const visible = index >= page * rowsPerPage && index < (page + 1) * rowsPerPage;
          row.style.display = visible ? "" : "none";
        });
        label.textContent = `Page ${page + 1} of ${pageCount}`;
        prev.disabled = page === 0;
        next.disabled = page === pageCount - 1;
      };

      prev.addEventListener("click", () => {
        page = Math.max(page - 1, 0);
        sync();
      });

      next.addEventListener("click", () => {
        page = Math.min(page + 1, pageCount - 1);
        sync();
      });

      sync();
    });
  };

  setupDashboardAudio();
  setupScrollProgress();
  setupThemeToggle();
  setupFallingPetals();
  setupToasts();
  setupDashboardNotifications();
  setupRipples();
  setupPublicNav();
  setupDashboardNav();
  setupRevealAnimations();
  setupCounters();
  setupFloatingFields();
  setupPasswordToggles();
  setupCarousels();
  setupMultiStepForms();
  setupParallax();
  setupCursorGlow();
  setupLightbox();
  setupCopyActions();
  setupDashboardCharts();
  setupTablePagination();

  window.addEventListener("load", hideLoader);
  if (document.readyState === "complete") {
    hideLoader();
  }
})();
