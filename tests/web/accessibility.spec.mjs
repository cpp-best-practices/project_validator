// Accessibility in a real browser, once per engine (upstream #467): axe-core finds no WCAG 2.2 A or AA violation on the
// browser page, on the HTML report in the light and the dark theme, and on the documentation site with its project
// reports; and the page's folder picker is reached with the keyboard.
import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";
import { report, site, wideProject } from "./checkout.mjs";

const WCAG = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"];

/** What axe-core finds on the page: each rule broken, with the first elements that break it. */
async function violations(page) {
  const found = await new AxeBuilder({ page }).withTags(WCAG).analyze();
  return found.violations.map(
    (v) =>
      `${v.id}: ${v.nodes
        .slice(0, 3)
        .map((n) => n.target.join(" "))
        .join(", ")}`,
  );
}

for (const colorScheme of ["light", "dark"]) {
  test(`the page in the ${colorScheme} theme breaks no rule`, async ({ page }) => {
    await page.emulateMedia({ colorScheme });
    await page.goto("web/index.html");
    expect(await violations(page)).toEqual([]);
  });

  test(`the report in the ${colorScheme} theme breaks no rule`, async ({ page }) => {
    const html = report();
    await page.route("**/report.html", (route) => route.fulfill({ contentType: "text/html", body: html }));
    await page.emulateMedia({ colorScheme });
    await page.goto("report.html");
    expect(await violations(page)).toEqual([]);
  });
}

test.describe("the site", () => {
  let built = "";
  test.beforeAll(() => {
    built = site();
  });

  const pages = [
    "index.html",
    "docs/checks.html",
    "docs/usage.html",
    "docs/support-matrix.html",
    "project-reports/index.html",
    "app/index.html",
  ];
  for (const page_ of pages) {
    test(`${page_} breaks no rule`, async ({ page }) => {
      await page.goto(`${built}/${page_}`);
      expect(await violations(page)).toEqual([]);
    });
  }
});

test("the folder picker is reached with the keyboard", async ({ page }) => {
  await page.goto("web/index.html");
  let reached = "";
  for (let press = 0; press < 6 && reached !== "folder"; press += 1) {
    await page.keyboard.press("Tab");
    reached = await page.evaluate(() => globalThis.document.activeElement?.id ?? "");
  }
  expect(reached).toBe("folder");
  await expect(page.locator(".choose")).toHaveCSS("outline-style", "solid");
});

/** How far the page reaches past the window's right edge: nothing, when it never scrolls sideways. */
async function overflow(page) {
  return page.evaluate(() => globalThis.document.documentElement.scrollWidth - globalThis.innerWidth);
}

for (const width of [375, 1440]) {
  test(`the report never scrolls sideways at ${width} px, its matrix wider than the screen`, async ({ page }) => {
    const html = report(wideProject());
    await page.route("**/report.html", (route) => route.fulfill({ contentType: "text/html", body: html }));
    await page.setViewportSize({ width, height: 900 });
    await page.goto("report.html");
    expect(await page.locator(".matrix th.col").count()).toBeGreaterThan(30);
    expect(await overflow(page)).toBeLessThanOrEqual(0);
  });

  test(`the site never scrolls sideways at ${width} px, and its text keeps off the edges`, async ({ page }) => {
    const built = site();
    await page.setViewportSize({ width, height: 900 });
    for (const shown of ["index.html", "project-reports/index.html"]) {
      await page.goto(`${built}/${shown}`);
      expect(await overflow(page)).toBeLessThanOrEqual(0);
      const left = await page.locator("main h1").evaluate((h) => h.getBoundingClientRect().left);
      expect(left).toBeGreaterThanOrEqual(16);
    }
  });
}

test("at 375 px the navigation wraps rather than hides its links, and so does the page's form", async ({ page }) => {
  const html = report();
  await page.route("**/report.html", (route) => route.fulfill({ contentType: "text/html", body: html }));
  await page.setViewportSize({ width: 375, height: 800 });
  await page.goto("report.html");
  const hidden = await page
    .locator(".topbar nav a")
    .evaluateAll((links) => links.filter((a) => a.getBoundingClientRect().right > globalThis.innerWidth).length);
  expect(hidden).toBe(0);
  await page.goto("web/index.html");
  expect(await overflow(page)).toBeLessThanOrEqual(0);
});

test("the report's first focusable element skips to the results", async ({ page }) => {
  const html = report();
  await page.route("**/report.html", (route) => route.fulfill({ contentType: "text/html", body: html }));
  await page.goto("report.html");
  await page.keyboard.press("Tab");
  const first = page.locator(":focus");
  await expect(first).toHaveText("Skip to results");
  await expect(first).toBeVisible();
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(/#results$/);
});

test("the section on screen is the current one, in the report and on the site", async ({ page }) => {
  const html = report();
  await page.route("**/report.html", (route) => route.fulfill({ contentType: "text/html", body: html }));
  await page.goto("report.html");
  await page.locator("#results").scrollIntoViewIfNeeded();
  await expect(page.locator('.topbar nav a[aria-current="true"]')).toHaveAttribute("href", "#results");
  await expect(page.locator(".topbar nav a[aria-current]")).toHaveCount(1);
  await page.goto(`${site()}/docs/support-matrix.html`);
  await expect(page.locator('.topbar nav a[aria-current="page"]')).toHaveText("Support matrix");
});

test("a matrix cell opens its place's row in the result and shows it", async ({ page }) => {
  const html = report();
  await page.route("**/report.html", (route) => route.fulfill({ contentType: "text/html", body: html }));
  await page.goto("report.html");
  const cell = page.locator("table.matrix td.cell a").first();
  const target = /** @type {string} */ (await cell.getAttribute("href"));
  expect(target).toMatch(/^#check-[a-z0-9_-]+--/);
  await cell.click();
  const row = page.locator(target);
  await expect(row).toBeVisible();
  await expect(row).toBeInViewport();
  await expect(page.locator(`details.check:has(${target})`)).toHaveAttribute("open", "");
});
