const linkForm = document.querySelector("#link-form");
const linkInput = document.querySelector("#video-url");
const linkResult = document.querySelector("#link-result");
const platformButtons = [...document.querySelectorAll(".platform-option")];
const processForm = document.querySelector("#process-form");
const fileInput = document.querySelector("#video-file");
const operationInput = document.querySelector("#operation");
const qualityControl = document.querySelector("#quality-control");
const formatControl = document.querySelector("#format-control");
const processButton = processForm.querySelector('button[type="submit"]');
const processLabel = document.querySelector("#process-label");
const processResult = document.querySelector("#process-result");
const previewPanel = document.querySelector("#file-preview");
const previewVideo = document.querySelector("#local-video");
const toast = document.querySelector("#toast");
const recentJobsList = document.querySelector("#recent-jobs-list");
const refreshJobsButton = document.querySelector("#refresh-jobs");
const MAX_UPLOAD_BYTES = 250 * 1024 * 1024;
const isLocalhost = ["localhost", "127.0.0.1"].includes(window.location.hostname);
const unsupportedWebLinkMessage = "Only public Instagram links are supported on the web version.";
const operationLabels = {
  compress: "Compress my video",
  convert: "Convert my video",
  thumbnail: "Create my thumbnail",
};
let selectedPlatform = "Instagram";
let objectUrl = null;
let toastTimer;

function showLinkResult(message, isError = false) {
  linkResult.textContent = message;
  linkResult.classList.toggle("is-error", isError);
  linkResult.hidden = false;
}

if (!isLocalhost) {
  document.querySelector('[data-platform="YouTube"]').hidden = true;
  document.querySelector("#link-description").textContent =
    "Paste a public Instagram Reel or video link to inspect and download in MP4.";
  linkInput.placeholder = "https://www.instagram.com/reel/...";
  document.querySelector('label[for="video-url"]').textContent = "Instagram URL";
}

function choosePlatform(platform) {
  if (!isLocalhost && platform === "YouTube") return;
  selectedPlatform = platform;
  for (const button of platformButtons) {
    const active = button.dataset.platform === platform;
    button.classList.toggle("is-selected", active);
    button.setAttribute("aria-pressed", String(active));
  }
}

function platformFromUrl(value) {
  try {
    const parsed = new URL(value.includes("://") ? value : `https://${value}`);
    const hostname = parsed.hostname.toLowerCase();
    if (["instagram.com", "www.instagram.com", "m.instagram.com"].includes(hostname)) return "Instagram";
    if (["youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com", "youtu.be"].includes(hostname)) return "YouTube";
  } catch {
    return null;
  }
  return null;
}

function isYouTubeUrl(value) {
  try {
    const parsed = new URL(value.includes("://") ? value : `https://${value}`);
    const hostname = parsed.hostname.toLowerCase();
    return hostname === "youtube.com"
      || hostname.endsWith(".youtube.com")
      || hostname === "youtu.be"
      || hostname.endsWith(".youtu.be");
  } catch {
    return false;
  }
}

platformButtons.forEach((button) => {
  button.addEventListener("click", () => choosePlatform(button.dataset.platform));
});

linkInput.addEventListener("input", () => {
  const value = linkInput.value.trim();
  if (!isLocalhost && isYouTubeUrl(value)) {
    showLinkResult(unsupportedWebLinkMessage, true);
    return;
  }
  linkResult.hidden = true;
  const detected = platformFromUrl(value);
  if (detected) choosePlatform(detected);
});

document.querySelector("#paste-button").addEventListener("click", async () => {
  try {
    linkInput.value = await navigator.clipboard.readText();
    linkInput.dispatchEvent(new Event("input"));
    linkInput.focus();
  } catch {
    linkInput.focus();
    showLinkResult("Clipboard access is unavailable here. Paste your link into the field.", true);
  }
});

linkForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const url = linkInput.value.trim();
  if (!url) return;
  if (!isLocalhost && isYouTubeUrl(url)) {
    showLinkResult(unsupportedWebLinkMessage, true);
    return;
  }
  const submitButton = linkForm.querySelector('button[type="submit"]');
  submitButton.disabled = true;
  submitButton.querySelector("span:first-child").textContent = "Checking...";
  linkResult.hidden = true;

  try {
    const response = await fetch("/api/inspect-link", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ url }),
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail || "This link could not be validated.");
    choosePlatform(result.platform);
    showLinkResult(result.message);
  } catch (error) {
    showLinkResult(error.message || "Unable to check this link. Try again.", true);
  } finally {
    submitButton.disabled = false;
    submitButton.querySelector("span:first-child").textContent = "Check link";
  }
});

function formatJobDate(value) {
  const date = new Date(`${value.replace(" ", "T")}Z`);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString();
}

function renderRecentJobs(jobs) {
  recentJobsList.replaceChildren();
  if (!jobs.length) {
    const empty = document.createElement("p");
    empty.className = "jobs-empty";
    empty.textContent = "Your completed video jobs will show up here.";
    recentJobsList.append(empty);
    return;
  }

  for (const job of jobs) {
    const item = document.createElement("article");
    item.className = "recent-job";
    const details = document.createElement("div");
    details.className = "recent-job-details";
    const name = document.createElement("h3");
    name.textContent = job.output_filename;
    const metadata = document.createElement("p");
    metadata.textContent = `${job.operation} · ${formatJobDate(job.created_at)}`;
    const download = document.createElement("a");
    download.className = "recent-job-download";
    download.href = job.download_url;
    download.textContent = "Download";
    download.setAttribute("download", job.output_filename);
    details.append(name, metadata);
    item.append(details, download);
    recentJobsList.append(item);
  }
}

async function loadRecentJobs() {
  refreshJobsButton.disabled = true;
  recentJobsList.setAttribute("aria-busy", "true");
  try {
    const response = await fetch("/api/jobs");
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail || "Could not load recent jobs.");
    renderRecentJobs(result.jobs);
  } catch (error) {
    const message = document.createElement("p");
    message.className = "jobs-empty is-error";
    message.textContent = error.message || "Could not load recent jobs.";
    recentJobsList.replaceChildren(message);
  } finally {
    refreshJobsButton.disabled = false;
    recentJobsList.removeAttribute("aria-busy");
  }
}

refreshJobsButton.addEventListener("click", loadRecentJobs);
loadRecentJobs();

document.querySelectorAll("[data-modal]").forEach((link) => {
  link.addEventListener("click", (event) => {
    event.preventDefault();
    document.getElementById(link.dataset.modal).showModal();
  });
});

document.querySelectorAll(".info-dialog").forEach((dialog) => {
  dialog.querySelectorAll(".dialog-close, .dialog-done").forEach((button) => {
    button.addEventListener("click", () => dialog.close());
  });
  dialog.addEventListener("click", (event) => {
    if (event.target === dialog) dialog.close();
  });
});

function chooseOperation(operation) {
  operationInput.value = operation;
  for (const button of document.querySelectorAll(".operation-option")) {
    const active = button.dataset.operation === operation;
    button.classList.toggle("is-selected", active);
    button.setAttribute("aria-pressed", String(active));
  }
  qualityControl.hidden = operation !== "compress";
  formatControl.hidden = operation !== "convert";
  processLabel.textContent = operationLabels[operation];
  processResult.hidden = true;
}

document.querySelectorAll(".operation-option").forEach((button) => {
  button.addEventListener("click", () => chooseOperation(button.dataset.operation));
});

document.querySelectorAll("[data-select-operation]").forEach((link) => {
  link.addEventListener("click", () => chooseOperation(link.dataset.selectOperation));
});

