// @vitest-environment jsdom
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { MyReports } from "@/components/account/MyReports";
import { accountReportsCopy } from "@/lib/copy";
import { getQueryClient, QueryProvider } from "@/lib/query/provider";
import list from "../../contracts/fixtures/myReports/success.json";

afterEach(() => {
  cleanup();
  getQueryClient().clear();
  vi.unstubAllGlobals();
});

it("rolls back a failed retraction and keeps the identifier masked", async () => {
  let respond!: (response: Response) => void;
  const submit = vi.fn(
    () =>
      new Promise<Response>((resolve) => {
        respond = resolve;
      }),
  );
  const record = { ...list.body.items[0]!, status: "open" };
  const fetcher = vi.fn((path: string) =>
    path.endsWith("/retract")
      ? submit()
      : Promise.resolve(Response.json({ items: [record], next_cursor: null })),
  );
  vi.stubGlobal("fetch", fetcher);
  render(
    <QueryProvider>
      <MyReports />
    </QueryProvider>,
  );
  expect(await screen.findByText(record.masked_identifier)).toBeDefined();
  fireEvent.click(
    screen.getByRole("button", { name: accountReportsCopy.retract }),
  );
  expect(submit).not.toHaveBeenCalled();
  expect(screen.getByText(accountReportsCopy.confirm)).toBeDefined();
  fireEvent.click(
    screen.getByRole("button", { name: accountReportsCopy.retract }),
  );
  expect(
    await screen.findByText(accountReportsCopy.states.retracted),
  ).toBeDefined();
  respond(
    Response.json(
      {
        error: {
          code: "unavailable",
          message: "Synthetic failure",
          request_id: "fixture",
        },
      },
      { status: 503 },
    ),
  );
  await waitFor(() =>
    expect(screen.getByText(accountReportsCopy.states.open)).toBeDefined(),
  );
  expect(screen.getByRole("alert").textContent).toContain(
    accountReportsCopy.failed,
  );
  expect(document.body.textContent).not.toMatch(/\+265\s?\d{9}/);
});

it("shows the empty state without attempting a retraction", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => Response.json({ items: [], next_cursor: null })),
  );
  render(
    <QueryProvider>
      <MyReports />
    </QueryProvider>,
  );
  expect(await screen.findByText(accountReportsCopy.empty)).toBeDefined();
  expect(
    screen.queryByRole("button", { name: accountReportsCopy.retract }),
  ).toBeNull();
});

it("does not restore account cache after the BFF ends the session", async () => {
  let respond!: (response: Response) => void;
  const record = { ...list.body.items[0]!, status: "open" };
  vi.stubGlobal(
    "fetch",
    vi.fn((path: string) =>
      path.endsWith("/retract")
        ? new Promise<Response>((resolve) => {
            respond = resolve;
          })
        : Promise.resolve(
            Response.json({ items: [record], next_cursor: null }),
          ),
    ),
  );
  render(
    <QueryProvider>
      <MyReports />
    </QueryProvider>,
  );
  expect(await screen.findByText(record.masked_identifier)).toBeDefined();
  fireEvent.click(
    screen.getByRole("button", { name: accountReportsCopy.retract }),
  );
  fireEvent.click(
    screen.getByRole("button", { name: accountReportsCopy.retract }),
  );
  expect(
    await screen.findByText(accountReportsCopy.states.retracted),
  ).toBeDefined();
  respond(
    Response.json(
      {
        error: {
          code: "auth_invalid",
          message: "Session ended",
          request_id: "fixture",
        },
      },
      { status: 401, headers: { "X-Ona-Session": "ended" } },
    ),
  );
  await screen.findByRole("link", { name: "Log in" });
  expect(screen.queryByText(record.masked_identifier)).toBeNull();
  expect(getQueryClient().getQueryData(["reports", "mine"])).toBeUndefined();
});
