(function () {
  const notify = (message, type = "info") => {
    if (window.siteUI?.toast) {
      window.siteUI.toast(message, type);
      return;
    }
    window.alert(message);
  };

  const fileInput = document.querySelector("[data-selfie-input]");
  const startButton = document.querySelector("[data-camera-start]");
  const captureButton = document.querySelector("[data-camera-capture]");
  const clearButton = document.querySelector("[data-camera-clear]");
  const video = document.querySelector("[data-camera-video]");
  const canvas = document.querySelector("[data-camera-canvas]");
  const preview = document.querySelector("[data-camera-preview]");
  const hiddenInput = document.querySelector("[data-camera-data]");
  const selectAll = document.querySelector("[data-select-all]");
  const checkboxes = Array.from(document.querySelectorAll("[data-photo-select]"));
  const selectedInput = document.querySelector("[data-selected-photos]");

  let mediaStream = null;

  const syncSelectedPhotos = () => {
    if (!selectedInput) {
      return;
    }
    const selected = checkboxes.filter((checkbox) => checkbox.checked).map((checkbox) => checkbox.value);
    selectedInput.value = selected.join(",");
  };

  checkboxes.forEach((checkbox) => checkbox.addEventListener("change", syncSelectedPhotos));

  selectAll?.addEventListener("click", () => {
    const shouldCheck = selectAll.dataset.checked !== "true";
    checkboxes.forEach((checkbox) => {
      checkbox.checked = shouldCheck;
    });
    selectAll.dataset.checked = shouldCheck ? "true" : "false";
    selectAll.textContent = shouldCheck ? "Clear selection" : "Select all";
    syncSelectedPhotos();
  });

  const stopCamera = () => {
    if (!mediaStream) {
      return;
    }
    mediaStream.getTracks().forEach((track) => track.stop());
    mediaStream = null;
  };

  fileInput?.addEventListener("change", () => {
    if (hiddenInput && fileInput.files && fileInput.files.length) {
      hiddenInput.value = "";
    }
  });

  startButton?.addEventListener("click", async () => {
    try {
      mediaStream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: "user" },
        audio: false,
      });
      video.srcObject = mediaStream;
      await video.play();
      notify("Camera ready. Position one face in frame.", "success");
    } catch (error) {
      notify("Camera access could not be started. Please upload a selfie instead.", "error");
    }
  });

  captureButton?.addEventListener("click", () => {
    if (!mediaStream || !video || !canvas || !hiddenInput) {
      notify("Start the camera first.", "warning");
      return;
    }

    const context = canvas.getContext("2d");
    canvas.width = video.videoWidth || 720;
    canvas.height = video.videoHeight || 540;
    context.drawImage(video, 0, 0, canvas.width, canvas.height);
    hiddenInput.value = canvas.toDataURL("image/jpeg", 0.92);
    preview?.classList.add("is-visible");
    if (fileInput) {
      fileInput.value = "";
    }
    stopCamera();
    notify("Camera capture saved.", "success");
  });

  clearButton?.addEventListener("click", () => {
    if (!hiddenInput || !canvas) {
      return;
    }
    hiddenInput.value = "";
    const context = canvas.getContext("2d");
    context.clearRect(0, 0, canvas.width, canvas.height);
    preview?.classList.remove("is-visible");
  });

  window.addEventListener("beforeunload", stopCamera);
  syncSelectedPhotos();
})();
