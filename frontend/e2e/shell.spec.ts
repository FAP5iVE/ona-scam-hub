import { test, expect } from "@playwright/test";
import { copy, kit } from "../src/lib/copy";

test("test mode does not expose the development kit", async ({ request }) => {
  const response = await request.get("/_kit");
  expect(response.status()).toBe(404);
  expect(await response.text()).not.toContain(kit.title);
});

test("the mobile menu supports Tab, Enter and Escape", async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 800 });
  await page.goto("/");
  const toggle = page.getByRole("button", { name: copy.menu });
  await expect(page.getByText(copy.tagline)).toBeVisible();
  await page.keyboard.press("Tab");
  await page.keyboard.press("Tab");
  await expect(toggle).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(toggle).toHaveAttribute("aria-expanded", "true");
  await page.keyboard.press("Tab");
  await expect(
    page.getByRole("navigation").getByRole("link", { name: copy.home }),
  ).toBeFocused();
  await page.keyboard.press("Escape");
  await expect(toggle).toBeFocused();
  await expect(toggle).toHaveAttribute("aria-expanded", "false");
});
