"use strict";

const $ = selector => document.querySelector(selector);
const form = $("#converter");
const input = $("#url");
const submit = $("#submit");
const choice = $("#engine");
const feedback = $("#status");
const link = $("#download");
const guide = $("dialog");
const localPage = ["127.0.0.1", "localhost"].includes(location.hostname) && location.protocol === "http:";
const isDirect = () => localPage || choice.value === "local";
const format = () => form.elements.format.value;
let objectUrl;
let busy = false;

function statusText(message, error = false) {
  feedback.textContent = message;
  feedback.hidden = !message;
  feedback.dataset.error = String(error);
}

function resetResult() {
  if (objectUrl) URL.revokeObjectURL(objectUrl);
  objectUrl = undefined;
  link.hidden = true;
  link.removeAttribute("href");
  input.removeAttribute("aria-invalid");
  statusText("");
}

function update() {
  const video = format() === "mp4";
  $("#valid").hidden = !videoId(input.value);
  $("#paste").textContent = input.value ? "Clear" : "Paste";
  $("#setup").hidden = localPage || !isDirect();
  $("#submit span").textContent = busy ? "Converting…" :
    (isDirect() ? "Download " : "Get ") + format().toUpperCase();
  $("#disclosure").textContent = isDirect()
    ? (localPage ? "Processed here. Up to 30 minutes and 150 MB." : "Requires the local app running on this computer.")
    : video
      ? "Opens Cobalt (cobalt.wbreiler.com) in a new tab with your video link."
      : "Opens Samplecut in a new tab with your link. Choose MP3 and the full track.";
}

function setBusy(value) {
  busy = value;
  submit.disabled = choice.disabled = $("fieldset").disabled = $("#paste").disabled = value;
  input.readOnly = value;
  form.setAttribute("aria-busy", String(value));
  update();
}

$("#help").onclick = $("#setup").onclick = () => guide.showModal();
$("#paste").onclick = async () => {
  resetResult();
  if (input.value) {
    input.value = "";
  } else {
    try {
      const value = await navigator.clipboard.readText();
      if (busy || input.value) return;
      input.value = value.trim();
    } catch {
      statusText("Paste your link in the field using your keyboard or phone.", true);
    }
  }
  input.focus();
  update();
};

form.addEventListener("input", () => { if (!busy) { resetResult(); update(); } });
form.addEventListener("change", event => {
  if (!busy && event.target !== input) { resetResult(); update(); }
});

async function directDownload(job) {
  const api = localPage ? "" : "http://127.0.0.1:8723";
  const abort = new AbortController();
  const timeout = setTimeout(() => abort.abort(), 600000);
  setBusy(true);
  statusText("Preparing your download. Longer videos can take several minutes.");
  try {
    const response = await fetch(api + "/api/convert", {
      method: "POST", redirect: "error", credentials: "omit",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ url: job.url, format: job.format }),
      signal: abort.signal
    });
    if (!response.ok) {
      const info = await response.json().catch(() => ({}));
      statusText(info.error || "Conversion failed. Check that the local app is running.", true);
      return;
    }
    const mime = job.format === "mp4" ? "video/mp4" : "audio/mpeg";
    if (response.headers.get("Content-Type")?.split(";")[0] !== mime) {
      statusText("The local app did not return the expected media format.", true);
      return;
    }
    const file = await response.blob();
    if (!file.size) { statusText("The file was empty. Try another video.", true); return; }
    objectUrl = URL.createObjectURL(file);
    link.href = objectUrl;
    link.download = "youtube-" + job.id + "." + job.format;
    link.hidden = false;
    statusText("Your " + job.format.toUpperCase() + " is ready.");
    link.click();
  } catch (error) {
    statusText(error.name === "AbortError" ? "Conversion timed out. Try a shorter video."
      : (localPage ? "Connection lost. Restart the local app, then try again."
        : "Could not reach the local app. Start it and use the window it opens, or select Web service."), true);
  } finally {
    clearTimeout(timeout);
    setBusy(false);
  }
}

form.addEventListener("submit", event => {
  event.preventDefault();
  if (busy) return;
  resetResult();
  const job = conversion(input.value, format());
  if (!job) {
    input.setAttribute("aria-invalid", "true");
    statusText("Paste a link to one YouTube video or Short.", true);
    input.focus();
    return;
  }
  if (isDirect()) { directDownload(job); return; }
  const destination = document.createElement("a");
  destination.href = job.target;
  destination.target = "_blank";
  destination.rel = "noopener noreferrer";
  destination.click();
  statusText(job.format === "mp4"
    ? "Finish in Cobalt. Use Auto and H.264 for MP4. If no tab opens, allow pop-ups or use This computer."
    : "Finish in Samplecut. Select MP3 and the full track. If no tab opens, allow pop-ups or use This computer.");
});

if (localPage) {
  choice.value = "local";
  $("#method").hidden = true;
}
setBusy(false);

// A pair of tapered waveforms around the converter.
const canvas = $("canvas");
function wave() {
  const width = canvas.clientWidth, height = canvas.clientHeight;
  const scale = Math.min(window.devicePixelRatio || 1, 2);
  canvas.width = width * scale;
  canvas.height = height * scale;
  const ctx = canvas.getContext("2d");
  if (!ctx) return;
  ctx.scale(scale, scale);
  const gap = Math.min(325, width * .32);
  const reach = width / 2 - gap;
  for (const side of [-1, 1]) {
    for (let j = 0; j < 44; j++) {
      ctx.beginPath();
      const phase = j / 43;
      for (let d = 0; d <= reach + 2; d += 2) {
        const x = d / reach;
        const amp = height * (.04 + .32 * Math.sin(Math.PI * x));
        const y = height * .5 + amp * Math.sin(6.1 * x + side * .69 + phase * 2.3)
          + (phase - .5) * height * .14 * Math.cos(5 * x);
        ctx.lineTo(width / 2 + side * (gap + d), y);
      }
      const grad = ctx.createLinearGradient(width / 2 + side * gap, 0, width / 2 + side * width / 2, 0);
      grad.addColorStop(0, "rgba(190,255,115,0)");
      grad.addColorStop(.55, "rgba(176,246,111," + (.15 + phase * .4) + ")");
      grad.addColorStop(1, "rgba(48,201,152,.22)");
      ctx.lineWidth = .9;
      ctx.strokeStyle = grad;
      ctx.stroke();
    }
  }
}
wave();
window.addEventListener("resize", wave);
