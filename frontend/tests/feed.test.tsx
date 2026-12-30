// @vitest-environment jsdom
import {
  act,
  cleanup,
  fireEvent,
  render,
  screen,
  within,
} from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { FlagFeed } from "@/components/feed/FlagFeed";
import { type FeedPage, FeedResponse } from "@/components/feed/schema";
import { copy } from "@/lib/copy";
import { getQueryClient, QueryProvider } from "@/lib/query/provider";
import success from "../../contracts/fixtures/recentFlags/success.json";
import invalidCursor from "../../contracts/fixtures/recentFlags/invalid_cursor.json";
import unavailable from "../../contracts/fixtures/recentFlags/unavailable.json";

const initialFlag = FeedResponse.parse(success.body).items[0]!;
const initialPage = { items: [initialFlag], next_cursor: "feed-page-two" };

function renderFeed(page: FeedPage = initialPage) {
  return render(
    <QueryProvider>
      <FlagFeed initialPage={page} />
    </QueryProvider>,
  );
}

afterEach(() => {
  cleanup();
  getQueryClient().clear();
  vi.unstubAllGlobals();
});

it("shows an empty feed without requesting another page", () => {
  const fetcher = vi.fn();
  vi.stubGlobal("fetch", fetcher);
  renderFeed({ items: [], next_cursor: null });
  expect(
    screen.getByText("There are no recent flags. Check again later."),
  ).toBeDefined();
  expect(screen.queryByRole("button")).toBeNull();
  expect(fetcher).not.toHaveBeenCalled();
});

it("loads only on demand, then appends tied rows in API order", async () => {
  let deliver!: (response: Response) => void;
  const fetcher = vi.fn(
    () =>
      new Promise<Response>((resolve) => {
        deliver = resolve;
      }),
  );
  vi.stubGlobal("fetch", fetcher);
  renderFeed();
  expect(screen.getByText(initialFlag.masked_identifier)).toBeDefined();
  expect(fetcher).not.toHaveBeenCalled();

  fireEvent.click(screen.getByRole("button", { name: copy.more }));
  expect(await screen.findByText(copy.loading)).toBeDefined();
  expect(fetcher).toHaveBeenCalledExactlyOnceWith(
    "/api/proxy/feed/recent-flags?cursor=feed-page-two",
    expect.objectContaining({ method: "GET" }),
  );
  await act(async () =>
    deliver(
      Response.json({
        items: [
          { ...initialFlag, masked_identifier: "+265 ******24" },
          initialFlag,
        ],
        next_cursor: null,
      }),
    ),
  );
  expect(await screen.findByText(copy.end)).toBeDefined();
  expect(screen.queryByRole("button", { name: copy.more })).toBeNull();
  const rows = Array.from(
    screen.getByText("+265 ******24").closest("ul")!.children,
  );
  expect(
    rows.map(
      (row) => within(row as HTMLElement).getByText(/\+265/).textContent,
    ),
  ).toEqual(["+265 ******23", "+265 ******24", "+265 ******23"]);
});

it("preserves the current page on a network error and retries only on request", async () => {
  const fetcher = vi
    .fn()
    .mockResolvedValueOnce(Response.json(unavailable.body, { status: 503 }))
    .mockResolvedValueOnce(Response.json({ items: [], next_cursor: null }));
  vi.stubGlobal("fetch", fetcher);
  renderFeed();
  fireEvent.click(screen.getByRole("button", { name: copy.more }));
  expect((await screen.findByRole("alert")).textContent).toContain(copy.error);
  expect(screen.getByText(initialFlag.masked_identifier)).toBeDefined();
  expect(fetcher).toHaveBeenCalledTimes(1);
  fireEvent.click(screen.getByRole("button", { name: copy.more }));
  expect(await screen.findByText(copy.end)).toBeDefined();
  expect(fetcher).toHaveBeenCalledTimes(2);
});

it("recovers a bad cursor by linking to the first page", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => Response.json(invalidCursor.body, { status: 400 })),
  );
  renderFeed();
  fireEvent.click(screen.getByRole("button", { name: copy.more }));
  const reset = await screen.findByRole("link", {
    name: "Start from the first page",
  });
  expect(reset.getAttribute("href")).toBe("/feed");
  expect(screen.getByText(initialFlag.masked_identifier)).toBeDefined();
});

it.each([
  { masked_identifier: "+265000000923" },
  { normalized_value: "+265000000923" },
  { lookup_key: "private" },
])("rejects a response with a full value or private field %j", (changes) => {
  expect(
    FeedResponse.safeParse({
      items: [{ ...initialFlag, ...changes }],
      next_cursor: null,
    }).success,
  ).toBe(false);
});
