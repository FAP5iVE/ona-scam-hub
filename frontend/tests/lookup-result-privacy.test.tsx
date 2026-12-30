// @vitest-environment jsdom
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { onlineManager } from "@tanstack/react-query";
import { LookupCheck } from "@/components/lookup/LookupCheck";
import { lookup, publicCopy } from "@/lib/copy";
import { getQueryClient, QueryProvider } from "@/lib/query/provider";
import highRisk from "../../contracts/fixtures/lookup/high_risk.json";
import pending from "../../contracts/fixtures/lookup/pending_review.json";
import appeal from "../../contracts/fixtures/lookup/under_appeal.json";
import unknown from "../../contracts/fixtures/lookup/unknown.json";
import limited from "../../contracts/fixtures/lookup/rate_limited.json";

afterEach(() => {
  cleanup();
  getQueryClient().clear();
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

function submit() {
  render(
    <QueryProvider>
      <LookupCheck />
    </QueryProvider>,
  );
  fireEvent.change(screen.getByLabelText(lookup.type), {
    target: { value: "website" },
  });
  const input = screen.getByLabelText(lookup.website.label);
  fireEvent.change(input, { target: { value: "example.test" } });
  fireEvent.click(screen.getByRole("button", { name: lookup.check }));
  return input;
}

it.each([unknown, pending, highRisk, appeal])(
  "renders only the current $body.status result",
  async ({ body }) => {
    const fetch = vi.fn().mockResolvedValue(Response.json(body));
    vi.stubGlobal("fetch", fetch);
    const input = submit();
    expect(await screen.findByText(body.message)).toBeDefined();
    expect(fetch).toHaveBeenCalledWith(
      "/api/proxy/lookup",
      expect.objectContaining({
        method: "POST",
        body: JSON.stringify({ type: "website", value: "example.test" }),
      }),
    );
    fireEvent.change(input, { target: { value: "other.example.test" } });
    expect(screen.queryByText(body.message)).toBeNull();
  },
);

it("rejects unpinned wording even when the response schema is otherwise valid", async () => {
  const message = "Unapproved response copy";
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue(Response.json({ ...unknown.body, message })),
  );
  submit();
  expect(await screen.findByText(publicCopy.generic_error)).toBeDefined();
  expect(screen.queryByText(message)).toBeNull();
});

it("enables another check once the countdown expires", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue(
      Response.json(limited.body, {
        status: 429,
        headers: { "Retry-After": "1" },
      }),
    ),
  );
  const input = submit();
  expect(await screen.findByText(publicCopy.rate_limit)).toBeDefined();
  const button = screen.getByRole<HTMLButtonElement>("button", {
    name: lookup.check,
  });
  expect(button.disabled).toBe(true);
  fireEvent.change(input, { target: { value: "other.example.test" } });
  expect(button.disabled).toBe(true);
  await waitFor(() => expect(button.disabled).toBe(false), { timeout: 2500 });
});

it("fails promptly offline and does not resend on reconnect", async () => {
  const connection = onlineManager.isOnline();
  const fetch = vi.fn().mockRejectedValue(new TypeError("Network unavailable"));
  vi.stubGlobal("fetch", fetch);
  onlineManager.setOnline(false);
  try {
    submit();
    expect(await screen.findByText(publicCopy.generic_error)).toBeDefined();
    onlineManager.setOnline(true);
    expect(fetch).toHaveBeenCalledOnce();
  } finally {
    onlineManager.setOnline(connection);
  }
});
