// @vitest-environment jsdom
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { AdminDashboard } from "@/components/admin/AdminDashboard";
import { AdminAudit } from "@/components/admin/AdminAudit";
import { RoleChangeForm } from "@/components/admin/RoleChangeForm";
import { adminCopy, copy } from "@/lib/copy";
import { getQueryClient, QueryProvider } from "@/lib/query/provider";
import { queryKeys } from "@/lib/query/keys";
import analytics from "../../contracts/fixtures/analyticsSummary/success.json";
import audit from "../../contracts/fixtures/auditList/success.json";
import changed from "../../contracts/fixtures/changeRole/success.json";
import conflict from "../../contracts/fixtures/changeRole/conflict.json";

const refresh = vi.hoisted(() => vi.fn());
vi.mock("next/navigation", () => ({ useRouter: () => ({ refresh }) }));

afterEach(() => {
  cleanup();
  getQueryClient().clear();
  refresh.mockReset();
  vi.unstubAllGlobals();
});

it("shows exactly the authorized current aggregate counts with an accessible table", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => Response.json(analytics.body)),
  );
  render(
    <QueryProvider>
      <AdminDashboard />
    </QueryProvider>,
  );
  const comparison = await screen.findByRole("heading", {
    name: adminCopy.bars,
  });
  expect(comparison).toBeDefined();
  const { trend, ...totals } = analytics.body;
  for (const [label, value] of Object.entries(totals)) {
    expect(
      screen.getAllByText(adminCopy[label as keyof typeof totals]).length,
    ).toBeGreaterThan(1);
    expect(screen.getAllByText(String(value)).length).toBeGreaterThan(1);
  }
  fireEvent.click(screen.getByText(adminCopy.tableLink));
  const table = screen.getByRole("table", { name: adminCopy.totalCaption });
  for (const day of trend) {
    const row = within(table)
      .getByRole("rowheader", { name: day.date })
      .closest("tr")!;
    expect(
      within(row)
        .getAllByRole("cell")
        .map((cell) => cell.textContent),
    ).toEqual([String(day.reports), String(day.high_risk)]);
  }
});

it("shows an empty summary and safely rejects an unexpected private response field", async () => {
  const fetcher = vi
    .fn()
    .mockResolvedValueOnce(
      Response.json({ ...analytics.body, phone: "synthetic private value" }),
    )
    .mockResolvedValueOnce(
      Response.json({
        reports: 0,
        high_risk: 0,
        open_appeals: 0,
        merchants: 0,
        trend: analytics.body.trend.map(({ date }) => ({
          date,
          reports: 0,
          high_risk: 0,
        })),
      }),
    );
  vi.stubGlobal("fetch", fetcher);
  render(
    <QueryProvider>
      <AdminDashboard />
    </QueryProvider>,
  );
  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toContain(copy.error);
  expect(document.body.textContent).not.toContain("synthetic private value");
  fireEvent.click(screen.getByRole("button", { name: "Try again" }));
  expect(await screen.findByText(adminCopy.emptySummary)).toBeDefined();
});

