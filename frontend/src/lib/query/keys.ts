import type { Id } from "@/lib/api/types";

type TagKind = "scam" | "review";
type AuditFilters = {
  action?: "insert" | "update" | "delete";
  target_type?:
    | "users"
    | "identifiers"
    | "identifier_claims"
    | "reports"
    | "merchants"
    | "merchant_verifications"
    | "appeals"
    | "reviews"
    | "evidence_files";
  actor_id?: Id;
};

export const queryKeys = {
  tags: (kind?: TagKind) => ["tags", kind] as const,
  brands: ["brands"],
  feed: () => ["feed", {}] as const,
  session: ["session"],
  reportsMine: ["reports", "mine"],
  appealsMine: ["appeals", "mine"],
  merchantsMine: ["merchants", "mine"],
  merchant: (slug: string) => ["merchants", slug] as const,
  reviews: (slug: string) => ["reviews", slug] as const,
  moderationCounts: ["moderation", "counts"],
  adminSummary: ["admin", "summary"],
  adminAudit: ({ action, target_type, actor_id }: AuditFilters = {}) =>
    ["admin", "audit", { action, target_type, actor_id }] as const,
} as const;
