// @vitest-environment jsdom
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import { AccountForm } from "@/components/auth/AccountForm";
import { VerifyPhoneForm } from "@/components/auth/VerifyPhoneForm";
import { authCopy } from "@/lib/copy";

vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace: vi.fn(), refresh: vi.fn() }),
}));

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

it.each([401, 503])(
  "uses the same message for login failure %s",
  async (status) => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(new Response(null, { status })),
    );
    const user = userEvent.setup();
    render(<AccountForm mode="login" />);
    await user.type(screen.getByLabelText(authCopy.phone), "+265000000019");
    await user.type(
      screen.getByLabelText(authCopy.password),
      "synthetic login phrase",
    );
    await user.click(screen.getByRole("button", { name: "Log in" }));
    expect((await screen.findByRole("alert")).textContent).toBe(
      authCopy.loginFailed,
    );
  },
);

it.each(["otp_wrong", "otp_expired", "otp_locked"] as const)(
  "shows the pinned %s message",
  async (code) => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        Response.json(
          {
            error: {
              code,
              message: "ignored upstream text",
              request_id: "fixture",
            },
          },
          { status: 422 },
        ),
      ),
    );
    const user = userEvent.setup();
    render(<VerifyPhoneForm />);
    await user.type(screen.getByLabelText(authCopy.code), "123456");
    await user.click(screen.getByRole("button", { name: authCopy.verify }));
    const summary = await screen.findByRole("alert");
    expect(summary.textContent).toBe(authCopy[code]);
    expect(document.activeElement).toBe(summary);
  },
);

it("focuses the request error and leaves verification as the only primary action", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn().mockRejectedValue(new Error("Test network failure")),
  );
  const user = userEvent.setup();
  render(<VerifyPhoneForm />);
  const request = screen.getByRole("button", { name: authCopy.request });
  expect(request.classList.contains("action")).toBe(false);
  expect(
    screen
      .getByRole("button", { name: authCopy.verify })
      .classList.contains("action"),
  ).toBe(true);
  await user.type(screen.getByLabelText(authCopy.phone), "+265000000019");
  await user.click(request);
  const summary = await screen.findByRole("alert");
  expect(summary.textContent).toBe(authCopy.requestFailed);
  expect(document.activeElement).toBe(summary);
});

it("starts a resend cooldown after acceptance", async () => {
  vi.stubGlobal(
    "fetch",
    vi
      .fn()
      .mockResolvedValue(
        Response.json({ status: "accepted" }, { status: 202 }),
      ),
  );
  const user = userEvent.setup();
  render(<VerifyPhoneForm />);
  await user.type(screen.getByLabelText(authCopy.phone), "+265000000019");
  await user.click(screen.getByRole("button", { name: authCopy.request }));
  expect((await screen.findByRole("status")).textContent).toBe(authCopy.sent);
  expect(screen.getByRole("button", { name: authCopy.resend })).toHaveProperty(
    "disabled",
    true,
  );
});
