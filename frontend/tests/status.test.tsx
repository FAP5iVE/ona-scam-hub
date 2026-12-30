// @vitest-environment jsdom
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, it } from "vitest";
import { CarrierBadge } from "@/components/status/CarrierBadge";
import { MaskedValue } from "@/components/status/MaskedValue";
import { StatusBanner } from "@/components/status/StatusBanner";
import { copy, publicCopy } from "@/lib/copy";
import { LookupResponse } from "@/lib/schemas/identifier";
import highRisk from "../../contracts/fixtures/lookup/high_risk.json";
import pending from "../../contracts/fixtures/lookup/pending_review.json";
import appeal from "../../contracts/fixtures/lookup/under_appeal.json";
import unknown from "../../contracts/fixtures/lookup/unknown.json";
import pinned from "../../shared/public-copy.json";

afterEach(cleanup);

it("keeps every pinned string in the copy module", () => {
  expect(publicCopy).toEqual(pinned);
});

it.each([
  [unknown.body, "unknown"],
  [pending.body, "review"],
  [appeal.body, "appeal"],
  [highRisk.body, "risk"],
] as const)(
  "announces $0.status once with text, colour and icon",
  (body, tone) => {
    const lookup = LookupResponse.parse(body);
    render(<StatusBanner lookup={lookup} />);
    const message = screen.getByRole("status");
    expect(message.textContent).toBe(pinned[lookup.status]);
    expect(message.querySelector('svg[aria-hidden="true"]')).not.toBeNull();
    expect(message.parentElement?.classList.contains(`text-${tone}`)).toBe(
      true,
    );
    expect(screen.getByText(pinned.caution)).toBeDefined();
    expect(
      screen.getByRole("link", { name: copy.howItWorks }).getAttribute("href"),
    ).toBe("/how-it-works");
  },
);

it.each([unknown.body, pending.body, appeal.body])(
  "removes all high-risk details when the response changes to $status",
  (body) => {
    const { rerender } = render(
      <StatusBanner lookup={LookupResponse.parse(highRisk.body)} />,
    );
    expect(screen.getByRole("listitem").textContent).toBe("Payment request");
    expect(screen.getByText("20 Dec 2026").getAttribute("datetime")).toBe(
      highRisk.body.last_flagged_at,
    );
    expect(
      screen.getByRole("link", { name: copy.appeal }).getAttribute("href"),
    ).toBe("/appeal");
    rerender(<StatusBanner lookup={LookupResponse.parse(body)} />);
    expect(screen.queryByRole("list")).toBeNull();
    expect(document.querySelector("time")).toBeNull();
    expect(document.body.textContent).not.toMatch(/Payment request|\d/);
    expect(screen.queryByRole("link", { name: copy.appeal })).toBeNull();
  },
);

it("uses the API message and requires both permission and a local appeal path", () => {
  const lookup = LookupResponse.parse(highRisk.body);
  const { rerender } = render(
    <StatusBanner
      lookup={{ ...lookup, appeal_available: false, message: "API text" }}
    />,
  );
  expect(screen.getByRole("status").textContent).toBe("API text");
  expect(screen.queryByRole("link", { name: copy.appeal })).toBeNull();
  rerender(
    <StatusBanner
      lookup={{ ...lookup, links: { how_it_works: "/how-it-works" } }}
    />,
  );
  expect(screen.queryByRole("link", { name: copy.appeal })).toBeNull();
});

it("shows an API mask verbatim and rejects an unmasked address", () => {
  const { rerender } = render(<MaskedValue masked="***@example.test" />);
  expect(
    screen.getByText("***@example.test").classList.contains("font-mono"),
  ).toBe(true);
  rerender(<MaskedValue masked="fixture@example.test" />);
  expect(document.body.textContent).toBe("");
});

it("describes a carrier as a hint and omits it when unknown", () => {
  const { rerender } = render(<CarrierBadge carrier="TNM" />);
  expect(document.body.textContent).toBe(`${copy.possibleCarrier}: TNM`);
  rerender(<CarrierBadge carrier={null} />);
  expect(document.body.textContent).toBe("");
});
