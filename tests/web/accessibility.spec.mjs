// Accessibility in a real browser, once per engine (upstream #467): axe-core finds no WCAG 2.2 A or AA violation on the
// browser page, on the HTML report in the light and the dark theme, and on the documentation site with its project
// reports; and the page's folder picker is reached with the keyboard.
import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";
import { report, site } from "./checkout.mjs";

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

  for (const page_ of ["index.html", "docs/support-matrix.html", "project-reports/index.html"]) {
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
