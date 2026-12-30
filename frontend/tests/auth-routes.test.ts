import { once } from "node:events";
import { NextRequest } from "next/server";
import {
  afterAll,
  afterEach,
  beforeAll,
  beforeEach,
  expect,
  it,
  vi,
} from "vitest";
import { createMockApi } from "../../tools/mock-api/server";
import { POST as login } from "@/app/api/auth/login/route";
import { POST as logout } from "@/app/api/auth/logout/route";
import { POST as register } from "@/app/api/auth/register/route";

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
  const finished = once(mock, "close");
  mock.close();
  await finished;
});

beforeEach(() => {
  vi.stubEnv("API_BASE_URL", origin);
  vi.stubEnv("NEXT_PUBLIC_SITE_URL", site);
  vi.stubEnv("APP_ENV", "test");
});

afterEach(() => vi.unstubAllEnvs());

function request(headers: Record<string, string> = {}) {
  return new NextRequest(site + "/api/auth/login", {
    method: "POST",
    headers: { Origin: site, "Content-Type": "application/json", ...headers },
    body: JSON.stringify({
      phone: "+265000000019",
      password: "synthetic phrase",
    }),
  });
}

it.each([
  [login, 200, true],
  [register, 201, false],
] as const)(
  "keeps the upstream session credentials out of the JSON body",
  async (handler, status, verified) => {
    const response = await handler(request());
    expect(response.status).toBe(status);
    expect(response.headers.get("Cache-Control")).toBe("no-store");
    expect(await response.json()).toEqual({
      id: "21",
      role: "reporter",
      phone_verified: verified,
    });
    const cookies = response.headers.getSetCookie();
    expect(cookies).toHaveLength(2);
    expect(cookies[0]).toMatch(/^ona_at=/);
    expect(cookies[1]).toMatch(/^ona_rt=/);
    for (const cookie of cookies) {
      expect(cookie).toMatch(/HttpOnly/i);
      expect(cookie).toMatch(/SameSite=Lax/i);
      expect(cookie).toMatch(/Path=\//i);
      expect(cookie).not.toMatch(/Domain=/i);
    }
    expect(
      Number(cookies[0]?.match(/Max-Age=(\d+)/i)?.[1]),
    ).toBeLessThanOrEqual(900);
    expect(
      Number(cookies[1]?.match(/Max-Age=(\d+)/i)?.[1]),
    ).toBeLessThanOrEqual(1209600);
  },
);

it("rejects cross-origin exchange and never sets cookies on a failed login", async () => {
  expect(
    (await login(request({ Origin: "https://other.example.test" }))).status,
  ).toBe(403);
  const failed = await login(request({ "X-Mock-Case": "invalid_credentials" }));
  expect(failed.status).toBe(401);
  expect(failed.headers.getSetCookie()).toEqual([]);
});

it("clears the local session when logout cannot reach upstream", async () => {
  vi.stubEnv("API_BASE_URL", "not a valid origin");
  const response = await logout(
    request({ Cookie: "ona_rt=mock-only-refresh" }),
  );
  expect(response.status).toBe(204);
  expect(response.headers.getSetCookie()).toEqual([
    expect.stringMatching(/^ona_at=.*Max-Age=0/),
    expect.stringMatching(/^ona_rt=.*Max-Age=0/),
  ]);
});
