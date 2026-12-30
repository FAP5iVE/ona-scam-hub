import { z } from "zod";
import { page, Tag, textUpTo, Timestamp } from "./common";

export const IdentifierType = z.enum(["phone", "email", "social", "website"]);
export const IdentifierInput = z.strictObject({
  type: IdentifierType,
  value: textUpTo(512)
    .regex(/\S/)
    .refine((value) => !/\p{Cc}/u.test(value)),
});
export const PublicStatus = z.enum([
  "UNKNOWN",
  "PENDING_REVIEW",
  "HIGH_RISK",
  "UNDER_APPEAL",
]);

const lookupFields = {
  message: z.string().min(1),
  appeal_available: z.boolean(),
  links: z.strictObject({
    how_it_works: z.literal("/how-it-works"),
    appeal: z.literal("/appeal").optional(),
  }),
};
const highRisk = {
  status: z.literal(PublicStatus.enum.HIGH_RISK),
  report_count: z.int().nonnegative(),
  tags: z.array(Tag),
  last_flagged_at: Timestamp,
};

export const LookupResponse = z.discriminatedUnion("status", [
  z.strictObject({
    ...lookupFields,
    status: z.literal(PublicStatus.enum.UNKNOWN),
  }),
  z.strictObject({
    ...lookupFields,
    status: z.literal(PublicStatus.enum.PENDING_REVIEW),
  }),
  z.strictObject({
    ...lookupFields,
    status: z.literal(PublicStatus.enum.UNDER_APPEAL),
  }),
  z.strictObject({ ...lookupFields, ...highRisk }),
]);

export const MaskedIdentifier = z
  .string()
  .regex(
    /^(?:\+265 *\*{3,}[0-9]{2}|\*\*\*@[\w.-]+|(?:facebook|instagram|tiktok|whatsapp|x):\*\*\*|\*\*\*)$/,
  );

export const Flag = z.strictObject({
  ...highRisk,
  type: IdentifierType,
  masked_identifier: MaskedIdentifier,
});
export const FlagPage = page(Flag);

function decimalDigit(char: string) {
  if (!/^\p{Nd}$/u.test(char)) return undefined;
  // Unicode decimal digits occupy contiguous groups of ten, including adjacent sets.
  const code = char.codePointAt(0)!;
  let start = code;
  while (/\p{Nd}/u.test(String.fromCodePoint(start - 1))) start--;
  return (code - start) % 10;
}

function phone(value: string) {
  let compact = "";
  const groups: number[] = [];
  for (const char of value) {
    const digit = decimalDigit(char);
    if (digit !== undefined) compact += digit;
    else if (char === "+" && !compact && !groups.length) compact += char;
    else if (char === "(") groups.push(compact.length);
    else if (char === ")") {
      if (!groups.length || groups.pop() === compact.length) return;
    } else if (char !== " " && char !== "-") return;
  }
  if (groups.length) return;
  const digits = /^(?:\+265|00265|0)(\d{9})$/.exec(compact)?.[1];
  if (!digits || digits.startsWith("900")) return;
  if (!digits.startsWith("000000") && !/^[789]/.test(digits)) return;
  return "+265" + digits;
}

function host(domain: string) {
  const name = domain.replace(/\.$/, "");
  const labels = name.split(".");
  const suffix = labels.at(-1);
  if (!suffix || suffix.length < 2 || !/[a-z]/i.test(suffix)) return;
  if (
    name.length > 253 ||
    labels.length < 2 ||
    !labels.every((label) =>
      /^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$/i.test(label),
    )
  )
    return;
  return name.toLowerCase();
}

function email(value: string) {
  if (value.length > 254) return;
  const [local, domain, extra] = value.split("@");
  if (!local || !domain || extra !== undefined) return;
  if (
    !/^[a-z0-9.!#$%&'*+/=?^_\x60{|}~-]{1,64}$/i.test(local) ||
    /^\.|\.$|\.\./.test(local)
  )
    return;
  const name = host(domain);
  return name ? local.toLowerCase() + "@" + name : undefined;
}

function social(value: string) {
  const match =
    /^(facebook|instagram|tiktok|whatsapp|x):@?([a-z0-9._]{1,64})$/i.exec(
      value,
    );
  if (!match || !match[2] || !/[a-z0-9]/i.test(match[2])) return;
  const platform = match[1]!.toLowerCase();
  if (platform === "whatsapp" && /^\d+$/.test(match[2])) return;
  return platform + ":" + match[2].toLowerCase();
}

function website(value: string) {
  if (/[\p{White_Space}\\]/u.test(value)) return;
  // URL would silently convert non-ASCII hostnames to Punycode and accept credentials.
  const authority = /^https?:\/\//i.test(value)
    ? value.slice(value.indexOf("//") + 2).split(/[/?#]/, 1)[0]!
    : value;
  const [domain, port, extra] = authority.split(":");
  if (!domain || extra !== undefined) return;
  if (port !== undefined && (!/^\d+$/.test(port) || +port < 1 || +port > 65535))
    return;
  return host(domain);
}

const normalize = { phone, email, social, website };

export const NormalizedIdentifier = IdentifierInput.transform(
  ({ type, value }, ctx) => {
    const canonical = normalize[type](
      value.replace(/^\p{White_Space}+|\p{White_Space}+$/gu, ""),
    );
    if (!canonical) {
      ctx.addIssue({
        code: "custom",
        path: ["value"],
        message: "invalid_" + type,
      });
      return z.NEVER;
    }
    return { type, value: canonical };
  },
);
