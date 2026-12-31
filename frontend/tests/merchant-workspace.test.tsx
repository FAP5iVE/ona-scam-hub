// @vitest-environment jsdom
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { MerchantWorkspace } from "@/components/merchant/MerchantWorkspace";
import { ProfileForm } from "@/components/merchant/ProfileForm";
import { MerchantPhoneForm } from "@/components/merchant/MerchantPhoneForm";
import { VerificationForm } from "@/components/merchant/VerificationForm";
import { authCopy, merchantCopy, publicCopy } from "@/lib/copy";
import { QueryProvider, getQueryClient } from "@/lib/query/provider";
import { queryKeys } from "@/lib/query/keys";
import { MerchantCreate, Slug } from "@/lib/schemas/merchant";
import created from "../../contracts/fixtures/createMerchant/success.json";
import notFound from "../../contracts/fixtures/myMerchant/not_found.json";
import slugTaken from "../../contracts/fixtures/createMerchant/slug_taken.json";
import otpAccepted from "../../contracts/fixtures/requestMerchantOtp/success.json";
import phoneVerified from "../../contracts/fixtures/verifyMerchantPhone/success.json";
import wrong from "../../contracts/fixtures/verifyMerchantPhone/otp_wrong.json";
import expired from "../../contracts/fixtures/verifyMerchantPhone/otp_expired.json";
import locked from "../../contracts/fixtures/verifyMerchantPhone/otp_locked.json";
import verification from "../../contracts/fixtures/submitMerchantVerification/success.json";
import pending from "../../contracts/fixtures/submitMerchantVerification/verification_pending.json";

type Fixture = { body: unknown; status: number };
const response = (fixture: Fixture) =>
  Response.json(fixture.body, { status: fixture.status });

afterEach(() => {
  cleanup();
  getQueryClient().clear();
  vi.unstubAllGlobals();
});

it("rejects reserved, malformed and out-of-range slugs", () => {
  for (const slug of [
    "me",
    "ab",
    "A-shop",
    "a--b",
    "-shop",
    "shop-",
    "a".repeat(49),
  ])
    expect(Slug.safeParse(slug).success).toBe(false);
  expect(
    MerchantCreate.safeParse({ slug: "one-shop", name: "Shop" }).success,
  ).toBe(true);
});

it("keeps profile details after a slug conflict and resubmits them", async () => {
  const onSaved = vi.fn();
  const fetcher = vi
    .fn()
    .mockResolvedValueOnce(response(slugTaken))
    .mockResolvedValueOnce(
      response({
        ...created,
        body: { ...created.body, verification_status: "unverified" },
      }),
    );
  vi.stubGlobal("fetch", fetcher);
  render(<ProfileForm onSaved={onSaved} />);
  fireEvent.click(screen.getByRole("button", { name: merchantCopy.create }));
  expect(fetcher).not.toHaveBeenCalled();
  expect(screen.getByRole("alert")).toBe(document.activeElement);
  fireEvent.change(screen.getByLabelText(merchantCopy.name), {
    target: { value: created.body.name },
  });
  fireEvent.change(screen.getByLabelText(merchantCopy.slug), {
    target: { value: "example-retailer" },
  });
  fireEvent.change(screen.getByLabelText(merchantCopy.description), {
    target: { value: created.body.description },
  });
  fireEvent.click(screen.getByRole("button", { name: merchantCopy.create }));
  await screen.findByRole("alert");
  expect(screen.getByLabelText(merchantCopy.slug)).toHaveProperty(
    "value",
    "example-retailer",
  );
  expect(
    screen.getByLabelText(merchantCopy.slug).getAttribute("aria-invalid"),
  ).toBe("true");
  fireEvent.change(screen.getByLabelText(merchantCopy.slug), {
    target: { value: "example-retailer-two" },
  });
  fireEvent.click(screen.getByRole("button", { name: merchantCopy.create }));
  await waitFor(() =>
    expect(onSaved).toHaveBeenCalledWith({
      ...created.body,
      verification_status: "unverified",
    }),
  );
});

