import { expect, it, vi } from "vitest";
import { GET } from "@/app/api/health/route";
import { fetchApi } from "@/lib/api/server";

vi.mock("server-only", () => ({}));
vi.mock("@/lib/api/server", () => ({
  fetchApi: vi.fn(),
  requestId: () => "fixture-health",
}));

const request = new Request("https://example.test/api/health");

it("returns current health and migration through the BFF", async () => {
  const state = { status: "ok", database: "up", migration_version: 14 };
  vi.mocked(fetchApi).mockResolvedValueOnce(Response.json(state));
  const response = await GET(request);
  expect(response.status).toBe(200);
  expect(response.headers.get("Cache-Control")).toBe("no-store");
  expect(await response.json()).toEqual(state);
});

it.each([
  { status: "ok" },
  { status: "ok", database: "down", migration_version: null },
  {
    status: "ok",
    database: "up",
    migration_version: 14,
    connection: "private",
  },
])(
  "returns unavailable for incomplete, down, or overfull health",
  async (state) => {
    vi.mocked(fetchApi).mockResolvedValueOnce(Response.json(state));
    const response = await GET(request);
    expect(response.status).toBe(503);
    expect(await response.text()).not.toContain("private");
  },
);

it("returns a safe unavailable response after an upstream failure", async () => {
  vi.mocked(fetchApi).mockRejectedValueOnce(new Error("private detail"));
  const response = await GET(request);
  expect(response.status).toBe(503);
  expect(await response.json()).toEqual({ status: "unavailable" });
});
