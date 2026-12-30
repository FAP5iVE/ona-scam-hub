import { AxeBuilder } from "@axe-core/playwright";
import { expect, test } from "@playwright/test";
import { authCopy } from "../src/lib/copy";

for (const width of [360, 1024]) {
  test(`account forms fit at ${width} px and verified credentials stay server-side`, async ({
    page,
  }) => {
    await page.setViewportSize({ width, height: 800 });
    for (const route of ["/login", "/register", "/verify-phone"]) {
      await page.goto(route);
      await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
      expect(
        await page.evaluate(() => document.documentElement.scrollWidth),
      ).toBeLessThanOrEqual(width);
      expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
    }
    await page.goto("/register");
    await page.getByLabel(authCopy.phone).fill("+265000000019");
    await page.keyboard.press("Tab");
    const password = page.getByLabel(authCopy.password);
    await expect(password).toBeFocused();
    await password.fill("synthetic password");
    await page.keyboard.press("Enter");
    await expect(page).toHaveURL(/\/verify-phone$/);
    const cookies = await page.context().cookies();
    expect(
      cookies.filter(
        ({ name, httpOnly }) => /^ona_[ar]t$/.test(name) && httpOnly,
      ),
    ).toHaveLength(2);
    expect(await page.evaluate(() => document.cookie)).not.toMatch(
      /ona_[ar]t=/,
    );
    await page.getByLabel(authCopy.phone).fill("+265000000019");
    await page.getByRole("button", { name: authCopy.request }).click();
    await expect(page.getByRole("status")).toHaveText(authCopy.sent);
    await page.getByLabel(authCopy.code).fill("123456");
    await page.getByRole("button", { name: authCopy.verify }).click();
    await expect(
      page.getByText(authCopy.verified, { exact: true }),
    ).toBeVisible();
  });
}
