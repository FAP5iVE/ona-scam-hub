// @vitest-environment jsdom
import { render, screen } from "@testing-library/react";
import { renderToStaticMarkup } from "react-dom/server";
import { afterEach, expect, it, vi } from "vitest";
import Home from "@/app/(public)/page";
import RootLayout from "@/app/layout";
import { QueryProvider } from "@/lib/query/provider";
import publicCopy from "../../shared/public-copy.json";

vi.mock("next/headers", () => ({ headers: async () => new Headers() }));
vi.mock("next/navigation", () => ({
  useRouter: () => ({}),
  usePathname: () => "/",
}));

afterEach(() => {
  vi.unstubAllEnvs();
});

it("shows the pinned caution without a lookup status", () => {
  render(
    <QueryProvider>
      <Home />
    </QueryProvider>,
  );
  expect(screen.getByText(publicCopy.caution)).toBeDefined();
  expect(screen.queryByRole("status")).toBeNull();
});

it.each(["demo", "test"])("applies the notice policy in %s", async (mode) => {
  vi.stubEnv("APP_ENV", mode);
  const page = renderToStaticMarkup(await RootLayout({ children: <Home /> }));
  expect(page.includes(publicCopy.demo_notice)).toBe(mode === "demo");
});
