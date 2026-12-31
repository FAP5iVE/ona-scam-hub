import { expect, test } from "@playwright/test";
import { authCopy } from "../src/lib/copy";

test("protects administrator pages and API from anonymous and reporter sessions", async ({
  page,
}) => {
  await page.goto("/admin/audit");
  await expect(page).toHaveURL(/\/login\?returnTo=%2Fadmin%2Faudit$/);
  let status = await page.evaluate(
    async () => (await fetch("/api/proxy/admin/audit")).status,
  );
  expect(status).toBe(401);
  await page.getByLabel(authCopy.phone).fill("+265000000019");
  await page.getByLabel(authCopy.password).fill("synthetic password");
  await page.getByRole("button", { name: "Log in" }).click();
  await expect(page).toHaveURL(/\/account$/);
  await page.goto("/admin");
  await expect(page).toHaveURL(/\/$/);
  status = await page.evaluate(
    async () => (await fetch("/api/proxy/admin/analytics/summary")).status,
  );
  expect(status).toBe(403);
});
