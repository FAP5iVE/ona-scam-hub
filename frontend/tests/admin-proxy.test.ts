import { NextRequest } from "next/server";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { GET, POST } from "@/app/api/proxy/[...path]/route";
import { proxy } from "@/proxy";
import analytics from "../../contracts/fixtures/analyticsSummary/success.json";
import changed from "../../contracts/fixtures/changeRole/success.json";

vi.mock("server-only", () => ({}));
const site = "http://localhost:3446";
const api = "http://localhost:53446";
const admin = { id: "25", role: "admin", phone_verified: true };
const denied = { ...admin, role: "moderator" };
const expired = {
  error: {
    code: "auth_invalid",
    message: "Sign in",
    request_id: "synthetic-expired",
  },
};

function token(seconds: number) {
  return (
    "synthetic." +
    Buffer.from(
      JSON.stringify({ exp: Math.floor(Date.now() / 1000) + seconds }),
    ).toString("base64url") +
    ".fixture"
  );
}

function request(path: string, cookie?: string, method = "GET") {
  return new NextRequest(site + "/api/proxy" + path, {
    method,
    headers: {
      Origin: site,
      "Content-Type": "application/json",
      ...(cookie ? { Cookie: cookie } : {}),
    },
    ...(method === "POST"
      ? { body: JSON.stringify({ role: "merchant" }) }
      : {}),
  });
}

beforeEach(() => {
  vi.stubEnv("API_BASE_URL", api);
  vi.stubEnv("NEXT_PUBLIC_SITE_URL", site);
  vi.stubEnv("APP_ENV", "test");
});
afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllEnvs();
});

it("rejects anonymous admin calls without forwarding and redirects a non-admin view", async () => {
  const backend = vi.spyOn(globalThis, "fetch");
  expect((await GET(request("/admin/audit"))).status).toBe(401);
  expect(backend).not.toHaveBeenCalled();
  backend.mockResolvedValueOnce(Response.json(denied));
  const page = await proxy(
    new NextRequest(site + "/admin", { headers: { Cookie: "ona_at=fixture" } }),
  );
  expect(page.headers.get("Location")).toBe(site + "/");
});

it.each(["reporter", "merchant", "moderator"])(
  "refuses %s before access to admin API",
  async (role) => {
    const backend = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(Response.json({ ...admin, role }));
    const response = await GET(
      request("/admin/analytics/summary", "ona_at=fixture"),
    );
    expect(response.status).toBe(403);
    expect(backend).toHaveBeenCalledTimes(1);
    expect(String(backend.mock.calls[0]?.[0])).toBe(api + "/api/v1/auth/me");
  },
);

it("gets the current admin role and forwards a confirmed write with the original method and body", async () => {
  const backend = vi
    .spyOn(globalThis, "fetch")
    .mockResolvedValueOnce(Response.json(admin))
    .mockImplementationOnce(async (path, options) => {
      expect(String(path)).toBe(api + "/api/v1/admin/users/21/role");
      expect(options?.method).toBe("POST");
      expect(await new Response(options?.body).json()).toEqual({
        role: "merchant",
      });
      return Response.json(changed.body);
    });
  const response = await POST(
    request("/admin/users/21/role", "ona_at=fixture", "POST"),
  );
  expect(response.status).toBe(200);
  expect(backend.mock.calls[0]?.[1]?.method).toBe("GET");
  expect(response.headers.get("Cache-Control")).toBe("no-store");
});

it("rotates once before dispatch and refuses a refreshed account that lost its admin role", async () => {
  const backend = vi
    .spyOn(globalThis, "fetch")
    .mockResolvedValueOnce(Response.json(expired, { status: 401 }))
    .mockResolvedValueOnce(
      Response.json({
        user: denied,
        token_type: "bearer",
        access_token: token(900),
        refresh_token: token(1209600),
      }),
    );
  const response = await POST(
    request("/admin/users/21/role", "ona_at=old; ona_rt=refresh", "POST"),
  );
  expect(response.status).toBe(403);
  expect(backend).toHaveBeenCalledTimes(2);
  expect(response.headers.getSetCookie()).toEqual([
    expect.stringMatching(/^ona_at=.*HttpOnly/i),
    expect.stringMatching(/^ona_rt=.*HttpOnly/i),
  ]);
});

it("lets a refreshed admin read totals once and does not rotate again on another 401", async () => {
  const session = {
    user: admin,
    token_type: "bearer",
    access_token: token(900),
    refresh_token: token(1209600),
  };
  const backend = vi
    .spyOn(globalThis, "fetch")
    .mockResolvedValueOnce(Response.json(session))
    .mockResolvedValueOnce(Response.json(analytics.body))
    .mockResolvedValueOnce(Response.json(session))
    .mockResolvedValueOnce(Response.json(expired, { status: 401 }));
  expect(
    (await GET(request("/admin/analytics/summary", "ona_rt=refresh"))).status,
  ).toBe(200);
  const refused = await GET(request("/admin/audit", "ona_rt=another-refresh"));
  expect(refused.status).toBe(401);
  expect(refused.headers.get("X-Ona-Session")).toBe("ended");
  expect(backend).toHaveBeenCalledTimes(4);
});

it("preserves a safe preflight rate-limit envelope without dispatching an admin operation", async () => {
  const limited = {
    error: {
      code: "rate_limited",
      message: "Wait",
      request_id: "synthetic-admin-budget",
    },
  };
  const backend = vi
    .spyOn(globalThis, "fetch")
    .mockResolvedValueOnce(
      Response.json(limited, { status: 429, headers: { "Retry-After": "20" } }),
    );
  const response = await GET(request("/admin/audit", "ona_at=fixture"));
  expect(response.status).toBe(429);
  expect(response.headers.get("Retry-After")).toBe("20");
  expect(await response.json()).toEqual(limited);
  expect(backend).toHaveBeenCalledTimes(1);
});
