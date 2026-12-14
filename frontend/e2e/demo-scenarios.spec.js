import { expect, test } from "@playwright/test";
import { mkdir } from "node:fs/promises";
import { join, resolve } from "node:path";

const screenshotDirectory = resolve(process.cwd(), "../docs/screenshots");

async function saveScreenshot(page, name, fullPage = false) {
  await mkdir(screenshotDirectory, { recursive: true });
  await page.evaluate(() => {
    if (document.activeElement instanceof HTMLElement) {
      document.activeElement.blur();
    }
  });
  await page.screenshot({
    path: join(screenshotDirectory, `${name}.png`),
    fullPage,
    animations: "disabled",
    style: ".skip-link:not(:focus-visible) { visibility: hidden !important; }",
  });
}

async function chooseTheme(page, theme) {
  await page.getByLabel("Color theme").selectOption(theme);
}

async function enterRequest(page, role, location) {
  await page.getByLabel("Job title").fill(role);
  await page.getByLabel("City, region or country").fill(location);
  await page.getByRole("button", { name: "Create market brief" }).click();
}

async function verifyThemesAndWidths(page, widths = [360, 390, 768, 1024, 1440]) {
  for (const theme of ["light", "dark"]) {
    await chooseTheme(page, theme);
    for (const width of widths) {
      await page.setViewportSize({ width, height: 900 });
      expect(
        await page.evaluate(
          () => document.documentElement.scrollWidth <= document.documentElement.clientWidth,
        ),
      ).toBe(true);
    }
  }
}

test("captures landing, progress and report states without horizontal overflow", async ({ page }) => {
  test.setTimeout(45_000);
  const apiRequests = [];
  page.on("request", (request) => {
    if (request.url().includes("/api/")) apiRequests.push(request.url());
  });

  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/?demo=1&scenario=clear");
  await chooseTheme(page, "light");
  await page.evaluate(() => document.fonts.ready);
  await saveScreenshot(page, "landing");

  await page.getByRole("button", { name: "Refine (optional)" }).click();
  await saveScreenshot(page, "composer-refined");

  await page.locator("#request-role").focus();
  await page.keyboard.type("Data Analyst");
  await page.locator("#request-location").focus();
  await page.keyboard.type("Bangalore");
  await page.keyboard.press("Meta+Enter");
  await page.getByText("Read the hiring request").waitFor();
  await saveScreenshot(page, "progress");
  await page.getByRole("button", { name: "Copy brief" }).waitFor({ timeout: 10_000 });
  expect(await page.evaluate(() => document.activeElement?.id)).toBe("report-title");
  await page.locator("#report-title").evaluate((element) => element.blur());
  await saveScreenshot(page, "report-top");

  await verifyThemesAndWidths(page);
  await chooseTheme(page, "light");
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.locator("#recommendations").scrollIntoViewIfNeeded();
  await saveScreenshot(page, "report-salary-skills");

  await page.setViewportSize({ width: 390, height: 844 });
  await page.evaluate(() => window.scrollTo(0, 0));
  await saveScreenshot(page, "mobile-report");
  expect(apiRequests).toEqual([]);
});

test("captures and resumes both human pauses", async ({ page }) => {
  test.setTimeout(45_000);
  const apiRequests = [];
  page.on("request", (request) => {
    if (request.url().includes("/api/")) apiRequests.push(request.url());
  });

  await page.setViewportSize({ width: 360, height: 800 });
  await page.goto("/?demo=1&scenario=ambiguous");
  await chooseTheme(page, "dark");
  await enterRequest(page, "Engineer", "Texas");
  const answer = page.getByRole("textbox", { name: /Your answer/ });
  await answer.waitFor();
  await saveScreenshot(page, "clarify-pause");
  const answerBottom = await answer.evaluate((element) => element.getBoundingClientRect().bottom);
  const actionsTop = await page
    .locator(".pause-actions")
    .evaluate((element) => element.getBoundingClientRect().top);
  expect(answerBottom).toBeLessThanOrEqual(actionsTop);
  expect(
    await page.locator(".pause-actions").evaluate((element) => getComputedStyle(element).position),
  ).toBe("sticky");
  await verifyThemesAndWidths(page, [360, 1440]);
  await page.setViewportSize({ width: 360, height: 800 });
  await page.locator("#answer-0").fill("Software");
  await page.getByRole("button", { name: "Next question" }).click();
  await page.getByRole("button", { name: "Review answers" }).waitFor();
  await page.getByRole("button", { name: "Review answers" }).click();
  await page.getByRole("button", { name: "Resume the search" }).waitFor();
  await page.getByRole("button", { name: "Resume the search" }).click();
  await page.getByRole("button", { name: "Copy brief" }).waitFor({ timeout: 10_000 });

  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/?demo=1&scenario=plan");
  await chooseTheme(page, "light");
  await page.getByLabel("Job title").fill("Data Analyst");
  await page.getByLabel("City, region or country").fill("Bangalore");
  await page.getByRole("switch").check();
  await page.getByRole("button", { name: "Create market brief" }).click();
  await page.locator("#plan-location").waitFor();
  expect(await page.evaluate(() => document.activeElement?.id)).toBe("plan-editor-heading");
  await saveScreenshot(page, "plan-pause");
  await verifyThemesAndWidths(page, [360, 1440]);
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.locator("#plan-location").fill("Austin, Texas");
  await page.getByRole("button", { name: /Save changes and fetch/ }).click();
  await page.getByRole("button", { name: "Copy brief" }).waitFor({ timeout: 10_000 });
  expect(apiRequests).toEqual([]);
});

test("captures empty and failed demo states without network calls", async ({ page }) => {
  test.setTimeout(30_000);
  const apiRequests = [];
  page.on("request", (request) => {
    if (request.url().includes("/api/")) apiRequests.push(request.url());
  });

  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/?demo=1&scenario=empty");
  await chooseTheme(page, "dark");
  await enterRequest(page, "Data Analyst", "Bangalore");
  await page.getByText("No postings to compare").waitFor({ timeout: 10_000 });
  await saveScreenshot(page, "empty-state");
  await verifyThemesAndWidths(page, [360, 1440]);

  await page.setViewportSize({ width: 360, height: 800 });
  await page.goto("/?demo=1&scenario=error");
  await chooseTheme(page, "light");
  await enterRequest(page, "Data Analyst", "Bangalore");
  await page.getByRole("button", { name: "Try again" }).waitFor({ timeout: 8_000 });
  await saveScreenshot(page, "error-state");
  await verifyThemesAndWidths(page, [360, 1440]);
  expect(apiRequests).toEqual([]);
});
