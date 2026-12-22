// @vitest-environment jsdom
import { afterEach, expect, it, vi } from "vitest";
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import Kit from "@/app/%5Fkit/page";
import { copy, kit } from "@/lib/copy";
import publicCopy from "../../shared/public-copy.json";

afterEach(() => {
  cleanup();
  vi.unstubAllEnvs();
});

it.each(["test", "demo", "prod", "development", "", undefined])(
  "denies the kit in %s",
  (mode) => {
    vi.stubEnv("APP_ENV", mode);
    expect(Kit).toThrow("NEXT_HTTP_ERROR_FALLBACK;404");
  },
);

function preview() {
  vi.stubEnv("APP_ENV", "dev");
  render(<Kit />);
  return userEvent.setup();
}

it("shows the pinned notices and hides decorative icons from screen readers", () => {
  preview();
  expect(screen.getByRole("heading", { level: 1 }).textContent).toBe(kit.title);
  expect(
    screen.getByText(publicCopy.generic_error, { exact: false }),
  ).toBeDefined();
  expect(screen.getByText(publicCopy.cold_start)).toBeDefined();
  expect(document.querySelectorAll("li svg[aria-hidden=true]")).toHaveLength(8);
});

it("focuses invalid submissions and keeps hints associated while correcting a field", async () => {
  const user = preview();
  await user.click(screen.getByRole("button", { name: kit.check }));
  await waitFor(() =>
    expect(document.activeElement).toBe(
      screen.getByText(kit.invalid).closest('[role="alert"]'),
    ),
  );
  const detail = screen.getByLabelText(kit.detail);
  expect(detail.getAttribute("aria-describedby")).toBe(
    "detail-hint detail-error",
  );
  expect(screen.getAllByText(kit.required)).toHaveLength(3);
  await user.type(detail, "Payment request");
  expect(detail.getAttribute("aria-describedby")).toBe("detail-hint");
  await user.selectOptions(screen.getByLabelText(kit.channel), kit.mobile);
  await user.type(screen.getByLabelText(kit.subject), "Transfer");
  await user.click(screen.getByRole("button", { name: kit.check }));
  await waitFor(() =>
    expect(document.activeElement).toBe(
      screen.getByText(kit.valid).closest('[role="status"]'),
    ),
  );
  expect(screen.queryByText(kit.required)).toBeNull();
});

it("ends the list on demand and prevents input in disabled and pending states", async () => {
  const user = preview();
  await user.click(screen.getByRole("button", { name: copy.more }));
  expect(screen.getByText(copy.end)).toBeDefined();
  const mode = screen.getByLabelText(kit.state);
  await user.selectOptions(mode, "invalid");
  expect(screen.getAllByText(kit.required)).toHaveLength(3);
  await user.selectOptions(mode, "disabled");
  expect(screen.getByText(kit.empty)).toBeDefined();
  expect(screen.getByLabelText(kit.detail).matches(":disabled")).toBe(true);
  await user.selectOptions(mode, "pending");
  expect(
    screen
      .getAllByRole("button")
      .every((button) => button.matches(":disabled")),
  ).toBe(true);
  expect(screen.getByLabelText(kit.subject).matches(":disabled")).toBe(true);
});

it("validates only the field that lost focus before the first submission", async () => {
  const user = preview();
  const subject = screen.getByLabelText(kit.subject);
  await user.click(subject);
  await user.tab();
  expect(subject.getAttribute("aria-invalid")).toBe("true");
  expect(screen.getAllByText(kit.required)).toHaveLength(1);
  await user.type(subject, "Mobile money");
  expect(subject.getAttribute("aria-invalid")).toBe("false");
  const detail = screen.getByLabelText(kit.detail);
  expect(detail.getAttribute("aria-invalid")).toBe("true");
  await user.type(detail, "Synthetic message");
  expect(screen.queryByText(kit.required)).toBeNull();
});
