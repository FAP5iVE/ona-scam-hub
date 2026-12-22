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
