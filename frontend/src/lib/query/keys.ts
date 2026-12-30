import { z } from "zod";
import { PageQuery, TagKind } from "@/lib/schemas/common";
import { Slug } from "@/lib/schemas/merchant";

const auditFilters = z.object({
  action: z.enum(["insert", "update", "delete"]).optional(),
  target_type: z
    .enum([
      "users",
      "identifiers",
      "identifier_claims",
      "reports",
      "merchants",
      "merchant_verifications",
      "appeals",
      "reviews",
      "evidence_files",
    ])
    .optional(),
});

const feedFilters = PageQuery.pick({ limit: true });

export const queryKeys = {
  tags: (kind?: z.input<typeof TagKind>) =>
    ["tags", TagKind.optional().parse(kind)] as const,
  brands: ["brands"],
  feed: (filters: z.input<typeof feedFilters> = {}) =>
    ["feed", feedFilters.parse(filters)] as const,
  session: ["session"],
  reportsMine: ["reports", "mine"],
  appealsMine: ["appeals", "mine"],
  merchantsMine: ["merchants", "mine"],
  merchant: (slug: string) =>
    slug === "mine"
      ? (["merchants", "public", slug] as const)
      : (["merchants", Slug.parse(slug)] as const),
  reviews: (slug: string) => ["reviews", Slug.parse(slug)] as const,
  moderationCounts: ["moderation", "counts"],
  adminSummary: ["admin", "summary"],
  adminAudit: (
    filters: z.input<typeof auditFilters> & { actor_id?: never } = {},
  ) => {
    if ("actor_id" in filters)
      throw new Error("Actor filters are not cache keys");
    return ["admin", "audit", auditFilters.parse(filters)] as const;
  },
} as const;
