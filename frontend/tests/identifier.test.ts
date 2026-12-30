import { expect, it } from "vitest";
import { NormalizedIdentifier } from "@/lib/schemas/identifier";
import cases from "../../shared/normalization-cases.json";

it.each(cases)(
  "matches shared $type case %#",
  ({ type, input, expected, error }) => {
    const parsed = NormalizedIdentifier.safeParse({ type, value: input });
    if (error) {
      expect(parsed.error?.issues[0]?.message).toBe(error);
    } else {
      const canonical = { type, value: expected };
      expect(parsed.data).toStrictEqual(canonical);
      expect(NormalizedIdentifier.parse(canonical)).toStrictEqual(canonical);
    }
  },
);

it.each([
  ["email", "a".repeat(65) + "@example.test"],
  ["email", "a@example.test.."],
  ["phone", "+265 ()000000014"],
  ["phone", "+265 000000014\n"],
  ["social", "whatsapp:0000000001"],
  ["social", "x:K"],
  ["website", "K.example.test"],
  ["website", "example.test:0"],
  ["website", "example.test/path"],
  ["website", "example.test:1:2"],
  ["website", "https://example.test\\other"],
])("rejects invalid %s boundary case %#", (type, value) => {
  expect(NormalizedIdentifier.safeParse({ type, value }).success).toBe(false);
});

it("counts Unicode code points before dropping the path", () => {
  const type = "website";
  const value = "https://example.test/" + "🌐".repeat(491);
  expect(NormalizedIdentifier.parse({ type, value })).toEqual({
    type,
    value: "example.test",
  });
  expect(
    NormalizedIdentifier.safeParse({ type, value: value + "a" }).success,
  ).toBe(false);
});
