import { expect, type Page, type Response } from "@playwright/test";
import { readFile, stat } from "node:fs/promises";
import { authCopy, lookup, pages, publicCopy } from "../../src/lib/copy";

export const real = process.env["ONA_E2E_TARGET"] === "real";
export const seededPassword = "ona-synthetic-demo-only";
export const reporter = "+265000000116";
export const merchant = "+265000000102";
export const moderator = "+265000000128";
export const merchantSlug = real ? "synthetic-shop-2" : "example-retailer";

const phonePattern = /(?:\+|%2b|00)265[\s.-]*(?:\d[\s.-]*){9}(?!\d)/i;
const leakagePattern =
  /(?:normalized_value|lookup_key|identifier_id|reporter_id|access_token|refresh_token)/i;

export async function login(
  page: Page,
  phone: string,
  start = "/account",
  mockCase?: "merchant" | "wave-five-moderator" | "administrator",
  password = seededPassword,
) {
  if (!real && mockCase)
    await page.context().setExtraHTTPHeaders({ "X-Mock-Case": mockCase });
  await page.goto(start);
  await expect(
    page.getByRole("heading", { name: pages.login.title }),
  ).toBeVisible();
  await page.getByLabel(authCopy.phone).fill(phone);
  await page.getByLabel(authCopy.password).fill(password);
  const loginResponse = waitForPost(page, "/api/auth/login");
  await page.getByRole("button", { name: pages.login.title }).click();
  const response = await loginResponse;
  expect(response.status()).toBe(200);
  assertMaskedResponse(await response.text());
  try {
    await expect(page).toHaveURL((url) => url.pathname === start);
  } catch (failure) {
    if (!real) throw failure;
    const session = await page.request.get("/api/proxy/auth/me");
    throw new Error(
      "Protected navigation failed after login. Session probe HTTP " +
        session.status(),
      { cause: failure },
    );
  }
}

export function waitForPost(page: Page, path: string): Promise<Response> {
  return page.waitForResponse(
    (response) =>
      new URL(response.url()).pathname === path &&
      response.request().method() === "POST",
  );
}

export async function readCode(requestCode: () => Promise<void>) {
  if (!real) {
    await requestCode();
    return "123456";
  }
  const log = process.env["ONA_E2E_OTP_LOG"];
  if (!log) throw new Error("Missing private console OTP stream");

  const offset = (await stat(log)).size;
  await requestCode();
  let code: string | undefined;
  await expect
    .poll(
      async () => {
        const appended = (await readFile(log))
          .subarray(offset)
          .toString("utf8");
        code =
          /"event":\s*"synthetic_registration_otp",\s*"code":\s*"([0-9]{6})"/.exec(
            appended,
          )?.[1];
        return code !== undefined;
      },
      { message: "new synthetic code arrives in the private console stream" },
    )
    .toBe(true);
  if (!code) throw new Error("Missing synthetic code");
  return code;
}

export async function checkLookup(
  page: Page,
  phone: string,
  status: keyof Pick<
    typeof publicCopy,
    "UNKNOWN" | "PENDING_REVIEW" | "HIGH_RISK" | "UNDER_APPEAL"
  >,
) {
  await page.goto("/");
  const endpoint = "**/api/proxy/lookup";
  if (!real) {
    await page.route(endpoint, (route) =>
      route.continue({
        headers: {
          ...route.request().headers(),
          "X-Mock-Case": status.toLowerCase(),
        },
      }),
    );
  }
  try {
    await page.getByLabel(lookup.phone.label).fill(phone);
    const lookupResponse = waitForPost(page, "/api/proxy/lookup");
    await page.getByRole("button", { name: lookup.check }).click();
    const response = await lookupResponse;
    expect(response.status()).toBe(200);
    expect(((await response.json()) as { status: string }).status).toBe(status);
    expect(leakagePattern.test(await response.text())).toBe(false);
    expect((await response.text()).includes(phone)).toBe(false);
    await expect(page.getByRole("status")).toHaveText(publicCopy[status]);
    await expect(page.locator("main time")).toHaveCount(
      status === "HIGH_RISK" ? 1 : 0,
    );
  } finally {
    if (!real) await page.unroute(endpoint);
  }
}

export function watchPrivacy(
  page: Page,
  privateValues: string[],
  allowStaffDetails = false,
) {
  const urls: string[] = [];
  page.on("request", (request) => urls.push(request.url()));
  return async () => {
    const browserState = await page.evaluate(() =>
      [
        location.href,
        JSON.stringify(localStorage),
        JSON.stringify(sessionStorage),
        document.cookie,
      ].join("\n"),
    );
    const exposed = [...urls, browserState]
      .map((value) => decodeURI(value))
      .join("\n");
    expect(
      phonePattern.test(exposed),
      "full phone number in URL or storage",
    ).toBe(false);
    expect(
      leakagePattern.test(exposed),
      "private field or token in URL or storage",
    ).toBe(false);
    expect(
      /(?:ona_at|ona_rt)=/.test(browserState),
      "script-readable session cookie",
    ).toBe(false);
    expect(
      privateValues.some((value) => exposed.includes(value)),
      "private input in URL or storage",
    ).toBe(false);
    if (!allowStaffDetails) {
      const documentHasFullPhone = await page
        .locator("main")
        .innerText()
        .then((text) => phonePattern.test(text));
      expect(documentHasFullPhone, "full phone number in rendered text").toBe(
        false,
      );
    }
  };
}

export function assertMaskedResponse(raw: string) {
  expect(
    phonePattern.test(raw),
    "full phone number in public or session response",
  ).toBe(false);
  expect(
    leakagePattern.test(raw),
    "private field in public or session response",
  ).toBe(false);
}