function formatBytes(bytes) {
  if (bytes < 1024 * 1024) return `${Math.max(1, Math.round(bytes / 1024))} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function clearFilePreview() {
  if (objectUrl) URL.revokeObjectURL(objectUrl);
  objectUrl = null;
  fileInput.value = "";
  previewVideo.removeAttribute("src");
  previewVideo.load();
  previewPanel.hidden = true;
  processResult.hidden = true;
}

function setSelectedFile(file) {
  if (!file) return;
  if (file.size > MAX_UPLOAD_BYTES) {
    fileInput.value = "";
    showToast("That file is over the 250 MB upload limit.");
    return;
  }
  if (objectUrl) URL.revokeObjectURL(objectUrl);
  objectUrl = URL.createObjectURL(file);
  previewVideo.src = objectUrl;
  document.querySelector("#file-name").textContent = file.name;
  const meta = document.querySelector("#file-meta");
  meta.textContent = `${formatBytes(file.size)} · Reading video details…`;
  previewVideo.onloadedmetadata = () => {
    const duration = Number.isFinite(previewVideo.duration)
      ? `${Math.floor(previewVideo.duration / 60)}:${String(Math.floor(previewVideo.duration % 60)).padStart(2, "0")}`
      : "Duration unavailable";
    meta.textContent = `${formatBytes(file.size)} · ${previewVideo.videoWidth} × ${previewVideo.videoHeight} · ${duration}`;
  };
  previewPanel.hidden = false;
  processResult.hidden = true;
}

fileInput.addEventListener("change", () => setSelectedFile(fileInput.files[0]));
document.querySelector("#clear-file").addEventListener("click", clearFilePreview);

const uploadZone = document.querySelector("#upload-zone");
for (const eventName of ["dragenter", "dragover"]) {
  uploadZone.addEventListener(eventName, (event) => {
    event.preventDefault();
    uploadZone.classList.add("is-dragging");
  });
}
for (const eventName of ["dragleave", "drop"]) {
  uploadZone.addEventListener(eventName, (event) => {
    event.preventDefault();
    uploadZone.classList.remove("is-dragging");
  });
}
uploadZone.addEventListener("drop", (event) => {
  const file = event.dataTransfer.files[0];
  if (!file) return;
  const transfer = new DataTransfer();
  transfer.items.add(file);
  fileInput.files = transfer.files;
  setSelectedFile(file);
});

processForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const file = fileInput.files[0];
  if (!file) {
    showToast("Choose a video file to get started.");
    return;
  }
  if (file.size > MAX_UPLOAD_BYTES) {
    showToast("That file is over the 250 MB upload limit.");
    return;
  }

  processButton.disabled = true;
  processLabel.textContent = "Processing video…";
  processResult.hidden = true;
  processResult.classList.remove("is-error");
  const body = new FormData(processForm);

  try {
    const response = await fetch("/api/process", { method: "POST", body });
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail || "Video processing failed.");
    processResult.textContent = `Done — your ${result.operation} is ready. `;
    const downloadLink = document.createElement("a");
    downloadLink.href = result.download_url;
    downloadLink.textContent = `Download ${result.output_filename} (${formatBytes(result.output_size_bytes)})`;
    downloadLink.setAttribute("download", result.output_filename);
    processResult.append(downloadLink);
    processResult.hidden = false;
    await loadRecentJobs();
  } catch (error) {
    processResult.textContent = error.message || "Video processing failed. Try another file.";
    processResult.classList.add("is-error");
    processResult.hidden = false;
  } finally {
    processButton.disabled = false;
    processLabel.textContent = operationLabels[operationInput.value];
  }
});

function showToast(message) {
  toast.textContent = message;
  toast.hidden = false;
  window.clearTimeout(toastTimer);
  toastTimer = window.setTimeout(() => { toast.hidden = true; }, 3500);
}



// --- INSTUBE_REAL_DL ---
(() => {
  function findLinkInput() {
    const inputs = Array.from(document.querySelectorAll("input"));
    return inputs.find((el) => {
      const v = (el.value || "").toLowerCase();
      const p = (el.placeholder || "").toLowerCase();
      return v.includes("youtu") || v.includes("instagram") || p.includes("link") || p.includes("url") || el.type === "url";
    }) || inputs[0];
  }

  function getOrCreatePanel(anchorEl) {
    let panel = document.getElementById("instube-dl-panel");
    if (!panel) {
      panel = document.createElement("div");
      panel.id = "instube-dl-panel";
      const container = anchorEl.closest("form") || anchorEl.parentElement;
      container.insertAdjacentElement("afterend", panel);
    }
    return panel;
  }

  async function handleInspect(triggerEl) {
    const input = findLinkInput();
    if (!input) return false;
    const url = (input.value || "").trim();
    if (!isLocalhost && isYouTubeUrl(url)) {
      showLinkResult(unsupportedWebLinkMessage, true);
      return true;
    }
    if (!url || (!url.toLowerCase().includes("youtu") && !url.toLowerCase().includes("instagram"))) {
      return false;
    }

    const panel = getOrCreatePanel(triggerEl);
    panel.innerHTML = `<div class="dl-status">Fetching video details...</div>`;

    try {
      const res = await fetch("/api/ytdlp-inspect", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ url }),
      });
      const data = await res.json();
      if (!res.ok) {
        panel.innerHTML = `<div class="dl-error">${data.detail || "Could not inspect this link."}</div>`;
        return true;
      }

      const optionsHtml = (data.formats || [])
        .map((f) => `<option value="${f.id}">${f.label}</option>`)
        .join("");

      panel.innerHTML = `
        <div class="dl-card">
          ${data.thumbnail ? `<img class="dl-thumb" src="${data.thumbnail}" alt="Thumbnail" />` : ""}
          <div class="dl-meta">
            <span>${data.platform}</span>
            ${data.duration ? `<span>• ${data.duration}</span>` : ""}
            ${data.uploader ? `<span>• ${data.uploader}</span>` : ""}
          </div>
          <h4 class="dl-title">${data.title}</h4>
          <div class="dl-controls">
            <select id="instube-fmt-select">${optionsHtml}</select>
            <button type="button" id="instube-start-dl" class="dl-btn">Download Now</button>
          </div>
          <div id="instube-dl-status" class="dl-status"></div>
        </div>
      `;

      const dlBtn = document.getElementById("instube-start-dl");
      const fmtSel = document.getElementById("instube-fmt-select");
      const statusEl = document.getElementById("instube-dl-status");

      dlBtn.addEventListener("click", async () => {
        dlBtn.disabled = true;
        dlBtn.textContent = "Downloading...";
        statusEl.textContent = "Downloading and processing video with FFmpeg. Please wait...";
        try {
          const dRes = await fetch("/api/ytdlp-download", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ url, format_id: fmtSel.value }),
          });
          const dData = await dRes.json();
          if (!dRes.ok) {
            statusEl.innerHTML = `<span class="dl-error">${dData.detail || "Download failed."}</span>`;
          } else {
            const a = document.createElement("a");
            a.href = dData.download_url;
            a.download = dData.filename;
            document.body.appendChild(a);
            a.click();
            a.remove();
            statusEl.innerHTML = `Ready! <a class="dl-direct" href="${dData.download_url}" download="${dData.filename}">Click here to save ${dData.filename}</a>`;
          }
        } catch (err) {
          statusEl.innerHTML = `<span class="dl-error">Network error while downloading.</span>`;
        } finally {
          dlBtn.disabled = false;
          dlBtn.textContent = "Download Now";
        }
      });
    } catch (err) {
      panel.innerHTML = `<div class="dl-error">Server error while fetching video info.</div>`;
    }
    return true;
  }

  document.addEventListener("click", (e) => {
    const btn = e.target.closest("button, [role='button']");
    if (!btn) return;
    const label = (btn.textContent || "").toLowerCase();
    if (label.includes("check link") || label.includes("inspect") || label.includes("fetch")) {
      const input = findLinkInput();
      if (input && (input.value || "").trim()) {
        e.preventDefault();
        e.stopPropagation();
        e.stopImmediatePropagation();
        handleInspect(btn);
      }
    }
  }, true);

  document.addEventListener("submit", (e) => {
    const input = findLinkInput();
    if (input && e.target.contains(input) && (input.value || "").trim()) {
      e.preventDefault();
      e.stopPropagation();
      e.stopImmediatePropagation();
      handleInspect(input);
    }
  }, true);
})();
