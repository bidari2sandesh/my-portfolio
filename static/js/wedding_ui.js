(function () {
  const root = document.documentElement;

  const forceLightTheme = () => {
    root.setAttribute("data-theme", "light");
    try {
      window.localStorage.setItem("site-theme", "light");
    } catch (error) {
      // Ignore storage errors and keep the light theme in memory.
    }
  };

  const normalize = (value) => String(value || "").trim().toLowerCase();

  const setupQuickDiscovery = () => {
    document.querySelectorAll("[data-site-search-form]").forEach((form) => {
      const input = form.querySelector("[data-site-search-input]");
      const results = form.querySelector("[data-site-search-results]");
      const routes = Array.from(form.querySelectorAll("[data-search-route]")).map((link) => ({
        label: link.textContent.trim(),
        url: link.getAttribute("href"),
        terms: normalize(`${link.textContent} ${link.dataset.searchTerms || ""}`),
        featured: link.dataset.searchFeatured === "true",
      }));
      const featuredRoutes = routes.filter((route) => route.featured).slice(0, 8);

      if (!input || !results || !routes.length) {
        return;
      }

      const clearResults = () => {
        results.innerHTML = "";
      };

      const scoreRoute = (route, term) => {
        const label = normalize(route.label);
        if (!term) {
          return 0;
        }

        if (label === term) {
          return 400;
        }

        if (label.startsWith(term)) {
          return 300;
        }

        if (label.includes(term)) {
          return 220;
        }

        if (route.terms.includes(term)) {
          return 160;
        }

        const words = term.split(/\s+/).filter(Boolean);
        if (words.length && words.every((word) => route.terms.includes(word))) {
          return 120;
        }

        return -1;
      };

      const findMatches = (query) => {
        const term = normalize(query);
        if (!term) {
          return featuredRoutes.length ? featuredRoutes : routes.slice(0, 8);
        }

        return routes
          .map((route) => ({ route, score: scoreRoute(route, term) }))
          .filter((item) => item.score >= 0)
          .sort((left, right) => right.score - left.score || left.route.label.localeCompare(right.route.label))
          .map((item) => item.route)
          .slice(0, 8);
      };

      const renderMatches = (matches, promptLabel) => {
        results.innerHTML = matches
          .map(
            (route) => `
              <a class="site-search__result-link" href="${route.url}">
                <strong>${route.label}</strong>
                <span>${promptLabel}</span>
              </a>
            `
          )
          .join("");
      };

      const renderResults = (query) => {
        const term = normalize(query);
        const matches = findMatches(query);
        if (!term) {
          renderMatches(matches, "Quick Link");
          return;
        }

        if (!matches.length) {
          results.innerHTML = '<div class="site-search__result-link"><strong>No quick matches</strong><span>Press discover to search the portfolio</span></div>';
          return;
        }

        renderMatches(matches, "Open");
      };

      input.addEventListener("input", () => renderResults(input.value));
      input.addEventListener("focus", () => renderResults(input.value));
      form.addEventListener("submit", (event) => {
        const term = normalize(input.value);
        if (!term) {
          return;
        }

        const bestMatch = findMatches(term)[0];
        if (!bestMatch) {
          return;
        }

        event.preventDefault();
        window.location.assign(bestMatch.url);
      });

      document.addEventListener("click", (event) => {
        if (!form.contains(event.target)) {
          clearResults();
        }
      });
    });
  };

  const setupHeroSliders = () => {
    document.querySelectorAll("[data-hero-slider]").forEach((slider) => {
      const slides = Array.from(slider.querySelectorAll("[data-hero-slide]"));
      const dots = Array.from(slider.querySelectorAll("[data-hero-dot]"));
      const prev = slider.querySelector("[data-hero-prev]");
      const next = slider.querySelector("[data-hero-next]");
      let index = slides.findIndex((slide) => slide.classList.contains("is-active"));
      let timer = null;

      if (!slides.length) {
        return;
      }

      if (index < 0) {
        index = 0;
      }

      const sync = () => {
        slides.forEach((slide, slideIndex) => {
          slide.classList.toggle("is-active", slideIndex === index);
        });
        dots.forEach((dot, dotIndex) => {
          dot.classList.toggle("is-active", dotIndex === index);
        });
      };

      const goTo = (nextIndex) => {
        index = (nextIndex + slides.length) % slides.length;
        sync();
      };

      const start = () => {
        window.clearInterval(timer);
        timer = window.setInterval(() => goTo(index + 1), 5500);
      };

      prev?.addEventListener("click", () => goTo(index - 1));
      next?.addEventListener("click", () => goTo(index + 1));
      dots.forEach((dot, dotIndex) => dot.addEventListener("click", () => goTo(dotIndex)));
      slider.addEventListener("mouseenter", () => window.clearInterval(timer));
      slider.addEventListener("mouseleave", start);

      sync();
      start();
    });
  };

  const setupTabGroups = () => {
    document.querySelectorAll("[data-tab-group]").forEach((group) => {
      const triggers = Array.from(group.querySelectorAll("[data-tab-trigger]"));
      const panels = Array.from(group.querySelectorAll("[data-tab-panel]"));

      if (!triggers.length || !panels.length) {
        return;
      }

      const activate = (name) => {
        triggers.forEach((trigger) => {
          trigger.classList.toggle("is-active", trigger.getAttribute("data-tab-trigger") === name);
        });
        panels.forEach((panel) => {
          panel.classList.toggle("is-active", panel.getAttribute("data-tab-panel") === name);
        });
      };

      triggers.forEach((trigger) => {
        trigger.addEventListener("click", () => activate(trigger.getAttribute("data-tab-trigger")));
      });
    });
  };

  const setupProjectGalleries = () => {
    document.querySelectorAll("[data-product-gallery]").forEach((gallery) => {
      const thumbs = Array.from(gallery.querySelectorAll("[data-product-thumb]"));
      const mainImage = gallery.querySelector("[data-product-main-image]");
      const mainLink = gallery.querySelector("[data-product-main-link]");

      if (!thumbs.length || !mainImage) {
        return;
      }

      thumbs.forEach((thumb) => {
        thumb.addEventListener("click", () => {
          const imageSrc = thumb.getAttribute("data-image-src");
          const imageFull = thumb.getAttribute("data-image-full") || imageSrc;
          const imageAlt = thumb.getAttribute("data-image-alt") || "";

          thumbs.forEach((item) => item.classList.remove("is-active"));
          thumb.classList.add("is-active");

          if ("src" in mainImage) {
            mainImage.src = imageSrc;
            mainImage.alt = imageAlt;
          } else {
            mainImage.textContent = imageAlt || "Preview selected";
          }

          if (mainLink) {
            mainLink.href = imageFull;
          }
        });
      });
    });
  };

  const setupActiveLinks = () => {
    const path = window.location.pathname.replace(/\/+$/, "") || "/";
    document.querySelectorAll(".site-nav__link, .discovery-chip").forEach((link) => {
      const href = (link.getAttribute("href") || "").replace(window.location.origin, "");
      const hrefPath = href.split("?")[0].replace(/\/+$/, "") || "/";
      if (hrefPath === path && !link.classList.contains("active")) {
        link.classList.add("active");
      }
    });
  };

  forceLightTheme();
  setupQuickDiscovery();
  setupHeroSliders();
  setupTabGroups();
  setupProjectGalleries();
  setupActiveLinks();
})();