it("validates and confirms role changes, exposes only safe conflict text and clears private cache on success", async () => {
  const fetcher = vi
    .fn()
    .mockResolvedValueOnce(
      Response.json(conflict.body, { status: conflict.status }),
    )
    .mockResolvedValueOnce(Response.json(changed.body));
  vi.stubGlobal("fetch", fetcher);
  const onChanged = vi.fn();
  getQueryClient().setQueryData(queryKeys.reportsMine, ["old private cache"]);
  render(
    <QueryProvider>
      <RoleChangeForm onChanged={onChanged} />
    </QueryProvider>,
  );
  fireEvent.click(screen.getByRole("button", { name: adminCopy.reviewRole }));
  expect(screen.getByRole("alert").textContent).toContain(
    adminCopy.invalidFields,
  );
  expect(screen.getByRole("alert")).toBe(document.activeElement);
  expect(fetcher).not.toHaveBeenCalled();
  fireEvent.change(screen.getByLabelText(adminCopy.userId), {
    target: { value: changed.body.id },
  });
  fireEvent.change(screen.getByLabelText(adminCopy.role), {
    target: { value: changed.body.role },
  });
  fireEvent.click(screen.getByRole("button", { name: adminCopy.reviewRole }));
  expect(
    screen.getByText(
      adminCopy.confirm(changed.body.id, adminCopy.roleOptions.merchant),
    ),
  ).toBeDefined();
  expect(fetcher).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole("button", { name: adminCopy.cancelRole }));
  expect(fetcher).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole("button", { name: adminCopy.reviewRole }));
  fireEvent.click(screen.getByRole("button", { name: adminCopy.confirmRole }));
  await screen.findByText(adminCopy.roleConflict);
  expect(getQueryClient().getQueryData(queryKeys.reportsMine)).toEqual([
    "old private cache",
  ]);
  fireEvent.click(screen.getByRole("button", { name: adminCopy.confirmRole }));
  expect(await screen.findByText(adminCopy.roleChanged)).toBeDefined();
  expect(fetcher).toHaveBeenCalledTimes(2);
  expect(fetcher).toHaveBeenLastCalledWith(
    "/api/proxy/admin/users/" + changed.body.id + "/role",
    expect.objectContaining({
      method: "POST",
      body: JSON.stringify({ role: changed.body.role }),
    }),
  );
  expect(getQueryClient().getQueryData(queryKeys.reportsMine)).toBeUndefined();
  expect(onChanged).toHaveBeenCalledOnce();
  expect(refresh).toHaveBeenCalledOnce();
});

it("loads cursor pages and keeps actor filters out of all cached query keys", async () => {
  const entry = audit.body.items[0]!;
  const next = { ...entry, id: "24", actor_id: "27" };
  const fetcher = vi.fn(async (path: string) => {
    const params = new URL(path, "https://example.test").searchParams;
    if (params.has("actor_id")) {
      expect(params.get("actor_id")).toBe("27");
      expect(params.get("action")).toBe("update");
      expect(params.get("target_type")).toBe("reports");
      return Response.json({ items: [next], next_cursor: null });
    }
    return Response.json(
      params.has("cursor")
        ? { items: [next], next_cursor: null }
        : { items: [entry], next_cursor: "fixture-page-2" },
    );
  });
  vi.stubGlobal("fetch", fetcher);
  render(
    <QueryProvider>
      <AdminAudit />
    </QueryProvider>,
  );
  const table = await screen.findByRole("table", {
    name: adminCopy.auditCaption,
  });
  expect(
    within(table).getByRole("rowheader", { name: entry.id }),
  ).toBeDefined();
  fireEvent.click(screen.getByRole("button", { name: copy.more }));
  await within(table).findByRole("rowheader", { name: next.id });
  expect(fetcher).toHaveBeenCalledWith(
    "/api/proxy/admin/audit?cursor=fixture-page-2",
    expect.anything(),
  );
  fireEvent.change(screen.getByLabelText(adminCopy.action), {
    target: { value: "update" },
  });
  fireEvent.change(screen.getByLabelText(adminCopy.targetType), {
    target: { value: "reports" },
  });
  fireEvent.change(screen.getByLabelText(adminCopy.actor), {
    target: { value: "27" },
  });
  fireEvent.click(screen.getByRole("button", { name: adminCopy.apply }));
  await waitFor(() =>
    expect(screen.queryByRole("rowheader", { name: entry.id })).toBeNull(),
  );
  await screen.findByRole("rowheader", { name: next.id });
  expect(fetcher).toHaveBeenCalledWith(
    "/api/proxy/admin/audit?action=update&target_type=reports&actor_id=27",
    expect.anything(),
  );
  expect(
    getQueryClient()
      .getQueryCache()
      .getAll()
      .every((item) => !JSON.stringify(item.queryKey).includes('"27"')),
  ).toBe(true);
  fireEvent.click(screen.getByRole("button", { name: adminCopy.clear }));
  await screen.findByRole("rowheader", { name: entry.id });
});

it("displays an empty audit list and loses it when the session ends", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => Response.json({ items: [], next_cursor: null })),
  );
  render(
    <QueryProvider>
      <AdminAudit />
    </QueryProvider>,
  );
  expect(await screen.findByText(adminCopy.noAudit)).toBeDefined();
  window.dispatchEvent(new Event("ona-session-ended"));
  await screen.findByRole("link", { name: "Log in" });
  expect(screen.queryByText(adminCopy.noAudit)).toBeNull();
});
