import { NextRequest } from "next/server";
import { afterEach, expect, it, vi } from "vitest";
import { proxy } from "@/proxy";

vi.mock("server-only", () => ({}));

const origin = "https://frontend.example.test";

afterEach(() => vi.unstubAllEnvs());

it.each(["dev", "test", "demo", "prod", undefined])(
  "sets HSTS for hosted app mode only (%s)",
  async (mode) => {
    vi.stubEnv("APP_ENV", mode);
    const response = await proxy(new NextRequest(origin));
    expect(response.headers.get("Strict-Transport-Security")).toBe(
      mode === "demo" || mode === "prod" ? "max-age=31536000" : null,
    );
  },
);

it("gives a BFF response a restrictive policy without a rendering nonce", async () => {
  const response = await proxy(new NextRequest(origin + "/api/proxy/health"));
  const policy = response.headers.get("Content-Security-Policy");
  expect(policy).toContain("default-src 'none'");
  expect(policy).toContain("frame-ancestors 'none'");
  expect(policy).not.toContain("nonce-");
});
