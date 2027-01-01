// @vitest-environment jsdom
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import { ReportForm } from "@/components/report/ReportForm";
import { publicCopy, reportCopy } from "@/lib/copy";
import { getQueryClient, QueryProvider } from "@/lib/query/provider";
import { errorStatus } from "@/lib/schemas/common";
import tags from "../../contracts/fixtures/listTags/success.json";
import brands from "../../contracts/fixtures/listBrands/success.json";
import saved from "../../contracts/fixtures/createReport/success.json";

afterEach(() => {
  cleanup();
  getQueryClient().clear();
  vi.unstubAllGlobals();
});

async function show(
  reply: () => Promise<Response> = async () =>
    Response.json(saved.body, { status: 201 }),
) {
  const submit =
    vi.fn<(path: string, options?: RequestInit) => Promise<Response>>(reply);
  vi.stubGlobal(
    "fetch",
    vi.fn((path: string, options?: RequestInit) => {
      if (path.includes("/tags?"))
        return Promise.resolve(
          Response.json({
            items: tags.body.items.filter((tag) => tag.kind === "scam"),
          }),
        );
      if (path.endsWith("/brands"))
        return Promise.resolve(Response.json(brands.body));
      return submit(path, options);
    }),
  );
  render(
    <QueryProvider>
      <ReportForm />
    </QueryProvider>,
  );
  await screen.findByRole("button", { name: reportCopy.submit });
  return submit;
}

function fill({
  value = "+265000000019",
  type = "phone",
  checked = true,
  channel = "sms",
  description = "",
} = {}) {
  fireEvent.change(screen.getByLabelText(reportCopy.identifierType), {
    target: { value: type },
  });
  fireEvent.change(screen.getByLabelText(reportCopy.identifier), {
    target: { value },
  });
  if (checked) fireEvent.click(screen.getAllByRole("checkbox")[0]!);
  fireEvent.change(screen.getByLabelText(reportCopy.channel), {
    target: { value: channel },
  });
  fireEvent.change(screen.getByLabelText(reportCopy.description), {
    target: { value: description },
  });
}

it.each([
  [{ value: "" }, reportCopy.invalidIdentifier],
  [{ value: "123" }, reportCopy.invalidIdentifier],
  [{ value: "not-an-email", type: "email" }, reportCopy.invalidIdentifier],
  [{ value: "missing-platform", type: "social" }, reportCopy.invalidIdentifier],
  [
    { value: "file:///example.test", type: "website" },
    reportCopy.invalidIdentifier,
  ],
  [{ value: "x".repeat(513) }, reportCopy.invalidIdentifier],
  [{ value: "071" }, reportCopy.invalidIdentifier],
  [{ checked: false }, reportCopy.invalidTags],
  [{ channel: "" }, reportCopy.invalidChannel],
  [{ description: "🙂".repeat(1001) }, reportCopy.tooLong],
  [{ description: "x".repeat(5000) }, reportCopy.tooLong],
])("rejects invalid report inputs", async (options, message) => {
  const submit = await show();
  fill(options);
  fireEvent.click(screen.getByRole("button", { name: reportCopy.submit }));
  expect(screen.getByRole("alert").textContent).toContain(message);
  expect(submit).not.toHaveBeenCalled();
});

it.each(Object.keys(reportCopy.errors) as (keyof typeof reportCopy.errors)[])(
  "explains the %s outcome",
  async (code) => {
    await show(async () =>
      Response.json(
        {
          error: {
            code,
            message: "Synthetic outcome",
            request_id: "fixture-report",
          },
        },
        { status: errorStatus[code] },
      ),
    );
    fill();
    fireEvent.click(screen.getByRole("button", { name: reportCopy.submit }));
    expect((await screen.findByRole("alert")).textContent).toContain(
      reportCopy.errors[code],
    );
  },
);

it("supports keyboard tag selection and submits once without echoing the identifier", async () => {
  let finish!: (response: Response) => void;
  const submit = await show(
    () =>
      new Promise((resolve) => {
        finish = resolve;
      }),
  );
  fill({ checked: false });
  const user = userEvent.setup();
  screen.getByLabelText(reportCopy.identifier).focus();
  await user.tab();
  expect(document.activeElement).toBe(screen.getAllByRole("checkbox")[0]);
  await user.keyboard(" ");
  expect((screen.getAllByRole("checkbox")[0] as HTMLInputElement).checked).toBe(
    true,
  );
  const button = screen.getByRole("button", { name: reportCopy.submit });
  fireEvent.click(button);
  fireEvent.click(button);
  expect(submit).toHaveBeenCalledTimes(1);
  expect(submit.mock.calls[0]?.[0]).toBe("/api/proxy/reports");
  finish(Response.json(saved.body, { status: 201 }));
  await waitFor(() =>
    expect(screen.getByRole("status").textContent).toBe(
      publicCopy.report_success,
    ),
  );
  expect(screen.queryByText("+265000000019")).toBeNull();
});
