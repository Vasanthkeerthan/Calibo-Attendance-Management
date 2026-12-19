import { fillAccount } from "./testAccounts.mjs";
import assert from "node:assert/strict";
import { mkdir } from "node:fs/promises";

export async function checkBranding(page, role, url, click) {
  const dir = "../phase3-local/branding";
  await mkdir(dir, { recursive: true });
  const resize = async (width, height) => {
    await page.setViewportSize({ width, height });
    await page.waitForTimeout(450);
  };
  const shot = async (name, selector) => {
    const logo = page.locator(selector + " .calibo-logo img").first();
    await logo.waitFor();
    await page.evaluate(() => document.fonts.ready);
    await logo.evaluate((img) => img.decode());
    await logo.evaluate((img) => Promise.all(
      (img.closest("dialog")?.getAnimations() ?? []).map((animation) => animation.finished),
    ));
    const result = await logo.evaluate((img) => {
      const box = img.getBoundingClientRect();
      const parent = img.closest(".calibo-logo");
      return {
        square: box.width === box.height && box.width >= 30,
        visible: box.left >= 0 && box.right <= innerWidth,
        textFits: parent.scrollWidth <= parent.clientWidth + 1,
        overflow: document.documentElement.scrollWidth - innerWidth,
        usedMaster: performance.getEntriesByType("resource").some((r) => r.name.endsWith("/calibo-logo.png")),
      };
    });
    if(!result.square) console.log(name,await logo.boundingBox());
    assert.deepEqual(
      result,
      { square: true, visible: true, textFits: true, overflow: 0, usedMaster: false },
      role + " " + name,
    );
    await page.screenshot({ path: dir + "/" + role + "-" + name + ".png", animations: "disabled" });
  };
  const base = "/" + role.toLowerCase();
  if (role === "Admin") {
    for (const [route, name] of [
      ["login", "login"],
      ["forgot-password", "recovery"],
    ]) {
      await page.goto(url + "/" + route);
      await shot(name, ".access");
      await resize(360, 800);
      await shot(name + "-mobile", ".access");
      await resize(1440, 900);
    }
    const icon = await page.locator('link[rel="icon"]').getAttribute("href");
    assert.equal(icon, "/branding/favicon.png");
    for (const path of [
      icon,
      "/branding/apple-touch-icon.png",
      "/branding/icon-192.png",
      "/branding/icon-512.png",
      "/branding/calibo-logo.webp",
    ]) {
      await page.evaluate(async (path) => {
        const img = new Image();
        img.src = path;
        await img.decode();
        if (img.naturalWidth !== img.naturalHeight) throw Error("Non-square icon");
      }, path);
    }
  }
  await page.goto(url + "/login");
  await fillAccount(page, role);
  await click("Sign in");
  await page.waitForURL(url + base);
  await page.locator(".apexcharts-svg").first().waitFor();
  await page.waitForTimeout(800);
  await shot("desktop", "aside");
  await click("Collapse sidebar");
  await page.waitForTimeout(550);
  await shot("collapsed", "aside");
  await click("Expand sidebar");
  await page.waitForTimeout(450);
  await click("Toggle theme");
  await page.waitForTimeout(900);
  await shot("dark", "aside");
  await resize(360, 800);
  await shot("mobile-dark", ".command");
  await click("Toggle theme");
  await resize(390, 844);
  await shot("mobile", ".command");
  await click("Open navigation");
  await shot("drawer", "dialog");
  await page.keyboard.press("Escape");
  await resize(1440, 900);
  if (role !== "Learner") {
    await page.goto(url + base + "/reports");
    await page.locator("tbody tr").first().waitFor();
    await page.emulateMedia({ media: "print" });
    await shot("print", ".report-brand");
    await page.pdf({
      path: dir + "/" + role + "-report.pdf",
      landscape: true,
      format: "A4",
      printBackground: true,
    });
    await page.emulateMedia({ media: "screen" });
  }
  if (role === "Learner") {
    await page.route("**/api/learner/dashboard", async (route) => {
      await new Promise((resolve) => setTimeout(resolve, 1700));
      await route.continue();
    });
    await page.goto(url + base);
    await shot("loading", "main .skeleton-grid");
    await page.locator(".bento").waitFor();
  }
  console.log(role, "branding checks passed");
}