it.each([wrong, expired, locked])(
  "shows the OTP failure and permits another code request ($body.error.code)",
  async (failure) => {
    const fetcher = vi
      .fn()
      .mockResolvedValueOnce(response(otpAccepted))
      .mockResolvedValueOnce(response(failure));
    vi.stubGlobal("fetch", fetcher);
    const onVerified = vi.fn();
    render(<MerchantPhoneForm onVerified={onVerified} />);
    fireEvent.change(screen.getByLabelText(authCopy.phone), {
      target: { value: "+265 000 000 019" },
    });
    fireEvent.click(
      screen.getByRole("button", { name: merchantCopy.sendCode }),
    );
    const code = await screen.findByLabelText(authCopy.code);
    expect(screen.queryByLabelText(authCopy.phone)).toBeNull();
    expect(fetcher).toHaveBeenCalledWith(
      "/api/proxy/merchants/me/phone/otp/request",
      expect.objectContaining({
        body: JSON.stringify({ phone: "+265000000019" }),
      }),
    );
    fireEvent.change(code, { target: { value: "123456" } });
    fireEvent.click(
      screen.getByRole("button", { name: merchantCopy.verifyCode }),
    );
    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toContain(
      authCopy[
        failure.body.error.code as "otp_wrong" | "otp_expired" | "otp_locked"
      ],
    );
    expect(code.getAttribute("aria-invalid")).toBe("true");
    expect(onVerified).not.toHaveBeenCalled();
    fireEvent.click(
      screen.getByRole("button", { name: merchantCopy.resendCode }),
    );
    expect(screen.getByLabelText(authCopy.phone)).toHaveProperty("value", "");
  },
);

it("continues all three steps and removes the phone and OTP after verification", async () => {
  const fetcher = vi
    .fn()
    .mockResolvedValueOnce(response(notFound))
    .mockResolvedValueOnce(
      response({
        ...created,
        body: { ...created.body, verification_status: "unverified" },
      }),
    )
    .mockResolvedValueOnce(response(otpAccepted))
    .mockResolvedValueOnce(
      response({
        ...phoneVerified,
        body: { ...phoneVerified.body, verification_status: "unverified" },
      }),
    )
    .mockResolvedValueOnce(response(verification));
  vi.stubGlobal("fetch", fetcher);
  render(
    <QueryProvider>
      <MerchantWorkspace view="onboard" />
    </QueryProvider>,
  );
  await screen.findByRole("heading", { name: merchantCopy.stepProfile });
  fireEvent.change(screen.getByLabelText(merchantCopy.name), {
    target: { value: created.body.name },
  });
  fireEvent.change(screen.getByLabelText(merchantCopy.slug), {
    target: { value: created.body.slug },
  });
  fireEvent.click(screen.getByRole("button", { name: merchantCopy.create }));
  await screen.findByRole("heading", { name: merchantCopy.stepPhone });
  fireEvent.change(screen.getByLabelText(authCopy.phone), {
    target: { value: "+265000000019" },
  });
  fireEvent.click(screen.getByRole("button", { name: merchantCopy.sendCode }));
  const code = await screen.findByLabelText(authCopy.code);
  fireEvent.change(code, { target: { value: "123456" } });
  fireEvent.click(
    screen.getByRole("button", { name: merchantCopy.verifyCode }),
  );
  await screen.findByRole("heading", { name: merchantCopy.stepVerification });
  expect(screen.queryByLabelText(authCopy.phone)).toBeNull();
  expect(screen.queryByLabelText(authCopy.code)).toBeNull();
  expect(
    JSON.stringify(
      getQueryClient()
        .getQueryCache()
        .getAll()
        .map((q) => q.state.data),
    ),
  ).not.toContain("+265");
  fireEvent.change(screen.getByLabelText(merchantCopy.verificationNote), {
    target: { value: "Synthetic verification note" },
  });
  fireEvent.click(
    screen.getByRole("button", { name: merchantCopy.submitVerification }),
  );
  await screen.findByText(merchantCopy.verificationPending);
  expect(screen.queryByLabelText(merchantCopy.verificationNote)).toBeNull();
  expect(getQueryClient().getQueryData(queryKeys.merchantsMine)).toEqual({
    ...phoneVerified.body,
    verification_status: "pending",
  });
});

