(function () {
  const selectAll = document.querySelector("[data-select-all]");
  const checkboxes = Array.from(document.querySelectorAll("[data-photo-select]"));
  const selectedInput = document.querySelector("[data-selected-photos]");
  const downloadForm = selectedInput?.closest("form") || null;

  const sync = () => {
    if (!selectedInput) {
      return;
    }
    const selected = checkboxes.filter((checkbox) => checkbox.checked).map((checkbox) => checkbox.value);
    selectedInput.value = selected.join(",");
    if (selectAll) {
      const allChecked = checkboxes.length > 0 && selected.length === checkboxes.length;
      selectAll.dataset.checked = allChecked ? "true" : "false";
      selectAll.textContent = allChecked ? "Clear selection" : "Select all";
    }
  };

  checkboxes.forEach((checkbox) => checkbox.addEventListener("change", sync));

  selectAll?.addEventListener("click", () => {
    const shouldCheck = selectAll.dataset.checked !== "true";
    checkboxes.forEach((checkbox) => {
      checkbox.checked = shouldCheck;
    });
    sync();
  });

  downloadForm?.addEventListener("submit", (event) => {
    const hasSelection = checkboxes.some((checkbox) => checkbox.checked);
    if (!hasSelection) {
      event.preventDefault();
      if (window.siteUI?.toast) {
        window.siteUI.toast("Select at least one matched photo first.", "warning");
      }
    }
  });

  sync();
})();
