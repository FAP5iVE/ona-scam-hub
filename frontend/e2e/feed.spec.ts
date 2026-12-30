import { AxeBuilder } from "@axe-core/playwright";
import { test, expect } from "@playwright/test";
import { copy, pages } from "../src/lib/copy";

for (const width of [360, 1024]) {
  test(`the server renders a masked feed at ${width} px before browser requests`, async ({
    page,
  }) => {
    await page.setViewportSize({ width, height: 800 });
    const firstPageRequests: string[] = [];
    page.on("request", (request) => {
      if (request.url().includes("/api/proxy/feed/"))
        firstPageRequests.push(request.url());
    });
    const pageResponse = await page.goto("/feed");
    expect(pageResponse).not.toBeNull();
    const html = await pageResponse!.text();
    expect(html).toContain("+265 ******23");
    expect(html).not.toMatch(
      /\+265\s?\d{9}|normalized_value|lookup_key|reporter_id/,
    );
    expect(firstPageRequests).toHaveLength(0);
    await expect(
      page.getByRole("heading", { name: pages.feed.title }),
    ).toBeVisible();
    await expect(
      page.getByText("+265 ******23", { exact: true }),
    ).toBeVisible();
    await expect(page.getByText(copy.end)).toBeVisible();
    const text = await page.locator("main").innerText();
    expect(text).not.toMatch(/\+265\s?\d{9}/);
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth),
    ).toBeLessThanOrEqual(width);
    expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
  });
}

test("shows a recoverable first-page error from the mock", async ({ page }) => {
  await page.setExtraHTTPHeaders({ "X-Mock-Case": "unavailable" });
  await page.goto("/feed");
  await expect(page.getByText(copy.error)).toBeVisible();
  await expect(page.getByRole("link", { name: pages.retry })).toHaveAttribute(
    "href",
    "/feed",
  );
});
