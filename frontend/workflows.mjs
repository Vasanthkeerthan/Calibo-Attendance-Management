import { fillAccount } from "./testAccounts.mjs";
import { chromium } from "playwright-core";
import { createServer } from "vite";
import assert from "node:assert/strict";
import { randomUUID } from "node:crypto";
import { stat } from "node:fs/promises";
const port = Number(process.argv[2]);
assert(Number.isInteger(port) && port > 0);
const vite = await createServer({
  cacheDir: "node_modules/.vite-tests",
  server: { host: "127.0.0.1", port: 5790, proxy: { "/api": "http://127.0.0.1:" + port } },
});
await vite.listen();
const root = vite.resolvedUrls.local[0].slice(0, -1);
const browser = await chromium.launch({ channel: "msedge" });
const errors = [];
async function login(role) {
  const page = await browser.newPage({ reducedMotion: "reduce" });
  page.setDefaultTimeout(12000);
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("response", (r) => {
    if (r.status() >= 400) errors.push([r.status(), new URL(r.url()).pathname]);
  });
  const go = (path) => page.goto(root + path);
  const button = (name) => page.getByRole("button", { name, exact: true }).first();
  const click = (name) => button(name).click();
  const fill = (name, value) => page.getByLabel(name, { exact: true }).fill(value);
  const home = "/" + role.toLowerCase();
  await go("/login");
  await fillAccount(page, role);
  const password = await page.locator("input[type=password]").inputValue();
  const response = page.waitForResponse((r) => r.url().endsWith("/api" + home + "/dashboard"));
  await click("Sign in");
  const data = await (await response).json();
  await page.locator(".apexcharts-svg").first().waitFor();
  await click("Calibo Assistant");
  await page.locator("dialog .btn-outline-primary").first().click();
  await page.locator(".assistant-msg.assistant").waitFor();
  await page.keyboard.press("Escape");
  const numbers = await page
    .locator(".tile strong")
    .evaluateAll((nodes) => nodes.map((n) => Number(n.textContent)));
  const k = data.kpis ?? data.summary;
  assert.deepEqual(
    numbers,
    role === "Learner"
      ? [k.present_days, k.late_days, k.absent_days, k.approved_leave_days]
      : [k.present_today, k.absent_today, k.on_leave_today ?? k.approved_leaves_today, k.pending_leaves],
  );
  const rate = data.summary.attendance_percentage;
  assert.equal(await page.locator(".gauge b").textContent(), rate == null ? "N/A" : rate.toFixed(2) + "%");
  if (data.summary.calculation_status === "provisional") {
    assert.match(await page.locator(".hero-details").innerText(), /Provisional/);
  }
  if (role === "Admin") {
    assert.deepEqual(
      await page.locator(".hero-details b").allTextContents(),
      [k.total_learners, k.total_trainers, k.active_batches].map(String),
    );
    assert.equal(await page.locator(".plot").last().locator("thead th").count(), 5);
  }
  await click("Expand chart");
  await page.locator("dialog .apexcharts-svg").waitFor();
  await page.keyboard.press("Escape");
  await click("Toggle theme");
  await page.reload();
  await page.locator("html[data-bs-theme=dark] .bento").waitFor();
  await page.keyboard.press("Control+k");
  await page.locator("dialog input").fill("profile");
  await page.keyboard.press("Enter");
  await page.waitForURL(root + "/profile");
  await page.locator(".identity").waitFor();
  await go(role === "Admin" ? "/trainer/history" : "/admin/settings");
  await page.waitForURL(root + home);
  await page.setViewportSize({ width: 360, height: 800 });
  await click("Open navigation");
  assert.equal((await page.locator('dialog a[href^="/admin"]').count()) > 0, role === "Admin");
  await page.keyboard.press("Escape");
  if (role !== "Learner") {
    await go(home + "/operations");
    await page.getByText("Active Batches", { exact: true }).first().waitFor();
    await click("Sync today's alerts");
    if (role === "Admin") {
      const activity = page.waitForResponse(r => r.url().includes("/api/operations/activity-centre"));
      await page.getByRole("tab", { name: "Audit & Activity Centre" }).click();
      assert.ok((await activity).ok());
    }
  }
  console.log(role, "dashboard, chart, theme, palette and role guard");
  return { page, go, button, click, fill, password };
}
async function reports({ page, go, click }, role) {
  await go("/" + role + "/reports");
  for (const tab of [
    "Monthly Report",
    "Daily Report",
    "Weekly Report",
    "Batch-wise Summary",
    "Individual Learner",
  ]) {
    await click(tab);
    for (const fmt of ["Export CSV", "Export Excel (.xlsx)"]) {
      const file = page.waitForEvent("download");
      await click(fmt);
      const download = await file;
      assert((await stat(await download.path())).size > 0);
    }
  }
  const pdf = await page.pdf({ format: "A4", printBackground: true });
  assert.equal(pdf.subarray(0, 5).toString(), "%PDF-");
  console.log(role, "print to PDF");
  console.log(role, "five report modes with CSV and Excel");
}
try {
  const learner = await login("Learner");
  {
    const { page, go, click, fill } = learner;
    await go("/learner/calendar");
    await click("Agenda");
    await page.locator("time").first().waitFor();
    await click("Month");
    assert((await page.locator(".calendar-cell").count()) >= 28);
    await go("/learner/apply-leave");
    const date = new Date();
    date.setDate(date.getDate() + 16);
    if (date.getDay() === 0) date.setDate(date.getDate() + 1);
    await fill("From Date", date.toLocaleDateString("sv-SE"));
    await fill("Reason for Leave", "Synthetic verification request");
    await page.locator("input[type=file]").setInputFiles({
      name: "fixture.txt",
      mimeType: "text/plain",
      buffer: Buffer.from("Synthetic verification"),
    });
    await click("Submit Leave Application");
    await page.getByText("Synthetic verification request").first().waitFor();
    console.log("Calendar and leave upload");
  }
  const trainer = await login("Trainer");
  {
    const { page, go, click } = trainer;
    await go("/trainer/leaves");
    const row = page.locator("tr").filter({ hasText: "Synthetic verification request" });
    const attachment = page.waitForEvent("download");
    await row.getByText("Attachment").click();
    assert((await stat(await (await attachment).path())).size > 0);
    await row.getByText("Review").click();
    await page.locator("dialog textarea").fill("Verified attachment");
    await click("Approve");
    await page.locator("dialog").waitFor({ state: "hidden" });
    await learner.page.reload();
    await learner.page
      .locator("tr")
      .filter({ hasText: "Synthetic verification request" })
      .getByText("Approved")
      .waitFor();
    console.log("Trainer approval and learner tracking");
    await go("/trainer/mark-attendance");
    await page.locator(".marking tbody tr").first().waitFor();
    if (await page.locator(".alert-warning").count()) {
      const date = new Date();
      for (let i = 0; i < 3 && (await page.locator(".alert-warning").count()); i++) {
        date.setDate(date.getDate() - 1);
        const sheet = page.waitForResponse((r) => r.url().includes("/attendance/sheet?"));
        await page.getByLabel("Attendance date").fill(date.toLocaleDateString("sv-SE"));
        await sheet;
        await page.locator(".marking tbody tr").first().waitFor();
      }
    }
    await click("Mark All Present");
    const name = await page.locator(".marking tbody tr").first().locator("td").nth(1).innerText();
    await click("Late");
    const sheetDate = await page.getByLabel("Attendance date").inputValue();
    await click("Submit Attendance");
    await page.locator(".alert-success").waitFor();
    await go("/trainer/history");
    await page.getByLabel("Attendance date").fill(sheetDate);
    const marked = page.locator("tbody tr").filter({ hasText: name }).filter({ hasText: sheetDate }).first();
    await marked.getByText("Late").waitFor();
    await marked.getByRole("button").click();
    await page.locator("dialog select").selectOption("Absent");
    await page.locator("dialog textarea").fill("Synthetic correction");
    await click("Save Correction");
    await page.locator("dialog").waitFor({ state: "hidden" });
    await marked.getByText("Absent").waitFor();
    console.log("Marking and correction");
    const history = page.waitForResponse(
      (r) => r.url().includes("/attendance/history?") && !r.url().includes("attendance_date"),
    );
    await go("/trainer/history");
    let records = await (await history).json();
    let locked = records.items.find(r => r.locked_by_leave);
    while (!locked && records.has_more) {
      const next = page.waitForResponse(r => r.url().includes("/attendance/history?") &&
        Number(new URL(r.url()).searchParams.get("offset")) > records.offset);
      await click("Next Page");
      records = await (await next).json();
      locked = records.items.find(r => r.locked_by_leave);
    }
    assert(locked);
    await go("/trainer/mark-attendance");
    await page.locator(".marking tbody tr").first().waitFor();
    await page.getByLabel("Batch", { exact: true }).selectOption(String(locked.batch_id));
    const lockResponse = page.waitForResponse((r) =>
      r
        .url()
        .includes(
          "/attendance/sheet?batch_id=" + locked.batch_id + "&attendance_date=" + locked.attendance_date,
        ),
    );
    await page.getByLabel("Attendance date").fill(locked.attendance_date);
    assert((await (await lockResponse).json()).learners.some((l) => l.locked_by_leave));
    await page.locator(".marking .badge").first().waitFor();
    const sunday = new Date();
    sunday.setDate(sunday.getDate() - sunday.getDay());
    await page.getByLabel("Attendance date").fill(sunday.toLocaleDateString("sv-SE"));
    await page.locator(".alert-warning").waitFor();
    assert(await trainer.button("Submit Attendance").isDisabled());
    console.log("Approved leave lock and non-working date");
    await reports(trainer, "trainer");
  }
  const admin = await login("Admin");
  {
    const { page, go, click, fill, password } = admin;
    await go("/admin/batches");
    await click("New Batch");
    for (let i = 0; i < 12; i++) {
      await page.keyboard.press("Tab");
      assert(await page.evaluate(() => !!document.activeElement.closest("dialog")));
    }
    await page.keyboard.press("Escape");
    assert.equal((await page.evaluate(() => document.activeElement.innerText)).trim(), "New Batch");
    await click("New Batch");
    await fill("Batch Name", "Synthetic cohort");
    await fill("Course Name", "Synthetic course");
    await fill("Start Date", "2026-12-01");
    await fill("End Date", "2027-06-01");
    await click("Save Batch");
    await page.getByText("Synthetic cohort").first().waitFor();
    await fill("Search", "NoSuchCohort");
    await page.getByText("No matching batches").waitFor();
    await go("/admin/attendance");
    const second = page.waitForResponse(r => r.url().includes("/attendance/history?") &&
      new URL(r.url()).searchParams.get("offset") === "25");
    await click("Next Page");
    const records = await (await second).json();
    assert.equal(records.offset, 25);
    assert.ok(records.total > 25 && records.items.length);
    await page.getByText(/Server-side page 2 of/).waitFor();
    console.log("Dialog keyboard, batch creation, empty search and pagination");
    await reports(admin, "admin");
    for (const [path, trigger, content] of [
      [
        "learners",
        "Import Excel/CSV",
        "full_name,email,mobile,batch_name,joining_date,password\nQA Learner,fixture@example.com,9000000123,Synthetic cohort,2026-12-01," +
          randomUUID(),
      ],
      [
        "attendance",
        "Import Attendance (.xlsx/.csv)",
        "email,batch_name,attendance_date,status,remarks\nfixture@example.com,Synthetic cohort,2026-12-02,Present,verified",
      ],
    ]) {
      await go("/admin/" + path);
      await click(trigger);
      const file = page.waitForEvent("download");
      await click("Download Template (.xlsx)");
      assert((await stat(await (await file).path())).size > 0);
      await page
        .locator("input[type=file]")
        .setInputFiles({ name: "fixture.csv", mimeType: "text/csv", buffer: Buffer.from(content) });
      await click("Preview & Validate");
      await page.getByText(/1 valid, 0 error/).waitFor();
      await click("Upload & Import");
      if (path === "attendance") await page.getByText(/Imported: 1/).waitFor();
      await page.locator("dialog .alert strong").filter({ hasText: /^1$/ }).first().waitFor();
      await page.keyboard.press("Escape");
    }
    console.log("Learner and attendance CSV imports, template downloads");
    await go("/admin/settings");
    await page.getByRole("checkbox").first().uncheck();
    await click("Save Policy Settings");
    await page.locator(".alert-success").waitFor();
    await trainer.go("/trainer/leaves");
    await trainer.page.getByText(/Only administrators/).waitFor();
    assert.equal(await trainer.button("Review").count(), 0);
    console.log("Trainer leave permission disabled");
    await go("/change-password");
    const replacement = randomUUID();
    await fill("Current Password", password);
    await fill("New Password", replacement);
    await fill("Confirm New Password", replacement);
    await click("Update Password");
    await page.locator(".alert-success").waitFor();
    console.log("Password update");
    await page.route(
      "**/api/admin/dashboard",
      async (route) => {
        await new Promise((r) => setTimeout(r, 650));
        await route.fulfill({ json: { detail: "Test unavailable" }, status: 503 });
      },
      { times: 2 },
    );
    await go("/admin");
    await page.locator("main .skeleton-grid").waitFor();
    await page.getByText("Test unavailable").waitFor();
    await page.unroute("**/api/admin/dashboard");
    await click("Retry");
    await page.locator(".bento").waitFor();
    await learner.go("/learner/leaves");
    await learner.page.locator('button[title="Cancel Leave"]').first().click();
    await learner.click("Confirm");
    await learner.page.getByText("Cancelled", { exact: true }).first().waitFor();
    console.log("Pending cancellation");
    await page.setViewportSize({ width: 1440, height: 900 });
    await click("Sign out");
    await go("/admin/settings");
    await page.waitForURL(root + "/login");
    await fillAccount(page, "Admin");
    const email = await page.locator("#identifier").inputValue();
    await go("/forgot-password");
    await fill("Registered Email", email);
    await click("Check Recovery Options");
    await page.getByText(/Contact your academy administrator/).waitFor();
    assert.equal(await page.locator("input[type=password]").count(), 0);
    console.log("Sign out, signed-out guard and password recovery");
    assert.deepEqual(errors, [[503, "/api/admin/dashboard"]]);
    console.log("Loading, expected 503, retry");
  }
} finally {
  await browser.close();
  await vite.close();
}
