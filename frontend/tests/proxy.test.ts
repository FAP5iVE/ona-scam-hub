import { once } from "node:events";
import { readFileSync } from "node:fs";
import { NextRequest, NextResponse } from "next/server";
import {
  afterAll,
  afterEach,
  beforeAll,
  beforeEach,
  expect,
  it,
  vi,
} from "vitest";
import { z } from "zod";
import { createMockApi } from "../../tools/mock-api/server";
import { GET, POST } from "@/app/api/proxy/[...path]/route";
import { apiRequest } from "@/lib/api/client";
import { approvedRoute } from "@/lib/api/routes";
import { setSessionCookies, clearSessionCookies } from "@/lib/auth/cookies";
import { Health } from "@/lib/schemas/common";
import lookup from "../../contracts/fixtures/lookup/success.json";
import rateLimited from "../../contracts/fixtures/lookup/rate_limited.json";

vi.mock("server-only", () => ({}));

const site = "https://demo.example.test";
const mock = createMockApi();
let origin: string;
beforeAll(async () => {
  mock.listen(0, "127.0.0.1");
  await once(mock, "listening");
  const address = mock.address();
  if (!address || typeof address === "string")
    throw new Error("Expected TCP listener");
  origin = "http://127.0.0.1:" + address.port;
});
afterAll(async () => {
  mock.close();
  await once(mock, "close");
});
beforeEach(() => {
  vi.stubEnv("API_BASE_URL", origin);
  vi.stubEnv("NEXT_PUBLIC_SITE_URL", site);
  vi.stubEnv("APP_ENV", "test");
  vi.stubEnv("VERCEL", undefined);
});
afterEach(() => {
  vi.unstubAllEnvs();
  vi.restoreAllMocks();
});

function request(
  path: string,
  method = "GET",
  headers: Record<string, string> = {},
) {
  return new NextRequest(site + "/api/proxy" + path, {
    method,
    headers: { Origin: site, "X-Request-ID": "check-lookup", ...headers },
  });
}

it("keeps the proxy in sync with enabled non-session operations", () => {
  const contract: {
    paths: Record<string, Record<string, { operationId: string }>>;
  } = JSON.parse(readFileSync("../contracts/openapi.v1.yaml", "utf8"));
  const excluded = new Set([
    "login",
    "register",
    "refresh",
    "logout",
    "readEvidence",
  ]);
  for (const [path, verbs] of Object.entries(contract.paths)) {
    for (const [verb, { operationId }] of Object.entries(verbs)) {
      const route = path.replace("{id}", "12").replace("{slug}", "demo-shop");
      expect(
        approvedRoute(verb.toUpperCase(), route, new URLSearchParams()),
        operationId,
      ).toBe(!excluded.has(operationId));
    }
  }
});

it.each([
  "/unknown",
  "/lookup",
  "/health?token=bad",
  "/tags?kind=scam&kind=review",
  "/mod/evidence/11",
  "/merchants/invalid--slug",
  "/merchants/%2Fhealth",
])("rejects GET %s before calling the API", async (path) => {
  const upstream = vi.spyOn(globalThis, "fetch");
  expect((await GET(request(path))).status).toBe(404);
  expect(upstream).not.toHaveBeenCalled();
});

it("refuses missing and foreign origins, including lookalike domains", async () => {
  const upstream = vi.spyOn(globalThis, "fetch");
  for (const value of [null, site + ".invalid", "null"]) {
    const incoming = request("/lookup", "POST");
    if (value) incoming.headers.set("Origin", value);
    else incoming.headers.delete("Origin");
    expect((await POST(incoming)).status).toBe(403);
  }
  expect(upstream).not.toHaveBeenCalled();
});

it("round trips public JSON and the request ID through the loopback mock", async () => {
  const body = JSON.stringify({ type: "website", value: "example.test" });
  const incoming = new NextRequest(site + "/api/proxy/lookup", {
    method: "POST",
    headers: {
      Origin: site,
      "Content-Type": "application/json",
      "X-Request-ID": "public-lookup",
    },
    body,
  });
  const response = await POST(incoming);
  expect(response.status).toBe(lookup.status);
  expect(response.headers.get("X-Request-ID")).toBe("public-lookup");
  expect(response.headers.get("Cache-Control")).toBe("no-store");
  expect(await response.json()).toEqual(lookup.body);
});

it("returns a matching error envelope and Retry-After through the BFF and browser client", async () => {
  const response = await POST(
    request("/lookup", "POST", { "X-Mock-Case": "rate_limited" }),
  );
  expect(response.status).toBe(rateLimited.status);
  expect(response.headers.get("Retry-After")).toBe(
    rateLimited.headers["Retry-After"],
  );
  expect(response.headers.get("X-Request-ID")).toBe("check-lookup");
  const browser = vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(response);
  await expect(
    apiRequest("/lookup", Health, { method: "POST" }),
  ).rejects.toMatchObject({
    code: "rate_limited",
    status: 429,
    retryAfterSeconds: 30,
    requestId: "check-lookup",
  });
  expect(browser).toHaveBeenCalledWith(
    "/api/proxy/lookup",
    expect.objectContaining({ method: "POST" }),
  );
});

