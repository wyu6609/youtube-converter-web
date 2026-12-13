const assert = require("node:assert/strict");
const { execFileSync } = require("node:child_process");
const path = require("node:path");
const { chromium } = require("playwright");

async function main() {
  const browser = await chromium.launch({ channel: "chrome" });
  try {
    const page = await browser.newPage({ acceptDownloads: true });
    await page.goto(process.argv[2]);
    assert.ok(await page.locator("#engine").isHidden());
    await page.locator("#url").fill("https://youtu.be/BaW_jenozKc");
    for (const format of ["mp4", "mp3"]) {
      await page.locator('input[value="' + format + '"]').check();
      const [file] = await Promise.all([
        page.waitForEvent("download", { timeout: 15000 }), page.locator("#submit").click()
      ]);
      assert.equal(file.suggestedFilename(), "youtube-BaW_jenozKc." + format);
      const saved = path.join(process.argv[3], file.suggestedFilename());
      await file.saveAs(saved);
      const info = JSON.parse(execFileSync("ffprobe", ["-v", "error", "-show_streams", "-of", "json", saved]));
      const codecs = info.streams.map(stream => stream.codec_name).sort();
      assert.deepEqual(codecs, format === "mp4" ? ["aac", "h264"] : ["mp3"]);
      console.log("Verified download", file.suggestedFilename(), codecs);
    }
  } finally {
    await browser.close();
  }
}

main().catch(error => { console.error(error); process.exitCode = 1; });
