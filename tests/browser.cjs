const assert = require("node:assert/strict");
const { chromium } = require("playwright");

async function main() {
  const browser = await chromium.launch({ channel: "chrome" });
  try {
    const context = await browser.newContext({ viewport: { width: 390, height: 844 } });
    const page = await context.newPage();
    const errors = [];
    page.on("pageerror", error => errors.push(error.message));
    // Check the published site. Intercept provider navigation before it can submit media.
    await context.route(/^https:\/\/(cobalt\.wbreiler\.com|samplecut\.app)\//, route =>
      route.fulfill({ status: 200, contentType: "text/html", body: "<p>Provider reached</p>" }));
    const response = await page.goto("https://wyu6609.github.io/youtube-converter-web/");
    assert.equal(response.status(), 200);
    assert.match(await page.title(), /Cutwave/);
    console.log("Published site returned HTTP 200 at", page.url());
    await page.locator("#submit").waitFor();
    for (const width of [320, 390, 1280]) {
      await page.setViewportSize({ width, height: 844 });
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    }
    await page.locator("#help").click();
    assert.ok(await page.locator("dialog").isVisible());
    await page.keyboard.press("Escape");
    await page.locator("#url").fill("https://example.com/watch?v=BaW_jenozKc");
    await page.locator("#submit").click();
    assert.match(await page.locator("#status").textContent(), /one YouTube/);
    await page.locator("#url").fill("https://youtu.be/BaW_jenozKc?si=secret");
    for (const [fmt, host] of [["mp4", "cobalt.wbreiler.com"], ["mp3", "samplecut.app"]]) {
      await page.locator('input[value="' + fmt + '"]').check();
      assert.match(await page.locator("#submit").innerText(), new RegExp(fmt, "i"));
      const [out] = await Promise.all([context.waitForEvent("page"), page.locator("#submit").click()]);
      await out.waitForLoadState();
      const url = new URL(out.url());
      assert.equal(url.hostname, host);
      assert.equal(decodeURIComponent(url.hash.slice(1)) || url.searchParams.get("url"),
                   "https://www.youtube.com/watch?v=BaW_jenozKc");
      await out.close();
      console.log("Checked", fmt, "provider handoff without sending media");
    }
    await page.locator("#paste").click();
    assert.equal(await page.locator("#url").inputValue(), "");
    assert.deepEqual(errors, []);
    console.log("Layout and controls passed");
  } finally {
    await browser.close();
  }
}

main().catch(error => { console.error(error); process.exitCode = 1; });
