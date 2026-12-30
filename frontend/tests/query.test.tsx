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
