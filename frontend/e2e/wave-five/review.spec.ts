import { expect, test, type Page } from "@playwright/test";
import {
  appealCopy,
  authCopy,
  lookup,
  merchantCopy,
  merchantPublicCopy,
  moderationCopy,
  pages,
  reviewCopy,
} from "../../src/lib/copy";
import { Merchant } from "../../src/lib/schemas/merchant";
import { QueueClaim } from "../../src/lib/schemas/moderation";
import { Review, ReviewPage } from "../../src/lib/schemas/review";
import {
  assertMaskedResponse,
  checkLookup,
  login,
  merchant,
  merchantSlug,
  moderator,
  readCode,
  real,
  reporter,
  waitForPost,
  watchPrivacy,
} from "./support";

test("a listed phone can be appealed with a verified code", async ({
  page,
}) => {
  const phone = "+265000000205";
  const reason = "Synthetic appeal reason";
  const checkPrivacy = watchPrivacy(page, [phone, reason]);
  await checkLookup(page, phone, "HIGH_RISK");
  await login(page, reporter);
  await page.goto("/appeal");
  await page.getByLabel(lookup.phone.label).fill(phone);
  const code = await readCode(async () => {
    await page.getByRole("button", { name: appealCopy.request }).click();
    await expect(page.getByText(appealCopy.sent)).toBeVisible();
  });
  await page.getByLabel(appealCopy.code).fill(code);
  await page.getByRole("button", { name: appealCopy.next }).click();
  await page.getByLabel(appealCopy.reason).fill(reason);
  const submitted = waitForPost(page, "/api/proxy/appeals");
  await page.getByRole("button", { name: appealCopy.submit }).click();
  const receipt = await submitted;
  expect(receipt.status()).toBe(201);
  assertMaskedResponse(await receipt.text());
  expect((await receipt.text()).includes(reason)).toBe(false);
  await expect(page.getByText(appealCopy.submitted)).toBeVisible();
  await page.reload();
  const history = page
    .locator("main")
    .getByText(appealCopy.states.open, { exact: true });
  await expect(history).toBeVisible();
  await checkLookup(page, phone, "UNDER_APPEAL");
  await checkPrivacy();
});

async function decide(page: Page, kind: "merchant_verification" | "report") {
  await page.getByLabel(moderationCopy.choose).selectOption(kind);
  const claiming = waitForPost(page, "/api/proxy/mod/queue/claim");
  await page.getByRole("button", { name: moderationCopy.claim }).click();
  const claimedResponse = await claiming;
  expect(claimedResponse.status()).toBe(200);
  const claim = QueueClaim.parse(await claimedResponse.json());
  await expect(
    page.getByRole("heading", { name: moderationCopy.cases[kind] }),
  ).toBeVisible();
  const decisionPath =
    kind === "merchant_verification" ? "merchant-verifications" : "reports";
  const decision = waitForPost(
    page,
    "/api/proxy/mod/" + decisionPath + "/" + claim.id + "/decision",
  );
  await page.getByRole("radio", { name: moderationCopy.accept }).check();
  await page.getByLabel(moderationCopy.note).fill("Synthetic staff decision");
  await page.getByRole("button", { name: moderationCopy.save }).click();
  expect((await decision).status()).toBe(204);
  await expect(page.getByText(moderationCopy.saved)).toBeVisible();
  await expect(
    page.getByRole("heading", { name: moderationCopy.cases[kind] }),
  ).toHaveCount(0);
  return claim;
}

