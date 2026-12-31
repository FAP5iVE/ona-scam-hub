import { expect, test } from "@playwright/test";
import { authCopy, pages, publicCopy, reportCopy } from "../../src/lib/copy";
import {
  assertMaskedResponse,
  checkLookup,
  login,
  readCode,
  waitForPost,
  watchPrivacy,
} from "./support";

test("lookup presents each status with its contracted details", async ({
  page,
}) => {
  const checkPrivacy = watchPrivacy(page, []);
  await checkLookup(page, "+265000000201", "UNKNOWN");
  await checkLookup(page, "+265000000202", "PENDING_REVIEW");
  await checkLookup(page, "+265000000204", "HIGH_RISK");
  await checkLookup(page, "+265000000213", "UNDER_APPEAL");
  await checkLookup(page, "+265000000210", "UNKNOWN");
  await checkPrivacy();
});

test("registration verifies a phone and creates a login session", async ({
  page,
}) => {
  const phone = "+265000000190";
  const password = "ona-registration-fixture-only";
  const checkPrivacy = watchPrivacy(page, [phone, password]);
  await page.goto("/register");
  await page.getByLabel(authCopy.phone).fill(phone);
  await page.getByLabel(authCopy.password).fill(password);

  const registration = waitForPost(page, "/api/auth/register");
  await page.getByRole("button", { name: pages.register.title }).click();
  const response = await registration;
  expect(response.status()).toBe(201);
  assertMaskedResponse(await response.text());
  await expect(page).toHaveURL(/\/verify-phone$/);

  await page.getByLabel(authCopy.phone).fill(phone);
  const code = await readCode(async () => {
    await page.getByRole("button", { name: authCopy.request }).click();
    await expect(page.getByRole("status")).toHaveText(authCopy.sent);
  });
  await page.getByLabel(authCopy.code).fill(code);
  await page.getByRole("button", { name: authCopy.verify }).click();
  await expect(
    page.getByText(authCopy.verified, { exact: true }),
  ).toBeVisible();

  await page.getByRole("button", { name: authCopy.logout }).click();
  await expect(page.getByRole("button", { name: authCopy.logout })).toHaveCount(
    0,
  );
  await login(page, phone, "/account", undefined, password);
  await expect(
    page.getByRole("heading", { name: pages.account.title }),
  ).toBeVisible();
  const cookies = (await page.context().cookies())
    .filter(({ name }) => name === "ona_at" || name === "ona_rt")
    .map(({ httpOnly, sameSite }) => ({ httpOnly, sameSite }));
  expect(cookies).toEqual([
    { httpOnly: true, sameSite: "Lax" },
    { httpOnly: true, sameSite: "Lax" },
  ]);
  await checkPrivacy();
});

test("three independent accounts report one identifier and reach high risk", async ({
  page,
  browser,
  baseURL,
}) => {
  const identifier = "+265000000291";
  const checkPrivacy = watchPrivacy(page, [identifier]);
  await checkLookup(page, identifier, "UNKNOWN");

  for (const [phone, status] of [
    ["+265000000114", "PENDING_REVIEW"],
    ["+265000000115", "PENDING_REVIEW"],
    ["+265000000116", "HIGH_RISK"],
  ] as const) {
    const account = await browser.newPage(baseURL ? { baseURL } : {});
    try {
      const checkAccountPrivacy = watchPrivacy(account, [phone, identifier]);
      await login(account, phone, "/report");
      await account
        .getByLabel(reportCopy.identifier, { exact: true })
        .fill(identifier);
      await account.getByRole("checkbox", { name: "Payment request" }).check();
      await account.getByLabel(reportCopy.channel).selectOption("sms");
      const submitted = waitForPost(account, "/api/proxy/reports");
      await account.getByRole("button", { name: reportCopy.submit }).click();
      const receipt = await submitted;
      expect(receipt.status()).toBe(201);
      assertMaskedResponse(await receipt.text());
      await expect(account.getByRole("status")).toHaveText(
        publicCopy.report_success,
      );
      await checkAccountPrivacy();
      await checkLookup(page, identifier, status);
    } finally {
      await account.close();
    }
  }
  await checkPrivacy();
});
