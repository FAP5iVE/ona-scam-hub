import { AxeBuilder } from "@axe-core/playwright";
import { expect, test, type Browser, type Page } from "@playwright/test";
import { copy, healthCopy, pages } from "../../src/lib/copy";
import {
  login,
  merchant,
  merchantSlug,
  moderator,
  real,
  reporter,
} from "./support";

type Routes = ReadonlyArray<readonly [string, string]>;

test.describe.configure({ timeout: 120_000 });

async function scan(page: Page, routes: Routes) {
  for (const [path, heading] of routes) {
    await page.setViewportSize({ width: 360, height: 850 });
    await page.goto(path);
    await expect(page).toHaveURL((url) => url.pathname === path);
    const title = page.getByRole("heading", { level: 1 });
    await expect(title).toHaveCount(1);
    await expect(title).toBeVisible();
    await expect(title).toHaveText(heading);
    await expect(page.locator('main [aria-busy="true"]')).toHaveCount(0);
    // A 1,280 px desktop window at 200% zoom has a 640 CSS px layout viewport.
    for (const width of [320, 360, 640, 1024]) {
      await test.step(path + " at " + width + " px", async () => {
        await page.setViewportSize({ width, height: 850 });
        const documentWidth = await page.evaluate(
          () => document.documentElement.scrollWidth,
        );
        expect(documentWidth, path).toBeLessThanOrEqual(width);
        if (width !== 360 && width !== 1024) return;
        const violations = (await new AxeBuilder({ page }).analyze()).violations
          .filter(({ impact }) => impact === "critical" || impact === "serious")
          .map(({ id }) => id);
        expect(violations, path).toEqual([]);
      });
    }
  }
}

async function scanWithAccount(
  browser: Browser,
  baseURL: string | undefined,
  phone: string,
  routes: readonly [Routes[number], ...Routes],
  mockCase?: Parameters<typeof login>[3],
) {
  const context = await browser.newContext(baseURL ? { baseURL } : {});
  try {
    const page = await context.newPage();
    await login(page, phone, routes[0][0], mockCase);
    await scan(page, routes);
  } finally {
    await context.close();
  }
}

test(
  "public pages pass axe at mobile and desktop widths",
  { tag: "@axe-public" },
  async ({ page }) => {
    await scan(page, [
      ["/", copy.heading],
      ["/feed", pages.feed.title],
      ["/how-it-works", pages.how.title],
      ["/privacy", pages.privacy.title],
      ["/terms", pages.terms.title],
      ["/health", healthCopy.title],
      ["/login", pages.login.title],
      ["/register", pages.register.title],
      ["/verify-phone", pages.verifyPhone.title],
      ["/appeal", pages.appeal.title],
      ["/m/" + merchantSlug, real ? "Synthetic Shop 2" : "Example Retailer"],
    ]);
  },
);

test(
  "reporter and merchant pages pass axe at mobile and desktop widths",
  { tag: "@axe-member" },
  async ({ browser, baseURL }) => {
    await scanWithAccount(browser, baseURL, reporter, [
      ["/account", pages.account.title],
      ["/report", pages.report.title],
      ["/appeal", pages.appeal.title],
    ]);
    await scanWithAccount(
      browser,
      baseURL,
      merchant,
      [
        ["/merchant/dashboard", pages.merchantDashboard.title],
        ["/merchant/onboard", pages.merchantOnboard.title],
        ["/merchant/verification", pages.merchantVerification.title],
      ],
      "merchant",
    );
  },
);

test(
  "moderation and administration pages pass axe at mobile and desktop widths",
  { tag: "@axe-staff" },
  async ({ browser, baseURL }) => {
    await scanWithAccount(
      browser,
      baseURL,
      moderator,
      [["/mod", pages.moderation.title]],
      "wave-five-moderator",
    );
    await scanWithAccount(
      browser,
      baseURL,
      "+265000000130",
      [
        ["/admin", pages.admin.title],
        ["/admin/audit", pages.audit.title],
      ],
      "administrator",
    );
  },
);
