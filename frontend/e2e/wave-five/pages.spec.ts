import { expect, test } from "@playwright/test";
import { FlagPage } from "../../src/lib/schemas/identifier";
import { assertMaskedResponse, real, watchPrivacy } from "./support";

test("every recent flags response and the server-rendered feed mask identifiers", async ({
  page,
}) => {
  const checkPrivacy = watchPrivacy(page, []);
  const pageResponse = await page.goto("/feed");
  expect(pageResponse?.status()).toBe(200);
  if (!pageResponse) throw new Error("Feed document did not load");
  assertMaskedResponse(await pageResponse.text());
  await expect(
    page.getByText(real ? "+265 ******04" : "+265 ******23", { exact: true }),
  ).toBeVisible();

  const cursors = new Set<string>();
  let cursor: string | null = null;
  do {
    const query = new URLSearchParams({ limit: "1" });
    if (cursor) query.set("cursor", cursor);
    const response = await page.request.get(
      "/api/proxy/feed/recent-flags?" + query,
    );
    expect(response.status()).toBe(200);
    assertMaskedResponse(await response.text());
    const feed = FlagPage.parse(await response.json());
    expect(feed.items).toHaveLength(1);
    cursor = feed.next_cursor;
    if (cursor) {
      expect(cursors.has(cursor)).toBe(false);
      cursors.add(cursor);
    }
  } while (cursor);
  if (real) expect(cursors.size).toBeGreaterThan(0);
  await checkPrivacy();
});
