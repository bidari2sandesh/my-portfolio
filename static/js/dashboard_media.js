(function () {
  const previewConfigs = [
    { inputId: "id_image", target: "gallery-primary", empty: "Choose a cover image to preview it here." },
    { inputId: "id_bulk_images", target: "gallery-bulk", empty: "Bulk image previews will appear here." },
    { inputId: "id_video_file", target: "video-file", empty: "Choose a video file to preview it here.", media: "video" },
    { inputId: "id_thumbnail", target: "video-thumbnail", empty: "Choose a thumbnail image to preview it here." },
  ];

  const buildEmptyState = (message) => `<div class="dashboard-empty-preview">${message}</div>`;

  const renderPreview = (config) => {
    const input = document.getElementById(config.inputId);
    const target = document.querySelector(`[data-preview-grid="${config.target}"]`);
    if (!input || !target) {
      return;
    }

    const files = Array.from(input.files || []);
    if (!files.length) {
      target.innerHTML = buildEmptyState(config.empty);
      return;
    }

    target.innerHTML = "";
    files.forEach((file) => {
      const objectUrl = URL.createObjectURL(file);
      const isVideo = config.media === "video" || file.type.startsWith("video/");
      const mediaMarkup = isVideo
        ? `<video controls preload="metadata" src="${objectUrl}"></video>`
        : `<img src="${objectUrl}" alt="${file.name} preview" />`;

      const card = document.createElement("article");
      card.className = "dashboard-preview-card";
      card.innerHTML = `
        ${mediaMarkup}
        <div class="dashboard-preview-meta">
          <strong>${file.name}</strong>
          <span>${Math.max(file.size / 1024 / 1024, 0.01).toFixed(2)} MB</span>
        </div>
      `;
      target.appendChild(card);
    });
  };

  previewConfigs.forEach((config) => {
    const input = document.getElementById(config.inputId);
    if (!input) {
      return;
    }

    renderPreview(config);
    input.addEventListener("change", () => renderPreview(config));
  });
})();
