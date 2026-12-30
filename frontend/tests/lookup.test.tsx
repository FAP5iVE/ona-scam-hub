// @vitest-environment jsdom
import {
  act,
  cleanup,
  fireEvent,
  render,
  screen,
} from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { LookupCheck } from "@/components/lookup/LookupCheck";
import { getQueryClient, QueryProvider } from "@/lib/query/provider";
import { publicCopy } from "@/lib/copy";
import highRisk from "../../contracts/fixtures/lookup/high_risk.json";
import limited from "../../contracts/fixtures/lookup/rate_limited.json";

afterEach(() => {
  cleanup();
  getQueryClient().clear();
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

function submit(value = "+265000000923") {
  render(
    <QueryProvider>
      <LookupCheck />
    </QueryProvider>,
  );
  fireEvent.change(screen.getByLabelText("Phone number"), {
    target: { value },
  });
  fireEvent.click(screen.getByRole("button", { name: "Check" }));
}

it("keeps invalid input in the form and does not call the proxy", async () => {
  const fetcher = vi.fn();
  vi.stubGlobal("fetch", fetcher);
  submit("invalid");
  expect(await screen.findByRole("alert")).toBeDefined();
  expect(
    (screen.getByLabelText("Phone number") as HTMLInputElement).value,
  ).toBe("invalid");
  expect(fetcher).not.toHaveBeenCalled();
});

it("rejects unexpected private response fields and does not retain the lookup in query state", async () => {
  const input = "+265000000923";
  const fetcher = vi.fn(async () =>
    Response.json({ ...highRisk.body, normalized_value: input }),
  );
  vi.stubGlobal("fetch", fetcher);
  submit(input);
  expect(await screen.findByText(publicCopy.generic_error)).toBeDefined();
  expect(screen.queryByText(highRisk.body.message)).toBeNull();
  expect(fetcher).toHaveBeenCalledWith(
    "/api/proxy/lookup",
    expect.objectContaining({
      method: "POST",
      body: JSON.stringify({ type: "phone", value: input }),
    }),
  );
  const client = getQueryClient();
  expect(client.getQueryCache().getAll()).toHaveLength(0);
  expect(
    client
      .getMutationCache()
      .getAll()
      .map(({ state }) => state.variables),
  ).not.toContain(input);
});

it.each([undefined, "malformed"])(
  "does not guess a delay for Retry-After %s",
  async (header) => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () =>
        Response.json(limited.body, {
          status: 429,
          headers: header ? { "Retry-After": header } : {},
        }),
      ),
    );
    submit();
    expect(await screen.findByText(publicCopy.rate_limit)).toBeDefined();
    expect(screen.queryByText(/Try again in/)).toBeNull();
    expect(
      (screen.getByRole("button", { name: "Check" }) as HTMLButtonElement)
        .disabled,
    ).toBe(false);
  },
);

it("shows the notice only after a pending check crosses four seconds", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn(() => new Promise<Response>(() => {})),
  );
  vi.useFakeTimers();
  submit();
  await act(async () => vi.advanceTimersByTimeAsync(100));
  expect(screen.queryByText(publicCopy.cold_start)).toBeNull();
  await act(async () => vi.advanceTimersByTimeAsync(4_000));
  expect(screen.getByText(publicCopy.cold_start)).toBeDefined();
});

it("shows the pinned generic error after a failed fetch without retrying", async () => {
  const fetcher = vi.fn(async () => {
    throw new Error("Offline");
  });
  vi.stubGlobal("fetch", fetcher);
  submit();
  expect(await screen.findByText(publicCopy.generic_error)).toBeDefined();
  expect(fetcher).toHaveBeenCalledTimes(1);
});
