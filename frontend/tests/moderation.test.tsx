// @vitest-environment jsdom
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { ModerationQueue } from "@/components/moderation/ModerationQueue";
import { moderationCopy } from "@/lib/copy";
import { getQueryClient, QueryProvider } from "@/lib/query/provider";
import { QueueKind } from "@/lib/schemas/moderation";
import reportFixture from "../../contracts/fixtures/claimQueue/success.json";
import appealFixture from "../../contracts/fixtures/claimQueue/success_appeal.json";
import verificationFixture from "../../contracts/fixtures/claimQueue/success_merchant_verification.json";
import commentFixture from "../../contracts/fixtures/claimQueue/success_review_comment.json";
const detailFixtures = {
  report: reportFixture.body,
  appeal: appealFixture.body,
  merchant_verification: verificationFixture.body,
  review_comment: commentFixture.body,
};
const token = reportFixture.body.claim_token;
import queueCounts from "../../contracts/fixtures/queueCounts/success.json";

afterEach(() => {
  cleanup();
  getQueryClient().clear();
  vi.unstubAllGlobals();
});

function renderQueue() {
  render(
    <QueryProvider>
      <ModerationQueue />
    </QueryProvider>,
  );
}

it.each(QueueKind.options)(
  "claims and decides %s only with a private note",
  async (kind) => {
    const paths = {
      report: "reports",
      appeal: "appeals",
      merchant_verification: "merchant-verifications",
      review_comment: "reviews",
    };
    const fetcher = vi.fn(async (path: string) =>
      path.endsWith("/counts")
        ? Response.json(queueCounts.body)
        : path.endsWith("/claim")
          ? Response.json({
              ...detailFixtures[kind],
              kind,
              id: "22",
              summary: "Synthetic case",
              claim_expires_at: new Date(Date.now() + 60000).toISOString(),
            })
          : new Response(null, { status: 204 }),
    );
    vi.stubGlobal("fetch", fetcher);
    renderQueue();
    fireEvent.change(screen.getByLabelText(moderationCopy.choose), {
      target: { value: kind },
    });
    fireEvent.click(screen.getByRole("button", { name: moderationCopy.claim }));
    expect(
      await screen.findByRole("heading", { name: moderationCopy.cases[kind] }),
    ).toBeDefined();
    expect(
      screen.getByText(
        {
          report: "Synthetic report description",
          appeal: "Synthetic appeal reason",
          merchant_verification: "Synthetic verification note",
          review_comment: "Synthetic comment",
        }[kind],
      ),
    ).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: moderationCopy.save }));
    expect(await screen.findByRole("alert")).toHaveProperty(
      "textContent",
      moderationCopy.invalid,
    );
    fireEvent.click(screen.getByLabelText(moderationCopy.accept));
    fireEvent.change(screen.getByLabelText(moderationCopy.note), {
      target: { value: "Synthetic reason" },
    });
    fireEvent.click(screen.getByRole("button", { name: moderationCopy.save }));
    expect(await screen.findByText(moderationCopy.saved)).toBeDefined();
    expect(fetcher).toHaveBeenCalledWith(
      "/api/proxy/mod/" + paths[kind] + "/22/decision",
      expect.objectContaining({
        method: "POST",
        body: JSON.stringify({
          note: "Synthetic reason",
          decision: "accept",
          claim_token: token,
        }),
      }),
    );
    expect(screen.queryByText("Synthetic case")).toBeNull();
  },
);

it("shows a 204 claim as an empty queue", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (path: string) =>
      path.endsWith("/counts")
        ? Response.json(queueCounts.body)
        : new Response(null, { status: 204 }),
    ),
  );
  renderQueue();
  fireEvent.click(screen.getByRole("button", { name: moderationCopy.claim }));
  expect(await screen.findByText(moderationCopy.empty)).toBeDefined();
});

it("clears a claim after a decision conflict", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (path: string) =>
      path.endsWith("/counts")
        ? Response.json(queueCounts.body)
        : path.endsWith("/claim")
          ? Response.json({
              ...reportFixture.body,
              kind: "report",
              id: "22",
              summary: "Synthetic case",
              claim_expires_at: new Date(Date.now() + 60000).toISOString(),
            })
          : Response.json(
              {
                error: {
                  code: "claim_conflict",
                  message: "Internal",
                  request_id: "fixture",
                },
              },
              { status: 409 },
            ),
    ),
  );
  renderQueue();
  fireEvent.click(screen.getByRole("button", { name: moderationCopy.claim }));
  await screen.findByText("Synthetic case");
  fireEvent.click(screen.getByLabelText(moderationCopy.reject));
  fireEvent.change(screen.getByLabelText(moderationCopy.note), {
    target: { value: "Synthetic reason" },
  });
  fireEvent.click(screen.getByRole("button", { name: moderationCopy.save }));
  expect(await screen.findByText(moderationCopy.conflict)).toBeDefined();
  expect(screen.queryByText("Synthetic case")).toBeNull();
});

it("does not render expired claim details", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (path: string) =>
      path.endsWith("/counts")
        ? Response.json(queueCounts.body)
        : Response.json({
            ...reportFixture.body,
            kind: "report",
            id: "22",
            summary: "Synthetic case",
            claim_expires_at: new Date(Date.now() - 1000).toISOString(),
          }),
    ),
  );
  renderQueue();
  fireEvent.click(screen.getByRole("button", { name: moderationCopy.claim }));
  await waitFor(() =>
    expect(screen.getByRole("alert").textContent).toBe(moderationCopy.expired),
  );
  expect(screen.queryByText("Synthetic case")).toBeNull();
});
