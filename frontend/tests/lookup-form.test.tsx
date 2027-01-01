// @vitest-environment jsdom
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import { LookupForm } from "@/components/lookup/LookupForm";
import { lookup } from "@/lib/copy";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

it("links the blur error and hint, preserving the input for correction", async () => {
  const user = userEvent.setup();
  const onCheck = vi.fn();
  render(<LookupForm onCheck={onCheck} />);
  const input = screen.getByRole("textbox", { name: lookup.phone.label });
  await user.type(input, "000");
  expect(screen.queryByText(lookup.phone.error)).toBeNull();
  await user.tab();
  expect(input.getAttribute("aria-invalid")).toBe("true");
  expect(input.getAttribute("aria-describedby")).toBe(
    [
      screen.getByText(lookup.phone.hint).id,
      screen.getByText(lookup.phone.error).id,
    ].join(" "),
  );
  expect(screen.getByDisplayValue("000")).toBe(input);
  await user.type(input, "0000015");
  expect(input.getAttribute("aria-invalid")).toBe("false");
  expect(screen.queryByText(lookup.phone.error)).toBeNull();
  expect(onCheck).not.toHaveBeenCalled();
});

it("focuses the summary after an invalid keyboard submission", async () => {
  const user = userEvent.setup();
  const onCheck = vi.fn();
  render(<LookupForm onCheck={onCheck} />);
  await user.type(screen.getByRole("textbox"), "bad{Enter}");
  await waitFor(() =>
    expect(document.activeElement).toBe(screen.getByRole("alert")),
  );
  expect(screen.getByDisplayValue("bad").getAttribute("aria-invalid")).toBe(
    "true",
  );
  expect(onCheck).not.toHaveBeenCalled();
});

it.each([
  ["phone", "0000 000 015", "+265000000015"],
  ["email", "  Visitor@Example.Test  ", "visitor@example.test"],
  ["social", "X:@Fixture", "x:fixture"],
  ["website", "https://Example.Test:8080/pay", "example.test"],
] as const)(
  "passes the canonical %s to the caller without sending a request",
  async (type, value, canonical) => {
    const user = userEvent.setup();
    const onCheck = vi.fn();
    const request = vi.fn();
    vi.stubGlobal("fetch", request);
    const { rerender } = render(<LookupForm onCheck={onCheck} />);
    await user.selectOptions(screen.getByLabelText(lookup.type), type);
    await user.type(
      screen.getByRole("textbox", { name: lookup[type].label }),
      value,
    );
    await user.click(screen.getByRole("button", { name: "Check" }));
    expect(onCheck).toHaveBeenCalledExactlyOnceWith({ type, value: canonical });
    expect(request).not.toHaveBeenCalled();
    expect(location.search).toBe("");
    rerender(<LookupForm onCheck={onCheck} pending />);
    expect(screen.getByRole("textbox").matches(":disabled")).toBe(true);
    const button = screen.getByRole("button");
    expect(button.matches(":disabled")).toBe(true);
    await user.click(button);
    expect(onCheck).toHaveBeenCalledTimes(1);
  },
);

it("keeps Check in place until pointer release before showing the error", async () => {
  const user = userEvent.setup();
  const onCheck = vi.fn();
  render(<LookupForm onCheck={onCheck} />);
  await user.type(screen.getByRole("textbox"), "bad");
  const button = screen.getByRole("button", { name: lookup.check });
  await user.pointer({ target: button, keys: "[MouseLeft>]" });
  expect(screen.queryByText(lookup.phone.error)).toBeNull();
  await user.pointer({ target: button, keys: "[/MouseLeft]" });
  expect(screen.getByText(lookup.phone.error)).toBeDefined();
  await waitFor(() =>
    expect(document.activeElement).toBe(screen.getByRole("alert")),
  );
  expect(onCheck).not.toHaveBeenCalled();
});
