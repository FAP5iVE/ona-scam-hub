import { AxeBuilder } from "@axe-core/playwright";
import { expect, test } from "@playwright/test";
import { pages } from "../src/lib/copy";

const routes = [
  ["/feed", pages.feed.title],
  ["/appeal", pages.appeal.title],
  ["/login", pages.login.title],
  ["/register", pages.register.title],
  ["/verify-phone", pages.verifyPhone.title],
  ["/account", pages.account.title],
  ["/report", pages.report.title],
  ["/merchant/onboard", pages.merchantOnboard.title],
  ["/merchant/dashboard", pages.merchantDashboard.title],
  ["/merchant/verification", pages.merchantVerification.title],
  ["/mod", pages.moderation.title],
  ["/admin", pages.admin.title],
  ["/admin/audit", pages.audit.title],
] as const;

test("foundation routes have a distinct heading", async ({ page }) => {
  for (const [path, title] of routes) {
    const response = await page.goto(path);
    expect(response?.status(), path).toBe(200);
    await expect(page.getByRole("heading", { level: 1 })).toHaveText(title);
  }
  const merchant = await page.goto("/m/synthetic-merchant");
  expect(merchant?.status()).toBe(404);
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(
    pages.notFound,
  );
});

for (const width of [360, 1024]) {
  test(`public guides fit at ${width} px and pass axe`, async ({ page }) => {
    await page.setViewportSize({ width, height: 800 });
    for (const [path, title] of [
      ["/how-it-works", pages.how.title],
      ["/privacy", pages.privacy.title],
      ["/terms", pages.terms.title],
    ] as const) {
      await page.goto(path);
      await expect(page.getByRole("heading", { level: 1 })).toHaveText(title);
      if (path !== "/how-it-works") {
        await expect(page.getByText(pages.draft)).toBeVisible();
      }
      expect(
        await page.evaluate(() => document.documentElement.scrollWidth),
      ).toBeLessThanOrEqual(width);
      expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
    }
  });
}
