import { expect, it } from "vitest";
import { demoNotice } from "@/lib/copy";
import publicCopy from "../../shared/public-copy.json";

it("uses the pinned notice for the synthetic demo", () => {
  expect(demoNotice("demo")).toBe(publicCopy.demo_notice);
});

it.each(["test", "dev", "prod", undefined])(
  "omits the demo notice in %s",
  (mode) => {
    expect(demoNotice(mode)).toBeNull();
  },
);
