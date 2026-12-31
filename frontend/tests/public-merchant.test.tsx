// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { MerchantCard } from "@/components/merchant/MerchantCard";
import { RatingSummary } from "@/components/review/RatingSummary";
import { ReviewList } from "@/components/review/ReviewList";
import { merchantCopy, merchantPublicCopy, publicCopy, copy } from "@/lib/copy";
import { ReviewPage } from "@/lib/schemas/review";
import { QueryProvider, getQueryClient } from "@/lib/query/provider";
import merchant from "../../contracts/fixtures/readMerchant/success.json";
import reviews from "../../contracts/fixtures/listReviews/success.json";

afterEach(() => {
  cleanup();
  getQueryClient().clear();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

it("shows the pinned high risk phone warning regardless of public badge", () => {
  render(
    <MerchantCard
      profile={{
        ...merchant.body,
        rating_summary: { review_count: 8, average_rating: 4.7 },
        badge: "trusted",
        phone_status: "HIGH_RISK",
      }}
    />,
  );
  expect(
    screen.getByRole("heading", { level: 1, name: merchant.body.name }),
  ).toBeDefined();
  expect(screen.getByText(merchantCopy.badge.trusted)).toBeDefined();
  expect(screen.getByText(publicCopy.HIGH_RISK)).toBeDefined();
  expect(screen.getByText(publicCopy.caution)).toBeDefined();
});

it("copies a canonical profile link with a visible confirmation", async () => {
  const writeText = vi.fn().mockResolvedValue(undefined);
  Object.defineProperty(navigator, "clipboard", {
    value: { writeText },
    configurable: true,
  });
  render(
    <MerchantCard
      profile={{
        ...merchant.body,
        rating_summary: { review_count: 8, average_rating: 4.7 },
        badge: "phone_verified",
        phone_status: "UNKNOWN",
      }}
    />,
  );
  fireEvent.click(
    screen.getByRole("button", { name: merchantPublicCopy.copyLink }),
  );
  await screen.findByText(merchantPublicCopy.copied);
  expect(writeText).toHaveBeenCalledWith(
    location.origin + "/m/" + merchant.body.slug,
  );
});

it("shows public review details and loads more by cursor", async () => {
  const next = {
    ...reviews.body.items[0]!,
    id: "26",
    rating: 2,
    comment: undefined,
    reply: undefined,
  };
  const fetcher = vi
    .fn()
    .mockResolvedValueOnce(Response.json({ items: [next], next_cursor: null }));
  vi.stubGlobal("fetch", fetcher);
  render(
    <QueryProvider>
      <ReviewList
        slug={merchant.body.slug}
        initialPage={ReviewPage.parse({
          ...reviews.body,
          next_cursor: "synthetic-next",
        })}
      />
    </QueryProvider>,
  );
  expect(screen.getByText(reviews.body.items[0]!.comment!)).toBeDefined();
  fireEvent.click(screen.getByRole("button", { name: copy.more }));
  await screen.findByText(/2 out of 5/);
  expect(fetcher).toHaveBeenCalledWith(
    "/api/proxy/merchants/" +
      merchant.body.slug +
      "/reviews?cursor=synthetic-next",
    expect.anything(),
  );
});

it("rejects review responses that disclose an extra private field", async () => {
  const fetcher = vi.fn().mockResolvedValueOnce(
    Response.json({
      items: [{ ...reviews.body.items[0], reviewer_id: "21" }],
      next_cursor: null,
    }),
  );
  vi.stubGlobal("fetch", fetcher);
  render(
    <QueryProvider>
      <ReviewList slug={merchant.body.slug} />
    </QueryProvider>,
  );
  await screen.findByRole("alert");
  expect(screen.queryByText(reviews.body.items[0]!.comment!)).toBeNull();
});

it("describes empty reviews without inventing a rating", () => {
  render(
    <QueryProvider>
      <ReviewList
        slug={merchant.body.slug}
        initialPage={{ items: [], next_cursor: null }}
      />
    </QueryProvider>,
  );
  expect(screen.getByText(merchantPublicCopy.noReviews)).toBeDefined();
  expect(screen.queryByText(/out of 5/)).toBeNull();
});

it("renders the published aggregate independently of loaded reviews", () => {
  render(
    <RatingSummary summary={{ review_count: 42, average_rating: 4.49 }} />,
  );
  expect(
    screen.getByText(merchantPublicCopy.ratingValue("4.49")),
  ).toBeDefined();
  expect(screen.getByText(merchantPublicCopy.ratingCount(42))).toBeDefined();
});
