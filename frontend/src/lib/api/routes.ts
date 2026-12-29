import { Id } from "@/lib/schemas/common";
import { Slug } from "@/lib/schemas/merchant";

// Token exchange belongs to /api/auth. Evidence downloads are disabled.
const operations = new Set([
  "GET /health",
  "GET /ready",
  "POST /lookup",
  "GET /tags",
  "GET /brands",
  "GET /feed/recent-flags",
  "POST /reports",
  "GET /reports/mine",
  "POST /reports/{id}/retract",
  "GET /auth/me",
  "POST /auth/otp/request",
  "POST /auth/otp/verify",
  "GET /mod/queue/counts",
  "POST /mod/queue/claim",
  "POST /mod/queue/release",
  "POST /mod/reports/{id}/decision",
  "POST /mod/identifiers/{id}/lock",
  "POST /mod/identifiers/{id}/unlock",
  "POST /appeals/start",
  "POST /appeals",
  "GET /appeals/mine",
  "POST /appeals/{id}/withdraw",
  "POST /mod/appeals/{id}/decision",
  "POST /merchants",
  "GET /merchants/me",
  "PATCH /merchants/me",
  "POST /merchants/me/phone/otp/request",
  "POST /merchants/me/phone/otp/verify",
  "GET /merchants/{slug}",
  "POST /merchants/me/verification",
  "POST /mod/merchant-verifications/{id}/decision",
  "POST /merchants/{slug}/reviews",
  "GET /merchants/{slug}/reviews",
  "POST /reviews/{id}/reply",
  "POST /mod/reviews/{id}/decision",
  "GET /admin/analytics/summary",
  "GET /admin/audit",
  "POST /admin/users/{id}/role",
]);

const page = ["cursor", "limit"];
const filters = new Map([
  ["/tags", ["kind"]],
  ["/feed/recent-flags", page],
  ["/reports/mine", page],
  ["/appeals/mine", page],
  ["/merchants/{slug}/reviews", page],
  ["/admin/audit", [...page, "action", "target_type", "actor_id"]],
]);

export function approvedRoute(
  method: string,
  path: string,
  query: URLSearchParams,
) {
  if (!/^\/[a-z0-9/-]+$/.test(path)) return false;
  const segments = path.split("/");
  if (segments[1] === "merchants" && segments[2] && segments[2] !== "me") {
    if (!Slug.safeParse(segments[2]).success) return false;
    segments[2] = "{slug}";
  } else {
    const index = segments.findIndex((part) => /^[0-9]+$/.test(part));
    if (index !== -1) {
      if (!Id.safeParse(segments[index]).success) return false;
      segments[index] = "{id}";
    }
  }
  const template = segments.join("/");
  if (!operations.has(method + " " + template)) return false;
  const allowed = method === "GET" ? filters.get(template) : undefined;
  for (const key of query.keys()) {
    if (!allowed?.includes(key) || query.getAll(key).length !== 1) return false;
  }
  return true;
}
