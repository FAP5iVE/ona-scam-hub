import { expect, test } from "@playwright/test";
import { copy } from "../src/lib/copy";

test("keeps one brand name and switches to the full mark only where it fits", async ({
  page,
}) => {
  await page.goto("/");
  const banner = page.getByRole("banner");
  const mark = banner.locator("picture img");
  await expect(banner.getByText(copy.name, { exact: true })).toHaveCount(1);
  await expect(mark).toHaveAttribute("alt", "");
  for (const width of [320, 360, 640, 1024]) {
    await page.setViewportSize({ width, height: 800 });
    const file = width < 640 ? "ona-icon.svg" : "ona-horizontal.svg";
    await expect
      .poll(() => mark.evaluate((image: HTMLImageElement) => image.currentSrc))
      .toContain(file);
    await mark.evaluate((image: HTMLImageElement) => image.decode());
    const markWidth = await mark.evaluate((image) => image.clientWidth);
    if (width >= 640) expect(markWidth).toBeGreaterThanOrEqual(160);
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth),
    ).toBeLessThanOrEqual(width);
  }
});
