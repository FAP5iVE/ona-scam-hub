// @vitest-environment jsdom
import { render } from "@testing-library/react";
import { useQueryClient } from "@tanstack/react-query";
import { expect, it } from "vitest";
import { getQueryClient, QueryProvider } from "@/lib/query/provider";
import { queryKeys } from "@/lib/query/keys";

it("shares one browser query client across providers and never retries mutations", () => {
  function VerifyClient() {
    expect(useQueryClient()).toBe(getQueryClient());
    return null;
  }
  render(
    <QueryProvider>
      <VerifyClient />
    </QueryProvider>,
  ).unmount();
  render(
    <QueryProvider>
      <VerifyClient />
    </QueryProvider>,
  );
  expect(getQueryClient().getDefaultOptions().mutations?.retry).toBe(false);
});

it("uses base keys with no identifier or cursor and only known audit filters", () => {
  const filters = {
    action: "insert" as const,
    cursor: "ignored",
    identifier: "private",
  };
  expect(queryKeys.adminAudit(filters)).toEqual([
    "admin",
    "audit",
    { action: "insert" },
  ]);
  expect(queryKeys.feed()).toEqual(["feed", {}]);
  expect(queryKeys.tags("scam")).toEqual(["tags", "scam"]);
  expect(queryKeys.reviews("synthetic-shop")).toEqual([
    "reviews",
    "synthetic-shop",
  ]);
});

it("keeps private filters out of cache keys and distinguishes the public mine slug", () => {
  const withActor = { action: "update" as const, actor_id: "42" };
  const withCursor = { limit: 10, cursor: "fixture-cursor" };
  expect(() => queryKeys.adminAudit(withActor as never)).toThrow();
  expect(() =>
    queryKeys.adminAudit({ action: "free-text" as "update" }),
  ).toThrow();
  expect(() => queryKeys.feed(withCursor)).toThrow();
  expect(() => queryKeys.reviews("fixture@example.test")).toThrow();
  expect(queryKeys.merchant("mine")).not.toEqual(queryKeys.merchantsMine);
});
