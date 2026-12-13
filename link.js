"use strict";

// Return only the video ID. Never pass arbitrary URLs to a provider.
function videoId(value) {
  if (typeof value !== "string" || value.length > 2048) return null;
  let input = value.trim();
  if (!input || /[\s\\]/.test(input)) return null;
  if (!/^https?:\/\//i.test(input)) input = "https://" + input;
  let url;
  try { url = new URL(input); } catch { return null; }
  if (url.port || url.username || url.password || input.split("/")[2].includes("@")) return null;
  const parts = url.pathname.replace(/\/$/, "").slice(1).split("/");
  let id;
  if (url.hostname === "youtu.be" && parts.length === 1) {
    id = parts[0];
  } else if (["youtube.com", "www.youtube.com", "music.youtube.com", "m.youtube.com"].includes(url.hostname)) {
    if (parts.length === 1 && parts[0] === "watch" && url.searchParams.getAll("v").length === 1) {
      id = url.searchParams.get("v");
    } else if (parts.length === 2 && ["shorts", "embed", "live"].includes(parts[0])) {
      id = parts[1];
    }
  }
  return typeof id === "string" && /^[a-zA-Z0-9_-]{11}$/.test(id) ? id : null;
}

function conversion(value, format) {
  const id = videoId(value);
  if (!id || !["mp3", "mp4"].includes(format)) return null;
  const url = "https://www.youtube.com/watch?v=" + id;
  const target = format === "mp3"
    ? "https://samplecut.app/?url=" + encodeURIComponent(url)
    : "https://cobalt.wbreiler.com/#" + encodeURIComponent(url);
  return { id, url, format, target };
}

if (typeof module !== "undefined") module.exports = { videoId, conversion };
