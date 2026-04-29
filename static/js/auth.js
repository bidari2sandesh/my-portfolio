(function () {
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
      toggle.setAttribute("aria-pressed", String(!showing));
      field.focus();
    });
  });
})();
