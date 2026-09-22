import { chromium } from "@playwright/test";
import { mkdir } from "node:fs/promises";

const browser = await chromium.launch({ headless: true });
try {
  const page = await browser.newPage({
    viewport: { width: 1280, height: 640 },
    deviceScaleFactor: 1,
  });
  await page.goto(
    process.env.SOCIAL_PREVIEW_URL || "http://127.0.0.1:3007/northstar/",
  );
  await page.locator(".hero-number").waitFor();
  await page.evaluate(() => document.fonts.ready);
  await mkdir("../docs", { recursive: true });
  await page.screenshot({ path: "../docs/social-preview.png" });
} finally {
  await browser.close();
}
