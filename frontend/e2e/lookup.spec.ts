import { AxeBuilder } from "@axe-core/playwright";
import { test, expect } from "@playwright/test";
import { publicCopy } from "../src/lib/copy";

const input = "+265000000923";

for (const status of [
  "UNKNOWN",
  "PENDING_REVIEW",
  "HIGH_RISK",
  "UNDER_APPEAL",
] as const) {
  test(`lookup renders ${status} through the BFF and uses only body input`, async ({
    page,
  }) => {
    await page.setExtraHTTPHeaders({ "X-Mock-Case": status.toLowerCase() });
    const requestedUrls: string[] = [];
    page.on("request", (request) => requestedUrls.push(request.url()));
    await page.goto("/");
    await page.getByLabel("Phone number").fill(input);
    const result = page.waitForResponse((response) =>
      response.url().endsWith("/api/proxy/lookup"),
    );
    await page.getByRole("button", { name: "Check" }).click();
    const response = await result;
    expect(response.request().postDataJSON()).toEqual({
      type: "phone",
      value: input,
    });
    const rawBody = await response.text();
    expect(rawBody).not.toContain(input);
    expect(rawBody).not.toMatch(/normalized_value|lookup_key|reporter_id/);
    expect(
      requestedUrls.every((url) => !decodeURIComponent(url).includes(input)),
    ).toBe(true);
    await expect(page.getByRole("status")).toHaveText(publicCopy[status]);
    await expect(page.getByText("Payment request")).toHaveCount(
      status === "HIGH_RISK" ? 1 : 0,
    );
    await expect(page.locator("time")).toHaveCount(
      status === "HIGH_RISK" ? 1 : 0,
    );
    await expect(
      page.getByRole("link", { name: "Is this your number?" }),
    ).toHaveCount(status === "HIGH_RISK" ? 1 : 0);
  });
}

test("rate limiting keeps the check blocked for the returned cooldown", async ({
  page,
}) => {
  await page.clock.install();
  await page.setExtraHTTPHeaders({ "X-Mock-Case": "rate_limited" });
  await page.goto("/");
  await page.getByLabel("Phone number").fill(input);
  const check = page.getByRole("button", { name: "Check" });
  await check.click();
  const alert = page
    .getByRole("alert")
    .filter({ hasText: publicCopy.rate_limit });
  await expect(alert).toContainText(/Try again in (?:29|30) seconds/);
  await expect(check).toBeDisabled();
  await page.clock.fastForward(30_000);
  await expect(check).toBeEnabled();
  await expect(alert).not.toContainText(/Try again in/);
});

for (const width of [360, 1024]) {
  test(`lookup is keyboard operable and passes axe at ${width} px`, async ({
    page,
  }) => {
    await page.setViewportSize({ width, height: 800 });
    await page.setExtraHTTPHeaders({ "X-Mock-Case": "high_risk" });
    await page.goto("/");
    await page.getByLabel("Phone number").fill(input);
    await page.getByLabel("Phone number").press("Enter");
    await expect(page.getByRole("status")).toHaveText(publicCopy.HIGH_RISK);
    const { violations } = await new AxeBuilder({ page }).analyze();
    expect(violations).toEqual([]);
  });
}
