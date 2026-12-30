import { expect, test } from "@playwright/test";

const shared = {
  "x-content-type-options": "nosniff",
  "referrer-policy": "no-referrer",
  "permissions-policy":
    "camera=(), geolocation=(), microphone=(), payment=(), usb=()",
  "x-frame-options": "DENY",
};

test("document pages emit a fresh nonce and apply it to framework scripts", async ({
  page,
}) => {
  const nonces = new Set<string>();
  const violations: string[] = [];
  page.on("console", (event) => {
    if (
      event.type() === "error" &&
      /content security policy/i.test(event.text())
    )
      violations.push(event.text());
  });

  for (const [path, status] of [
    ["/", 200],
    ["/login", 200],
    ["/account", 200],
    ["/merchant/dashboard", 200],
    ["/mod", 200],
    ["/admin", 200],
    ["/unknown-page-for-header-check", 404],
    ["/", 200],
  ] as const) {
    const response = await page.goto(path);
    expect(response?.status()).toBe(status);
    const headers = await response!.allHeaders();
    expect(headers).toMatchObject(shared);
    expect(headers["strict-transport-security"]).toBeUndefined();
    const policy = headers["content-security-policy"]!;
    expect(policy).toContain("frame-ancestors 'none'");
    expect(policy).not.toMatch(/unsafe-(inline|eval)/);
    const nonce = /'nonce-([^']+)'/.exec(policy)?.[1];
    expect(nonce).toBeTruthy();
    expect(nonces.has(nonce!)).toBe(false);
    nonces.add(nonce!);
    const scripts = await page.locator("script").evaluateAll((nodes) =>
      nodes.map((node) => ({
        nonce: (node as HTMLScriptElement).nonce,
        external: node.hasAttribute("src"),
      })),
    );
    expect(scripts.some(({ external }) => !external)).toBe(true);
    expect(scripts.every((script) => script.nonce === nonce)).toBe(true);
  }
  expect(violations).toEqual([]);
});

test("the BFF applies the defensive headers to JSON success and refusal", async ({
  request,
}) => {
  for (const [path, status] of [
    ["/api/proxy/health", 200],
    ["/api/proxy/not-on-the-allowlist", 404],
  ] as const) {
    const response = await request.get(path);
    expect(response.status()).toBe(status);
    const headers = response.headers();
    expect(headers).toMatchObject(shared);
    expect(headers["content-security-policy"]).toContain("default-src 'none'");
    expect(headers["strict-transport-security"]).toBeUndefined();
  }
});
