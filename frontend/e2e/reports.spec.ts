import { AxeBuilder } from "@axe-core/playwright";
import { expect, test } from "@playwright/test";
import {
  accountReportsCopy,
  authCopy,
  publicCopy,
  reportCopy,
} from "../src/lib/copy";

for (const width of [360, 1024]) {
  test(`report and account screens fit at ${width} px and pass axe`, async ({
    page,
  }) => {
    await page.setViewportSize({ width, height: 850 });
    await page.goto("/report");
    await expect(page).toHaveURL(/\/login\?returnTo=%2Freport$/);
    await page.getByLabel(authCopy.phone).fill("+265000000019");
    await page.getByLabel(authCopy.password).fill("synthetic password");
    await page.getByRole("button", { name: "Log in" }).click();
    await expect(page).toHaveURL(/\/report$/);

    const tag = page.getByRole("checkbox", { name: "Payment request" });
    await expect(tag).toBeVisible();
    await expect(page.getByText("Clear pricing")).toHaveCount(0);
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth),
    ).toBeLessThanOrEqual(width);
    expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
    await page
      .getByLabel(reportCopy.identifier, { exact: true })
      .fill("+265000000020");
    await tag.focus();
    await page.keyboard.press("Space");
    await expect(tag).toBeChecked();
    await page.getByLabel(reportCopy.channel).selectOption("sms");
    await page.getByRole("button", { name: reportCopy.submit }).click();
    await expect(page.getByRole("status")).toHaveText(
      publicCopy.report_success,
    );

    await page.goto("/account");
    await expect(page.getByText("instagram:***")).toBeVisible();
    await page
      .getByRole("button", { name: accountReportsCopy.retract })
      .click();
    await expect(page.getByText(accountReportsCopy.confirm)).toBeVisible();
    await page.getByRole("button", { name: accountReportsCopy.cancel }).click();
    await expect(page.getByText(accountReportsCopy.confirm)).toHaveCount(0);
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth),
    ).toBeLessThanOrEqual(width);
    expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
  });
}