it("recovers at the phone step using the saved profile, without resending an OTP", async () => {
  const fetcher = vi.fn().mockResolvedValueOnce(
    response({
      ...created,
      body: { ...created.body, verification_status: "unverified" },
    }),
  );
  vi.stubGlobal("fetch", fetcher);
  render(
    <QueryProvider>
      <MerchantWorkspace view="onboard" />
    </QueryProvider>,
  );
  await screen.findByRole("heading", { name: merchantCopy.stepPhone });
  expect(screen.getByLabelText(authCopy.phone)).toHaveProperty("value", "");
  expect(fetcher).toHaveBeenCalledTimes(1);
});

it("shows a high risk warning even for a business verified merchant", async () => {
  const verified = {
    ...phoneVerified.body,
    badge: "business_verified",
    verification_status: "accepted",
    phone_status: "HIGH_RISK",
  };
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValueOnce(Response.json(verified)),
  );
  render(
    <QueryProvider>
      <MerchantWorkspace view="verification" />
    </QueryProvider>,
  );
  await screen.findByText(merchantCopy.verificationAccepted);
  expect(screen.getByText(merchantCopy.badge.business_verified)).toBeDefined();
  expect(screen.getByText(publicCopy.HIGH_RISK)).toBeDefined();
  expect(screen.getByText(publicCopy.caution)).toBeDefined();
});

it.each([
  ["pending", merchantCopy.verificationPending, false],
  ["rejected", merchantCopy.verificationRejected, true],
] as const)(
  "restores the %s owner verification status on reload",
  async (status, message, canResubmit) => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValueOnce(
        Response.json({
          ...phoneVerified.body,
          verification_status: status,
        }),
      ),
    );
    render(
      <QueryProvider>
        <MerchantWorkspace view="verification" />
      </QueryProvider>,
    );
    await screen.findByText(message);
    expect(
      Boolean(screen.queryByLabelText(merchantCopy.verificationNote)),
    ).toBe(canResubmit);
  },
);

it("shows the pending response without clearing the note after a failed submission", async () => {
  const fetcher = vi.fn().mockResolvedValueOnce(response(pending));
  vi.stubGlobal("fetch", fetcher);
  const onSubmitted = vi.fn();
  render(<VerificationForm onSubmitted={onSubmitted} />);
  fireEvent.change(screen.getByLabelText(merchantCopy.verificationNote), {
    target: { value: "Synthetic note" },
  });
  fireEvent.click(
    screen.getByRole("button", { name: merchantCopy.submitVerification }),
  );
  await screen.findByText(merchantCopy.verificationPending);
  expect(screen.getByLabelText(merchantCopy.verificationNote)).toHaveProperty(
    "value",
    "Synthetic note",
  );
  expect(onSubmitted).not.toHaveBeenCalled();
});

it("clears private views when the session ends", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValueOnce(
      response({
        ...created,
        body: { ...created.body, verification_status: "unverified" },
      }),
    ),
  );
  render(
    <QueryProvider>
      <MerchantWorkspace view="dashboard" />
    </QueryProvider>,
  );
  await screen.findByLabelText(merchantCopy.name);
  window.dispatchEvent(new Event("ona-session-ended"));
  await screen.findByRole("link", { name: "Log in" });
  expect(screen.queryByLabelText(merchantCopy.name)).toBeNull();
});
