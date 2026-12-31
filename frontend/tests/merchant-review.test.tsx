// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { ReplyForm } from "@/components/review/ReplyForm";
import { ReviewForm } from "@/components/review/ReviewForm";
import { reviewCopy } from "@/lib/copy";
import { getQueryClient, QueryProvider } from "@/lib/query/provider";
import tags from "../../contracts/fixtures/listTags/success.json";
import success from "../../contracts/fixtures/createReview/success.json";
import duplicate from "../../contracts/fixtures/createReview/duplicate_review.json";
import ownShop from "../../contracts/fixtures/createReview/own_shop.json";

const refresh = vi.hoisted(() => vi.fn());
vi.mock("next/navigation", () => ({ useRouter: () => ({ refresh }) }));

afterEach(() => {
  cleanup();
  getQueryClient().clear();
  vi.unstubAllGlobals();
  refresh.mockClear();
});

async function fillReview(fixture: { status: number; body: unknown }) {
  const requests = vi.fn().mockImplementation((path: string) => {
    if (path.includes("/tags?"))
      return Promise.resolve(Response.json(tags.body));
    return Promise.resolve(
      Response.json(fixture.body, { status: fixture.status }),
    );
  });
  vi.stubGlobal("fetch", requests);
  render(
    <QueryProvider>
      <ReviewForm slug="example-retailer" />
    </QueryProvider>,
  );
  fireEvent.click(
    await screen.findByRole("radio", { name: reviewCopy.ratingOption(4) }),
  );
  const tag = tags.body.items.find((item) => item.kind === "review")!;
  fireEvent.click(screen.getByRole("checkbox", { name: tag.label }));
  for (const scam of tags.body.items.filter((item) => item.kind === "scam")) {
    expect(screen.queryByRole("checkbox", { name: scam.label })).toBeNull();
  }
  return requests;
}

it("submits the review and announces that a supplied comment awaits approval", async () => {
  const requests = await fillReview(success);
  fireEvent.change(screen.getByLabelText(reviewCopy.comment), {
    target: { value: "Synthetic review awaiting approval" },
  });
  fireEvent.click(screen.getByRole("button", { name: reviewCopy.send }));
  await screen.findByText(reviewCopy.pendingComment);
  expect(screen.getByRole("status")).toBe(document.activeElement);
  expect(screen.queryByText("Synthetic review awaiting approval")).toBeNull();
  expect(refresh).toHaveBeenCalledTimes(1);
  expect(requests).toHaveBeenCalledWith(
    "/api/proxy/merchants/example-retailer/reviews",
    expect.objectContaining({
      method: "POST",
      body: JSON.stringify({
        rating: 4,
        tag_ids: ["2"],
        comment: "Synthetic review awaiting approval",
      }),
    }),
  );
});

it.each([
  [duplicate, reviewCopy.duplicate],
  [ownShop, reviewCopy.ownShop],
] as const)(
  "shows the API review restriction while retaining input",
  async (fixture, message) => {
    await fillReview(fixture);
    fireEvent.change(screen.getByLabelText(reviewCopy.comment), {
      target: { value: "Synthetic draft" },
    });
    fireEvent.click(screen.getByRole("button", { name: reviewCopy.send }));
    await screen.findByText(message);
    expect(screen.getByLabelText(reviewCopy.comment)).toHaveProperty(
      "value",
      "Synthetic draft",
    );
  },
);

it("rejects comments beyond 280 Unicode characters", async () => {
  const requests = await fillReview(success);
  fireEvent.change(screen.getByLabelText(reviewCopy.comment), {
    target: { value: "a".repeat(281) },
  });
  fireEvent.click(screen.getByRole("button", { name: reviewCopy.send }));
  expect(await screen.findByRole("alert")).toBeDefined();
  expect(screen.getByText(reviewCopy.commentError)).toBeDefined();
  expect(requests).toHaveBeenCalledTimes(1);
});

it("submits an owner reply and handles an empty success response", async () => {
  const requests = vi
    .fn()
    .mockResolvedValue(new Response(null, { status: 204 }));
  const sent = vi.fn();
  vi.stubGlobal("fetch", requests);
  render(
    <QueryProvider>
      <ReplyForm
        slug="example-retailer"
        id="24"
        onSent={sent}
        onCancel={vi.fn()}
      />
    </QueryProvider>,
  );
  expect(screen.getByLabelText(reviewCopy.replyLabel)).toBe(
    document.activeElement,
  );
  fireEvent.change(screen.getByLabelText(reviewCopy.replyLabel), {
    target: { value: "Synthetic public reply" },
  });
  fireEvent.click(screen.getByRole("button", { name: reviewCopy.sendReply }));
  await screen.findByDisplayValue("");
  expect(sent).toHaveBeenCalledTimes(1);
  expect(requests).toHaveBeenCalledWith(
    "/api/proxy/reviews/24/reply",
    expect.objectContaining({ method: "POST" }),
  );
});
