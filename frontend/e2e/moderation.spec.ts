import { AxeBuilder } from "@axe-core/playwright";
import { expect, test } from "@playwright/test";
import { authCopy, moderationCopy, pages } from "../src/lib/copy";

test("two moderators claim distinct reports concurrently against the mock", async ({
  browser,
}) => {
  const sessions = await Promise.all(
    ["moderator-one", "moderator-two"].map(async (name, index) => {
      const context = await browser.newContext({
        extraHTTPHeaders: { "X-Mock-Case": name },
        viewport: { width: index === 0 ? 360 : 1024, height: 800 },
      });
      const page = await context.newPage();
      await page.goto("/mod");
      await page.getByLabel(authCopy.phone).fill("+265000000019");
      await page.getByLabel(authCopy.password).fill("synthetic password");
      await page.getByRole("button", { name: pages.login.title }).click();
      await expect(page).toHaveURL(/\/mod$/);
      return { page, context };
    }),
  );
  try {
    await Promise.all(
      sessions.map(({ page }) =>
        page.getByRole("button", { name: moderationCopy.claim }).click(),
      ),
    );
    for (const { page } of sessions)
      await expect(
        page.getByRole("heading", { name: moderationCopy.cases.report }),
      ).toBeVisible();
    const summaries = await Promise.all(
      sessions.map(({ page }) =>
        page.getByText(/Synthetic report (22|23)/).textContent(),
      ),
    );
    expect(new Set(summaries).size).toBe(2);
    for (const { page } of sessions) {
      expect(
        await page.evaluate(() => document.documentElement.scrollWidth),
      ).toBeLessThanOrEqual(page.viewportSize()!.width);
      expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
      await page.getByRole("button", { name: moderationCopy.release }).click();
      await expect(page.getByText(moderationCopy.released)).toBeVisible();
    }
  } finally {
    await Promise.all(sessions.map(({ context }) => context.close()));
  }
});
