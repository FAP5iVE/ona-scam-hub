// @vitest-environment jsdom
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { AppealForm } from "@/components/appeal/AppealForm";
import { MyAppeals } from "@/components/appeal/MyAppeals";
import { appealCopy, lookup } from "@/lib/copy";
import { getQueryClient, QueryProvider } from "@/lib/query/provider";
import { errorStatus } from "@/lib/schemas/common";
import created from "../../contracts/fixtures/createAppeal/success.json";

const syntheticPhone = "+265000000123";
const fixture = created.body;

afterEach(() => {
  cleanup();
  getQueryClient().clear();
  vi.unstubAllGlobals();
});

function renderForm() {
  render(
    <QueryProvider>
      <AppealForm />
    </QueryProvider>,
  );
}
function start() {
  fireEvent.change(screen.getByLabelText(lookup.phone.label), {
    target: { value: syntheticPhone },
  });
  fireEvent.click(screen.getByRole("button", { name: appealCopy.request }));
}
async function enterReason() {
  fireEvent.change(await screen.findByLabelText(appealCopy.code), {
    target: { value: "123456" },
  });
  fireEvent.click(screen.getByRole("button", { name: appealCopy.next }));
  expect(document.activeElement).toBe(screen.getByLabelText(appealCopy.reason));
  fireEvent.change(screen.getByLabelText(appealCopy.reason), {
    target: { value: "Synthetic review request" },
  });
  fireEvent.click(screen.getByRole("button", { name: appealCopy.submit }));
}
function failure(code: keyof typeof errorStatus) {
  return Response.json(
    {
      error: { code, message: "Private upstream text", request_id: "fixture" },
    },
    { status: errorStatus[code] },
  );
}

it("requests proof and submits an appeal without putting a number in a URL", async () => {
  const fetcher = vi.fn(async (path: string) =>
    path.endsWith("/start")
      ? Response.json({ status: "accepted" }, { status: 202 })
      : Response.json(fixture, { status: 201 }),
  );
  vi.stubGlobal("fetch", fetcher);
  renderForm();
  start();
  await enterReason();
  expect(await screen.findByText(appealCopy.submitted)).toBeDefined();
  expect(fetcher.mock.calls.map(([path]) => path)).toEqual([
    "/api/proxy/appeals/start",
    "/api/proxy/appeals",
  ]);
  expect(document.body.textContent).not.toContain(syntheticPhone);
  expect(localStorage.length).toBe(0);
});

it.each(["not_listed", "appeal_open", "appeal_cooldown"] as const)(
  "shows the %s message from a start failure",
  async (code) => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => failure(code)),
    );
    renderForm();
    start();
    expect((await screen.findByRole("alert")).textContent).toContain(
      appealCopy.errors[code],
    );
    expect(document.body.textContent).not.toContain("Private upstream text");
  },
);

it.each(["otp_wrong", "otp_expired", "otp_locked"] as const)(
  "recovers from %s without preserving the submitted code",
  async (code) => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (path: string) =>
        path.endsWith("/start")
          ? Response.json({ status: "accepted" }, { status: 202 })
          : failure(code),
      ),
    );
    renderForm();
    start();
    await enterReason();
    expect((await screen.findByRole("alert")).textContent).toContain(
      appealCopy.errors[code],
    );
    expect(screen.queryByDisplayValue("123456")).toBeNull();
  },
);

it("shows all dispositions with masked values and confirms withdrawal", async () => {
  const statuses = ["open", "accepted", "rejected", "withdrawn"] as const;
  const fetcher = vi.fn(async (path: string) =>
    path.endsWith("/withdraw")
      ? new Response(null, { status: 204 })
      : Response.json({
          items: statuses.map((status, index) => ({
            ...fixture,
            id: String(index + 1),
            status,
          })),
          next_cursor: null,
        }),
  );
  vi.stubGlobal("fetch", fetcher);
  render(
    <QueryProvider>
      <MyAppeals />
    </QueryProvider>,
  );
  for (const status of statuses)
    expect(await screen.findByText(appealCopy.states[status])).toBeDefined();
  fireEvent.click(screen.getByRole("button", { name: appealCopy.withdraw }));
  expect(screen.getByText(appealCopy.confirm)).toBeDefined();
  fireEvent.click(screen.getByRole("button", { name: appealCopy.withdraw }));
  await waitFor(() =>
    expect(fetcher).toHaveBeenCalledWith(
      "/api/proxy/appeals/1/withdraw",
      expect.objectContaining({ method: "POST" }),
    ),
  );
  expect(document.body.textContent).not.toContain(syntheticPhone);
});
