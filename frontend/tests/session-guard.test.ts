import { NextRequest } from "next/server";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { POST } from "@/app/api/proxy/[...path]/route";
import { knownReturnPath, returnPath } from "@/lib/auth/routes";
import { refreshSession } from "@/lib/auth/session";
import { proxy } from "@/proxy";

vi.mock("server-only", () => ({}));

const site = "http://localhost:3446";
const api = "http://localhost:53446";
const user = { id: "21", role: "reporter", phone_verified: true };
const expired = {
  error: {
    code: "auth_invalid",
    message: "Log in",
    request_id: "synthetic-401",
  },
};
const tokenInvalid = {
  error: {
    code: "token_invalid",
    message: "Session ended",
    request_id: "synthetic-401",
  },
};

function token(expiresIn: number) {
  const claims = Buffer.from(
    JSON.stringify({ exp: Math.floor(Date.now() / 1000) + expiresIn }),
  ).toString("base64url");
  return "synthetic." + claims + ".fixture";
}

function report() {
  return new NextRequest(site + "/api/proxy/reports", {
    method: "POST",
    headers: {
      Origin: site,
      "Content-Type": "application/json",
      Cookie: "ona_at=old-access; ona_rt=old-refresh",
    },
    body: JSON.stringify({ channel: "sms" }),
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

it("redirects an anonymous account request and accepts only known role-appropriate destinations", async () => {
  const backend = vi.spyOn(globalThis, "fetch");
  const response = await proxy(
    new NextRequest(site + "/account?unused=synthetic", {
      headers: { "x-ona-role": "admin", "x-ona-user-id": "1" },
    }),
  );
  expect(response.headers.get("Location")).toBe(
    site + "/login?returnTo=%2Faccount",
  );
  expect(response.headers.get("Content-Security-Policy")).toContain(
    "frame-ancestors 'none'",
  );
  expect(backend).not.toHaveBeenCalled();
  expect(returnPath("/mod", "reporter")).toBeUndefined();
  expect(returnPath("//example.test", "admin")).toBeUndefined();
  expect(returnPath("/account?private=synthetic", "reporter")).toBeUndefined();
  expect(returnPath("/account", "reporter")).toBe("/account");
  expect(knownReturnPath("/appeal")).toBe(true);
  expect(knownReturnPath("/appeal?phone=synthetic")).toBe(false);
  expect(returnPath("/appeal", "reporter")).toBe("/appeal");
  expect(returnPath("/appeal", "merchant")).toBe("/appeal");
  expect(returnPath("/appeal", "moderator")).toBeUndefined();
});

it("bases navigation and the moderator guard on the backend's live role", async () => {
  const backend = vi
    .spyOn(globalThis, "fetch")
    .mockImplementation(async () => Response.json(user));
  const spoofed = {
    Cookie: "ona_at=old-access",
    "x-ona-role": "admin",
    "x-ona-user-id": "1",
  };
  const denied = await proxy(
    new NextRequest(site + "/mod", { headers: spoofed }),
  );
  expect(denied.headers.get("Location")).toBe(site + "/");
  const allowed = await proxy(
    new NextRequest(site + "/account", { headers: spoofed }),
  );
  expect(allowed.headers.get("x-middleware-request-x-ona-role")).toBe(
    "reporter",
  );
  expect(allowed.headers.get("x-middleware-request-x-ona-user-id")).toBe("21");
  expect(backend).toHaveBeenCalledTimes(2);
});

it("refreshes once after confirmed pre-dispatch rejection and replays the exact request body", async () => {
  const session = {
    user,
    access_token: token(900),
    refresh_token: token(1_209_600),
    token_type: "bearer",
  };
  const calls: { url: string; access: string | null; body: string }[] = [];
  vi.spyOn(globalThis, "fetch").mockImplementation(async (url, init) => {
    calls.push({
      url: String(url),
      access: new Headers(init?.headers).get("Authorization"),
      body: await new Response(init?.body).text(),
    });
    if (calls.length === 1) return Response.json(expired, { status: 401 });
    if (calls.length === 2) return Response.json(session);
    return Response.json({ id: "24" }, { status: 201 });
  });
  const response = await POST(report());
  expect(response.status).toBe(201);
  expect(await response.json()).toEqual({ id: "24" });
  expect(calls).toEqual([
    {
      url: api + "/api/v1/reports",
      access: "Bearer old-access",
      body: '{"channel":"sms"}',
    },
    {
      url: api + "/api/v1/auth/refresh",
      access: null,
      body: '{"refresh_token":"old-refresh"}',
    },
    {
      url: api + "/api/v1/reports",
      access: "Bearer " + session.access_token,
      body: '{"channel":"sms"}',
    },
  ]);
  expect(response.headers.getSetCookie()).toEqual([
    expect.stringMatching(/^ona_at=.*HttpOnly/i),
    expect.stringMatching(/^ona_rt=.*HttpOnly/i),
  ]);
});

it("clears both cookies and does not replay when the backend rejects refresh", async () => {
  const backend = vi
    .spyOn(globalThis, "fetch")
    .mockResolvedValueOnce(Response.json(expired, { status: 401 }))
    .mockResolvedValueOnce(Response.json(tokenInvalid, { status: 401 }));
  const response = await POST(report());
  expect(response.status).toBe(401);
  expect(response.headers.get("X-Ona-Session")).toBe("ended");
  expect(response.headers.getSetCookie()).toEqual([
    expect.stringMatching(/^ona_at=.*Max-Age=0/),
    expect.stringMatching(/^ona_rt=.*Max-Age=0/),
  ]);
  expect(backend).toHaveBeenCalledTimes(2);
});

it.each(["network failure", "unexpected 401"])(
  "does not replay on %s",
  async (failure) => {
    const backend = vi.spyOn(globalThis, "fetch");
    if (failure === "network failure")
      backend.mockRejectedValueOnce(new Error("Unavailable"));
    else
      backend.mockResolvedValueOnce(
        Response.json({ message: "Unexpected" }, { status: 401 }),
      );
    const response = await POST(report());
    expect(response.status).toBe(failure === "network failure" ? 503 : 401);
    expect(backend).toHaveBeenCalledTimes(1);
  },
);

it("refreshes a protected page when the expired access cookie is already gone", async () => {
  const next = {
    user,
    access_token: token(900),
    refresh_token: token(1_209_600),
    token_type: "bearer",
  };
  const backend = vi
    .spyOn(globalThis, "fetch")
    .mockResolvedValueOnce(Response.json(next));
  const response = await proxy(
    new NextRequest(site + "/account", {
      headers: { Cookie: "ona_rt=old-refresh" },
    }),
  );
  expect(response.headers.get("Location")).toBeNull();
  expect(response.headers.get("x-middleware-request-x-ona-role")).toBe(
    "reporter",
  );
  expect(response.headers.getSetCookie()).toHaveLength(2);
  expect(backend).toHaveBeenCalledExactlyOnceWith(
    new URL(api + "/api/v1/auth/refresh"),
    expect.anything(),
  );
});

it("shares a single backend rotation between overlapping requests", async () => {
  const next = {
    user,
    access_token: token(900),
    refresh_token: token(1_209_600),
    token_type: "bearer",
  };
  let deliver!: (response: Response) => void;
  const backend = vi.spyOn(globalThis, "fetch").mockImplementation(
    () =>
      new Promise<Response>((resolve) => {
        deliver = resolve;
      }),
  );
  const context = {
    requestId: "fixture",
    incoming: new Headers(),
    signal: new AbortController().signal,
  };
  const first = refreshSession("synthetic-overlap", context);
  const second = refreshSession("synthetic-overlap", context);
  expect(backend).toHaveBeenCalledTimes(1);
  deliver(Response.json(next));
  expect(await first).toEqual(await second);
});