it("keeps empty responses empty and rejects unknown case names", async () => {
  const empty = new NextRequest(site + "/api/proxy/reports/42/retract", {
    method: "POST",
    headers: { Origin: site, "Content-Length": "0" },
    body: new Uint8Array(),
  });
  const response = await POST(empty);
  expect(response.status).toBe(204);
  expect(response.body).toBeNull();
  const unknown = await GET(
    request("/health", "GET", { "X-Mock-Case": "../success" }),
  );
  expect(unknown.status).toBe(404);
  vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(response);
  await expect(
    apiRequest("/reports/42/retract", z.undefined(), { method: "POST" }),
  ).resolves.toBeUndefined();
});

it("rejects invalid browser responses without exposing the payload", async () => {
  const browser = vi
    .spyOn(globalThis, "fetch")
    .mockResolvedValueOnce(Response.json({ status: "ok", extra: "private" }))
    .mockResolvedValueOnce(new Response("private", { status: 503 }))
    .mockResolvedValueOnce(Response.json({ status: "ok" }));
  await expect(apiRequest("//example.test", Health)).rejects.toThrow(
    "Invalid API request",
  );
  expect(browser).not.toHaveBeenCalled();
  await expect(apiRequest("/health", Health)).rejects.toThrow(
    "Unexpected API response",
  );
  await expect(apiRequest("/health", Health)).rejects.toThrow(
    "Unexpected API response",
  );
  await expect(apiRequest("/health", Health)).resolves.toEqual({
    status: "ok",
  });
});

it.each([
  [undefined, "192.0.2.1", false],
  ["1", "192.0.2.1, 192.0.2.2", false],
  ["1", "192.0.2.1", true],
] as const)(
  "trusts only one platform address on Vercel (%s, %s)",
  async (vercel, address, trusted) => {
    vi.stubEnv("VERCEL", vercel);
    vi.stubEnv("APP_ENV", "demo");
    vi.stubEnv("PROXY_SHARED_SECRET", "synthetic-proxy");
    const upstream = vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      Response.json(
        { status: "ok" },
        {
          headers: {
            "Set-Cookie": "bad=1",
            "X-Proxy-Auth": "private",
            Authorization: "private",
          },
        },
      ),
    );
    const response = await GET(
      request("/auth/me", "GET", {
        "X-Vercel-Forwarded-For": address,
        "X-Forwarded-For": "192.0.2.55",
        "X-Proxy-Auth": "forged",
        "X-Mock-Case": "auth_invalid",
        "X-Request-ID": "invalid id",
        Authorization: "Bearer forged",
        Cookie: "ona_at=fixture; ona_rt=refresh",
      }),
    );
    expect(response.status).toBe(200);
    const headers = new Headers(upstream.mock.calls[0]?.[1]?.headers);
    expect(headers.get("X-Forwarded-For")).toBe(trusted ? address : null);
    expect(headers.get("X-Proxy-Auth")).toBe(
      trusted ? "synthetic-proxy" : null,
    );
    expect(headers.get("Authorization")).toBe("Bearer fixture");
    expect(headers.get("X-Request-ID")).not.toBe("invalid id");
    expect(headers.has("Cookie")).toBe(false);
    expect(headers.has("X-Mock-Case")).toBe(false);
    for (const name of ["Set-Cookie", "Authorization", "X-Proxy-Auth"])
      expect(response.headers.has(name)).toBe(false);
  },
);

it("fails closed when proxy authentication is absent", async () => {
  vi.stubEnv("VERCEL", "1");
  vi.stubEnv("PROXY_SHARED_SECRET", undefined);
  const upstream = vi.spyOn(globalThis, "fetch");
  const response = await GET(
    request("/health", "GET", { "X-Vercel-Forwarded-For": "192.0.2.1" }),
  );
  expect(response.status).toBe(503);
  expect(upstream).not.toHaveBeenCalled();
});

it("caps host-only cookies, honors shorter upstream lifetimes and clears both", () => {
  vi.stubEnv("APP_ENV", "demo");
  vi.stubEnv("ACCESS_TOKEN_TTL_MINUTES", "15");
  vi.stubEnv("REFRESH_TOKEN_TTL_DAYS", "14");
  const jar = new NextResponse().cookies;
  const tokens = {
    access_token: "fixture",
    refresh_token: "fixture-refresh",
    accessSeconds: 1200,
    refreshSeconds: 3600,
  };
  setSessionCookies(jar, tokens);
  const flags = { httpOnly: true, sameSite: "lax", path: "/", secure: true };
  expect(jar.get("ona_at")).toMatchObject({ ...flags, maxAge: 900 });
  expect(jar.get("ona_rt")).toMatchObject({ ...flags, maxAge: 3600 });
  expect(jar.toString()).not.toMatch(/domain=/i);
  clearSessionCookies(jar);
  for (const cookie of jar.getAll())
    expect(cookie).toMatchObject({ ...flags, maxAge: 0, value: "" });
  expect(() =>
    setSessionCookies(jar, { ...tokens, refreshSeconds: -1 }),
  ).toThrow("Invalid session lifetime");
});
