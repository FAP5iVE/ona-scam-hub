import { AxeBuilder } from "@axe-core/playwright";
import { test, expect } from "@playwright/test";
import { copy } from "../src/lib/copy";

test("the public notice is reachable by keyboard and passes axe", async ({
  page,
}) => {
  await page.goto("/");
  await expect(page).toHaveTitle(copy.name);
  await expect(page.getByRole("banner")).toBeVisible();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(
    copy.heading,
  );
  await expect(page.getByRole("contentinfo")).toBeVisible();
  await page.keyboard.press("Tab");
  const skip = page.getByRole("link", { name: copy.skip });
  await expect(skip).toBeFocused();
  await expect(skip).toHaveCSS("outline-style", "solid");
  await page.keyboard.press("Enter");
  await expect(page.getByRole("main")).toBeFocused();
  const { violations } = await new AxeBuilder({ page }).analyze();
  expect(violations).toEqual([]);
});
