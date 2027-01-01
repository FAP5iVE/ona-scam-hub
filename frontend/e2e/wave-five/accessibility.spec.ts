import { expect, test, type Locator, type Page } from "@playwright/test";
import { copy, lookup, publicCopy, reportCopy } from "../../src/lib/copy";
import { login, reporter } from "./support";

test.describe.configure({ timeout: 120_000 });

async function slowConnection(page: Page) {
  const session = await page.context().newCDPSession(page);
  await session.send("Network.enable");
  await session.send("Network.setCacheDisabled", { cacheDisabled: true });
  await session.send("Network.emulateNetworkConditions", {
    offline: false,
    latency: 2_000,
    downloadThroughput: 50_000,
    uploadThroughput: 50_000,
    connectionType: "cellular3g",
  });
}

async function tabTo(page: Page, target: Locator) {
  for (let step = 0; step < 30; step += 1) {
    if (
      await target.evaluate((element) => element === document.activeElement)
    ) {
      await expect(target).toBeFocused();
      const outline = await target.evaluate(
        (element) => getComputedStyle(element).outlineStyle,
      );
      expect(outline).toBe("solid");
      return;
    }
    await page.keyboard.press("Tab");
  }
  await expect(target).toBeFocused();
}

async function skipToMain(page: Page) {
  await page.keyboard.press("Tab");
  await expect(page.getByRole("link", { name: copy.skip })).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("main")).toBeFocused();
}

async function verifyReducedMotion(page: Page) {
  const reduced = await page.evaluate(() => {
    const visibleControls = Array.from(
      document.querySelectorAll(
        "main button, main input, main select, main [role='status']",
      ),
    ).filter((control) => control.getClientRects().length > 0);
    return (
      matchMedia("(prefers-reduced-motion: reduce)").matches &&
      visibleControls.every((control) => {
        const style = getComputedStyle(control);
        return (
          (style.animationName === "none" ||
            parseFloat(style.animationDuration) === 0) &&
          style.transitionDuration
            .split(",")
            .every((duration) => parseFloat(duration) === 0)
        );
      })
    );
  });
  expect(reduced).toBe(true);
}

test("keyboard lookup at 320 px works with reduced motion and Slow 3G", async ({
  page,
}) => {
  await page.setViewportSize({ width: 320, height: 800 });
  await page.emulateMedia({ reducedMotion: "reduce" });
  await slowConnection(page);
  await page.goto("/", { timeout: 90_000 });
  await skipToMain(page);
  await tabTo(page, page.getByLabel(lookup.phone.label));
  await page.keyboard.type("+265000000201");
  await tabTo(page, page.getByRole("button", { name: lookup.check }));
  await page.keyboard.press("Enter");
  await expect(
    page.getByRole("status").filter({ hasText: publicCopy.UNKNOWN }),
  ).toHaveCount(1, { timeout: 30_000 });
  await expect(
    page.getByRole("main").getByText(publicCopy.caution),
  ).toBeVisible();
  await verifyReducedMotion(page);
});

test("keyboard report at 360 px works with reduced motion and Slow 3G", async ({
  page,
}) => {
  await page.setViewportSize({ width: 360, height: 800 });
  await page.emulateMedia({ reducedMotion: "reduce" });
  await login(page, reporter, "/report");
  await slowConnection(page);
  await page.reload({ timeout: 90_000 });
  await skipToMain(page);
  await tabTo(page, page.getByLabel(reportCopy.identifier, { exact: true }));
  await page.keyboard.type("+265000000290");
  const tag = page.getByRole("checkbox", { name: "Payment request" });
  await tabTo(page, tag);
  await page.keyboard.press("Space");
  await expect(tag).toBeChecked();
  const channel = page.getByLabel(reportCopy.channel);
  await tabTo(page, channel);
  await page.keyboard.press("Home");
  await page.keyboard.press("ArrowDown");
  await expect(channel).not.toHaveValue("");
  await tabTo(page, page.getByRole("button", { name: reportCopy.submit }));
  await page.keyboard.press("Enter");
  await expect(
    page.getByRole("status").filter({ hasText: publicCopy.report_success }),
  ).toHaveCount(1, { timeout: 30_000 });
  await verifyReducedMotion(page);
});
