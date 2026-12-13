const assert = require("node:assert/strict");
const test = require("node:test");
const { videoId, conversion } = require("../link.js");
const id = "BaW_jenozKc";
const watch = "https://www.youtube.com/watch?v=" + id;

test("parse single videos, shared, music, embedded, live and Shorts URLs", () => {
  for (const url of [watch, watch + "&list=abc", "youtu.be/" + id + "?si=test",
    "https://music.youtube.com/watch?v=" + id, "https://youtube.com/live/" + id,
    "https://m.youtube.com/shorts/" + id, "youtube.com/embed/" + id + "/"]) {
    assert.equal(videoId(url), id);
  }
});

test("reject other hosts, ambiguous videos, credentials, ports and scripts", () => {
  for (const url of [null, "", watch + "&v=" + id, watch + "x",
    "https://youtube.com.evil.com/watch?v=" + id, "https://evil.com@youtube.com/watch?v=" + id,
    "https://youtu.be:8888/" + id, "https://youtube.com/playlist?list=abc",
    "javascript:alert(1)", "https://youtu.be/" + id + "/extra", "http://127.0.0.1/"]) {
    assert.equal(videoId(url), null, url);
  }
  assert.equal(conversion(watch, "exe"), null);
});

test("send only a canonical watch URL to the chosen provider", () => {
  const src = "https://youtu.be/" + id + "?si=private&t=98";
  const audio = new URL(conversion(src, "mp3").target);
  const video = new URL(conversion(src, "mp4").target);
  assert.equal(audio.origin, "https://samplecut.app");
  assert.equal(audio.searchParams.get("url"), watch);
  assert.equal(video.origin, "https://cobalt.wbreiler.com");
  assert.equal(decodeURIComponent(video.hash.slice(1)), watch);
});
