// @vitest-environment jsdom
import { fireEvent, render, screen } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import RouteError from "@/app/error";
import { copy, pages } from "@/lib/copy";

it("shows safe copy and offers retry after a route throws", () => {
  const reset = vi.fn();
  const routeFailure = { error: new Error("Private adapter failure"), reset };
  render(<RouteError {...routeFailure} />);
  expect(screen.getByRole("alert").textContent).toBe(copy.error);
  expect(screen.queryByText("Private adapter failure")).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: pages.retry }));
  expect(reset).toHaveBeenCalledOnce();
});