test("merchant verifies a business phone, staff accepts the request, and a customer reviews the profile", async ({
  page,
  browser,
  baseURL,
}) => {
  const businessPhone = "+265000000293";
  const note = "Synthetic business verification";
  const checkMerchantPrivacy = watchPrivacy(page, [businessPhone, note]);
  await login(page, merchant, "/merchant/verification", "merchant");
  await page.getByLabel(lookup.phone.label).fill(businessPhone);
  const code = await readCode(async () => {
    await page.getByRole("button", { name: merchantCopy.sendCode }).click();
    await expect(page.getByText(merchantCopy.codeSent)).toBeVisible();
  });
  await page.getByLabel(authCopy.code).fill(code);
  await page.getByRole("button", { name: merchantCopy.verifyCode }).click();
  await expect(
    page.getByText(merchantCopy.badge.phone_verified, { exact: true }),
  ).toBeVisible();
  await page.getByLabel(merchantCopy.verificationNote).fill(note);
  await page
    .getByRole("button", { name: merchantCopy.submitVerification })
    .click();
  await expect(
    page.getByText(merchantCopy.verificationPending, { exact: true }),
  ).toBeVisible();

  const staff = await browser.newPage(baseURL ? { baseURL } : {});
  try {
    const checkStaffPrivacy = watchPrivacy(staff, [businessPhone, note], true);
    await login(staff, moderator, "/mod", "wave-five-moderator");
    const claim = await decide(staff, "merchant_verification");
    expect(claim.details.kind).toBe("merchant_verification");
    if (claim.details.kind !== "merchant_verification")
      throw new Error("Unexpected verification case");
    expect(claim.details.merchant_slug).toBe(real ? merchantSlug : "demo-shop");
    await checkStaffPrivacy();
  } finally {
    await staff.close();
  }
  if (real) {
    await page.reload();
    await expect(
      page.getByText(merchantCopy.verificationAccepted, { exact: true }),
    ).toBeVisible();
  }
  await checkMerchantPrivacy();

  const customer = await browser.newPage(baseURL ? { baseURL } : {});
  try {
    const checkCustomerPrivacy = watchPrivacy(customer, [
      businessPhone,
      note,
      reporter,
    ]);
    await login(customer, reporter);
    await customer.goto("/m/" + merchantSlug);
    await expect(
      customer.getByRole("heading", { name: merchantPublicCopy.reviews }),
    ).toBeVisible();
    await expect(
      customer.getByText(
        real
          ? merchantCopy.badge.business_verified
          : merchantCopy.badge.phone_verified,
        { exact: true },
      ),
    ).toBeVisible();
    const rating = customer.getByRole("radio", {
      name: reviewCopy.ratingOption(5),
    });
    try {
      await expect(rating).toBeVisible();
    } catch (failure) {
      if (!real) throw failure;
      const session = await customer.request.get("/api/proxy/auth/me");
      const profile = await customer.request.get(
        "/api/proxy/merchants/" + merchantSlug,
      );
      throw new Error(
        "Review form did not render. Session probe HTTP " +
          session.status() +
          ", merchant probe HTTP " +
          profile.status(),
        { cause: failure },
      );
    }
    await rating.check();
    await customer.getByRole("checkbox", { name: "Clear pricing" }).check();
    const reviewsPath = "/api/proxy/merchants/" + merchantSlug + "/reviews";
    const reviewResponse = waitForPost(customer, reviewsPath);
    await customer.getByRole("button", { name: reviewCopy.send }).click();
    const response = await reviewResponse;
    expect(response.status()).toBe(201);
    const review = Review.parse(await response.json());
    await expect(customer.getByText(reviewCopy.received)).toBeVisible();

    if (real) {
      const profile = await customer.request.get(
        "/api/proxy/merchants/" + merchantSlug,
      );
      expect(profile.status()).toBe(200);
      const body = Merchant.parse(await profile.json());
      expect(body.rating_summary.review_count).toBe(3);
      const published = await customer.request.get(reviewsPath);
      expect(published.status()).toBe(200);
      const listing = ReviewPage.parse(await published.json());
      expect(
        listing.items.some(
          ({ id, rating }) => id === review.id && rating === 5,
        ),
      ).toBe(true);
    }
    await checkCustomerPrivacy();
  } finally {
    await customer.close();
  }
});

test("a moderator records a report decision from an authorized claim", async ({
  page,
}) => {
  const checkPrivacy = watchPrivacy(
    page,
    [moderator, "Synthetic staff decision"],
    true,
  );
  await login(page, moderator, "/mod", "wave-five-moderator");
  const claim = await decide(page, "report");
  expect(claim.details.kind).toBe("report");
  await expect(
    page.getByRole("heading", { name: pages.moderation.title }),
  ).toBeVisible();
  await checkPrivacy();
});
