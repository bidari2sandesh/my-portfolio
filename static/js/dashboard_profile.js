(function () {
  const fileInput = document.querySelector("[data-profile-photo-input]");
  const cropper = document.querySelector("[data-profile-cropper]");
  const stage = cropper ? cropper.querySelector("[data-profile-crop-stage]") : null;
  const stageImage = cropper ? cropper.querySelector("[data-profile-crop-image]") : null;
  const emptyState = cropper ? cropper.querySelector("[data-profile-crop-empty]") : null;
  const zoomInput = cropper ? cropper.querySelector("[data-profile-crop-zoom]") : null;
  const previewShell = document.querySelector("[data-profile-photo-preview]");
  const cropXField = document.getElementById("id_profile_crop_x");
  const cropYField = document.getElementById("id_profile_crop_y");
  const cropSizeField = document.getElementById("id_profile_crop_size");

  if (!fileInput || !cropper || !stage || !stageImage || !emptyState || !zoomInput || !cropXField || !cropYField || !cropSizeField) {
    return;
  }

  const fallbackInitial = (previewShell && previewShell.dataset.profileInitial) || "A";
  const originalPreviewMarkup = previewShell ? previewShell.innerHTML : "";
  let previewImage = previewShell ? previewShell.querySelector("img") : null;
  let activeObjectUrl = "";
  let dragState = null;
  let state = null;

  const clamp = (value, min, max) => Math.min(max, Math.max(min, value));

  const getStageSize = () => {
    const rect = stage.getBoundingClientRect();
    return Math.max(1, rect.width || 0);
  };

  const clearCropFields = () => {
    cropXField.value = "";
    cropYField.value = "";
    cropSizeField.value = "";
  };

  const restorePreview = () => {
    if (!previewShell) {
      return;
    }
    if (originalPreviewMarkup.trim()) {
      previewShell.innerHTML = originalPreviewMarkup;
      previewImage = previewShell.querySelector("img");
      return;
    }
    previewShell.innerHTML = `<span>${fallbackInitial}</span>`;
    previewImage = null;
  };

  const ensurePreviewImage = (source) => {
    if (!previewShell) {
      return null;
    }
    if (!previewImage) {
      previewShell.innerHTML = "";
      previewImage = document.createElement("img");
      previewImage.alt = "Profile preview";
      previewShell.appendChild(previewImage);
    }
    previewImage.src = source;
    return previewImage;
  };

  const currentCrop = () => {
    if (!state) {
      return null;
    }
    const cropSize = state.stageSize / state.scale;
    return {
      size: cropSize,
      x: clamp(-state.offsetX / state.scale, 0, Math.max(state.naturalWidth - cropSize, 0)),
      y: clamp(-state.offsetY / state.scale, 0, Math.max(state.naturalHeight - cropSize, 0)),
    };
  };

  const constrainOffsets = () => {
    if (!state) {
      return;
    }
    const minX = Math.min(0, state.stageSize - state.displayWidth);
    const minY = Math.min(0, state.stageSize - state.displayHeight);
    state.offsetX = clamp(state.offsetX, minX, 0);
    state.offsetY = clamp(state.offsetY, minY, 0);
  };

  const syncCropFields = () => {
    const crop = currentCrop();
    if (!crop) {
      clearCropFields();
      return;
    }
    cropXField.value = crop.x.toFixed(2);
    cropYField.value = crop.y.toFixed(2);
    cropSizeField.value = crop.size.toFixed(2);
  };

  const renderPreview = () => {
    if (!previewShell || !state) {
      return;
    }
    const image = ensurePreviewImage(state.source);
    if (!image) {
      return;
    }
    const previewSize = Math.max(previewShell.clientWidth || 0, 1);
    const ratio = previewSize / state.stageSize;
    image.style.width = `${state.displayWidth * ratio}px`;
    image.style.height = `${state.displayHeight * ratio}px`;
    image.style.transform = `translate(${state.offsetX * ratio}px, ${state.offsetY * ratio}px)`;
  };

  const render = () => {
    if (!state) {
      stageImage.hidden = true;
      stageImage.removeAttribute("src");
      emptyState.hidden = false;
      stage.classList.remove("is-active", "is-dragging");
      zoomInput.disabled = true;
      zoomInput.value = "1";
      clearCropFields();
      restorePreview();
      return;
    }

    stage.classList.add("is-active");
    stageImage.hidden = false;
    emptyState.hidden = true;
    zoomInput.disabled = false;
    stageImage.src = state.source;
    stageImage.style.width = `${state.displayWidth}px`;
    stageImage.style.height = `${state.displayHeight}px`;
    stageImage.style.transform = `translate(${state.offsetX}px, ${state.offsetY}px)`;
    syncCropFields();
    renderPreview();
  };

  const applyScale = () => {
    if (!state) {
      return;
    }
    state.scale = state.baseScale * state.zoom;
    state.displayWidth = state.naturalWidth * state.scale;
    state.displayHeight = state.naturalHeight * state.scale;
  };

  const setCropCenter = (centerX, centerY) => {
    if (!state) {
      return;
    }
    const cropSize = state.stageSize / state.scale;
    const cropX = clamp(centerX - cropSize / 2, 0, Math.max(state.naturalWidth - cropSize, 0));
    const cropY = clamp(centerY - cropSize / 2, 0, Math.max(state.naturalHeight - cropSize, 0));
    state.offsetX = -cropX * state.scale;
    state.offsetY = -cropY * state.scale;
    constrainOffsets();
  };

  const updateStageMetrics = () => {
    if (!state) {
      return;
    }
    const previousCrop = currentCrop();
    state.stageSize = getStageSize();
    state.baseScale = Math.max(state.stageSize / state.naturalWidth, state.stageSize / state.naturalHeight);
    applyScale();
    if (previousCrop) {
      setCropCenter(previousCrop.x + previousCrop.size / 2, previousCrop.y + previousCrop.size / 2);
    } else {
      setCropCenter(state.naturalWidth / 2, state.naturalHeight / 2);
    }
    render();
  };

  const loadSelectedFile = (file) => {
    if (activeObjectUrl) {
      URL.revokeObjectURL(activeObjectUrl);
      activeObjectUrl = "";
    }

    if (!file) {
      state = null;
      render();
      return;
    }

    activeObjectUrl = URL.createObjectURL(file);
    const loader = new window.Image();
    loader.onload = () => {
      state = {
        source: activeObjectUrl,
        naturalWidth: loader.naturalWidth,
        naturalHeight: loader.naturalHeight,
        stageSize: getStageSize(),
        zoom: 1,
        baseScale: 1,
        scale: 1,
        displayWidth: 0,
        displayHeight: 0,
        offsetX: 0,
        offsetY: 0,
      };
      state.baseScale = Math.max(state.stageSize / state.naturalWidth, state.stageSize / state.naturalHeight);
      applyScale();
      setCropCenter(state.naturalWidth / 2, state.naturalHeight / 2);
      render();
    };
    loader.src = activeObjectUrl;
  };

  fileInput.addEventListener("change", (event) => {
    const [file] = Array.from(event.target.files || []);
    loadSelectedFile(file || null);
  });

  zoomInput.addEventListener("input", () => {
    if (!state) {
      return;
    }
    const previousCrop = currentCrop();
    state.zoom = Number.parseFloat(zoomInput.value || "1") || 1;
    applyScale();
    if (previousCrop) {
      setCropCenter(previousCrop.x + previousCrop.size / 2, previousCrop.y + previousCrop.size / 2);
    }
    render();
  });

  stage.addEventListener("pointerdown", (event) => {
    if (!state) {
      return;
    }
    dragState = {
      pointerId: event.pointerId,
      startX: event.clientX,
      startY: event.clientY,
      offsetX: state.offsetX,
      offsetY: state.offsetY,
    };
    stage.classList.add("is-dragging");
    stage.setPointerCapture(event.pointerId);
    event.preventDefault();
  });

  stage.addEventListener("pointermove", (event) => {
    if (!state || !dragState || event.pointerId !== dragState.pointerId) {
      return;
    }
    state.offsetX = dragState.offsetX + (event.clientX - dragState.startX);
    state.offsetY = dragState.offsetY + (event.clientY - dragState.startY);
    constrainOffsets();
    render();
  });

  const endDrag = (event) => {
    if (!dragState || event.pointerId !== dragState.pointerId) {
      return;
    }
    dragState = null;
    stage.classList.remove("is-dragging");
    if (stage.hasPointerCapture(event.pointerId)) {
      stage.releasePointerCapture(event.pointerId);
    }
  };

  stage.addEventListener("pointerup", endDrag);
  stage.addEventListener("pointercancel", endDrag);

  window.addEventListener("resize", () => {
    if (state) {
      updateStageMetrics();
    }
  });

  render();
})();
