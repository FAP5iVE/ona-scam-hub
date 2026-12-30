import type { z } from "zod";
import type { Role } from "@/lib/schemas/auth";

type AccountRole = z.infer<typeof Role>;

const requiredRoles: Readonly<Record<string, readonly AccountRole[]>> = {
  "/account": ["reporter", "merchant"],
  "/report": ["reporter", "merchant"],
  "/merchant/onboard": ["merchant"],
  "/merchant/dashboard": ["merchant"],
  "/merchant/verification": ["merchant"],
  "/mod": ["moderator", "admin"],
  "/admin": ["admin"],
  "/admin/audit": ["admin"],
};

export function rolesFor(path: string) {
  const normalized = path !== "/" ? path.replace(/\/$/, "") : path;
  return Object.hasOwn(requiredRoles, normalized)
    ? requiredRoles[normalized]
    : undefined;
}

export function returnPath(value: unknown, role: AccountRole) {
  return typeof value === "string" && rolesFor(value)?.includes(role)
    ? value
    : undefined;
}

export function homeFor(role: AccountRole) {
  return {
    reporter: "/account",
    merchant: "/merchant/dashboard",
    moderator: "/mod",
    admin: "/admin",
  }[role];
}
