import { z } from "zod";
import { textUpTo } from "./common";
import { PublicStatus } from "./identifier";

export const Slug = z
  .string()
  .min(3)
  .max(48)
  .regex(/^[a-z0-9]+(?:-[a-z0-9]+)*$/)
  .refine((slug) => slug !== "me");
export const SlugPath = z.strictObject({ slug: Slug });
export const MerchantCreate = SlugPath.extend({
  name: textUpTo(120).regex(/\S/),
  description: textUpTo(500).optional(),
});
export const MerchantUpdate = MerchantCreate.partial().refine((patch) =>
  Object.values(patch).some((value) => value !== undefined),
);
const MerchantProfile = MerchantCreate.extend({
  badge: z.enum(["none", "phone_verified", "business_verified", "trusted"]),
  phone_status: PublicStatus.optional(),
});

export const MerchantSelf = MerchantProfile.extend({
  verification_status: z.enum([
    "unverified",
    "pending",
    "accepted",
    "rejected",
  ]),
});

export const RatingSummary = z
  .strictObject({
    review_count: z.number().int().nonnegative(),
    average_rating: z.number().min(1).max(5).nullable(),
  })
  .refine(
    (summary) =>
      (summary.review_count === 0) === (summary.average_rating === null),
  );

export const Merchant = MerchantProfile.extend({
  rating_summary: RatingSummary,
});
