import { fillAccount } from "./testAccounts.mjs";
import { checkBranding } from "./branding.mjs";
import { chromium } from "playwright-core";
import assert from "node:assert/strict";
import { createServer } from "vite";
import { mkdir, writeFile } from "node:fs/promises";
const port = Number(process.argv[2]);
assert(Number.isInteger(port) && port > 0);
const vite = await createServer({
  cacheDir: process.argv.includes("--scan") ? "node_modules/.vite-scan" : "node_modules/.vite-capture",
  server: { host: "127.0.0.1", port: 5791, proxy: { "/api": "http://127.0.0.1:" + port } },
});
await vite.listen();
const url = vite.resolvedUrls.local[0].slice(0, -1);
const scan = process.argv.includes("--scan");
const dir = "../phase3-local/" + (scan ? "accessibility" : "after");
await mkdir(dir, { recursive: true });
const browser = await chromium.launch({ channel: "msedge" });
const errors = [];
const roles = {
  Admin: ["operations", "intelligence", "batches", "trainers", "learners", "attendance", "leaves", "reports", "settings"],
  Trainer: ["operations", "intelligence", "batches", "mark-attendance", "history", "leaves", "reports"],
  Learner: ["commitment", "profile-360", "calendar", "apply-leave", "leaves"],
};
try {
  for (const [role, paths] of Object.entries(roles)) {
    const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
    page.setDefaultTimeout(12000);
    page.on("pageerror", (e) => errors.push(e.message));
    page.on("console", (m) => {
      if (m.type() === "error") errors.push(m.text().slice(0, 90));
    });
    page.on("response", (r) => {
      if (!r.ok() && r.status() >= 400) errors.push(r.status() + " " + new URL(r.url()).pathname);
    });
    const base = "/" + role.toLowerCase();
    const click = (name) => page.getByRole("button", { name, exact: true }).first().click();
    if (process.argv.includes("--branding")) {
      await checkBranding(page, role, url, click);
      await page.close();
      continue;
    }
    const check = async (name) => {
      if (scan) return;
      for (const [width, height] of [
        [1920, 1080],
        [1440, 900],
        [1280, 800],
        [1024, 768],
        [768, 1024],
        [390, 844],
        [360, 800],
      ]) {
        await page.setViewportSize({ width, height });
        await page.waitForTimeout(["dashboard", "dark", "notifications"].includes(name) ? 400 : 110);
        const extra = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
        if (name === "dashboard") {
          const tall = await page.locator(".dashboard-heading .btn").evaluateAll(nodes =>
            nodes.some(button => button.getBoundingClientRect().height > 80));
          if (tall) errors.push([role, name, width, "wrapped dashboard actions"]);
        }
        if (extra > 0) errors.push([role, name, width, extra]);
        if (
          name === "calendar" &&
          (await page
            .locator(".calendar-cell")
            .evaluateAll((cells) => cells.some((cell) => cell.scrollWidth > cell.clientWidth)))
        )
          errors.push(["calendar overlap", width]);
        if (
          name === "mark-attendance" &&
          (await page.locator(".table-responsive").evaluate((el) => el.scrollWidth > el.clientWidth))
        )
          errors.push(["marking overflow", width]);
        if (width === 390 && ["dashboard", "calendar", "mark-attendance"].includes(name))
          await page.screenshot({ path: dir + "/" + role + "-" + name + "-mobile.png", fullPage: false });
      }
      await page.setViewportSize({ width: 1440, height: 900 });
    };
    const capture = async (name) => {
      await page.waitForLoadState("networkidle");
      await page.waitForTimeout(500);
      if (!["login", "recovery"].includes(name)) assert(await page.locator("main").innerText());
      if (name === "dark") {
        for (const label of await page
          .locator(".apexcharts-xaxis-texts-g text, .apexcharts-yaxis-texts-g text, .apexcharts-legend-text")
          .evaluateAll((labels) =>
            labels.map((el) =>
              el.tagName === "text" ? getComputedStyle(el).fill : getComputedStyle(el).color,
            ),
          )) {
          if (!label.startsWith("rgb(212, 221, 241)")) errors.push([role, "dark chart label", label]);
        }
      }
      if (scan) {
        if (!(await page.evaluate(() => !!window.axe)))
          await page.addScriptTag({ path: "node_modules/axe-core/axe.min.js" });
        const violations = await page.evaluate(async () =>
          (
            await window.axe.run({
              runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"] },
            })
          ).violations.map((v) => [
            v.id,
            v.nodes.length,
            v.nodes.slice(0, 3).map((n) => [n.target, n.failureSummary]),
          ]),
        );
        await writeFile(dir + "/" + role + "-" + name + ".json", JSON.stringify(violations));
        if (violations.length) errors.push([role, name, violations.map((v) => v[0])]);
      } else await page.screenshot({ path: dir + "/" + role + "-" + name + ".png", fullPage: true });
      await check(name);
    };
    await page.goto(url + "/login");
    if (role === "Admin") {
      await capture("login");
      await page.goto(url + "/forgot-password");
      await capture("recovery");
      await page.goto(url + "/login");
    }
    await fillAccount(page, role);
    await click("Sign in");
    await page.waitForURL(url + base);
    await page.locator(".apexcharts-svg").first().waitFor();
    await capture("dashboard");
    {
      await click("Toggle theme");
      await capture("dark");
      await click("Toggle theme");
    }
    await page.getByRole("button", { name: /^Notifications/ }).click();
    await capture("notifications");
    await page.keyboard.press("Escape");
    if (role === "Admin") {
      await click("Present overview");
      await capture("overview");
      await click("Exit presentation");
    }
    const widget = role === "Learner" ? "commitment" : "operations";
    await click("Hide " + widget + " widgets");
    await click("Show " + widget + " widgets");
    await click("Calibo Assistant");
    const suggestion = page.locator("dialog .btn-outline-primary").first();
    await suggestion.click();
    await page.locator(".assistant-msg").nth(1).waitFor();
    await capture("assistant");
    await page.keyboard.press("Escape");
    for (const path of [...paths, "/profile", "/change-password"]) {
      await page.goto(url + (path.startsWith("/") ? path : base + "/" + path));
      await page.locator("main").waitFor();
      await capture(path.replace("/", ""));
      if (path === "operations" && role === "Admin") {
        await page.getByText("Audit & Activity Centre", { exact: true }).click();
        await capture("activity");
      }
      if (path === "intelligence") {
        for (const name of ["Batch Comparison", "Punctuality Insights", "Attendance Heatmap"]) {
          await page.getByRole("tab", { name }).click();
          await capture(name.replaceAll(" ", "-"));
        }
      }
      console.log(role, path);
    }
    await page.close();
  }
  assert.deepEqual(errors, []);
} finally {
  await browser.close();
  await vite.close();
}
