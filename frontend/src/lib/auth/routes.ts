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

export function knownReturnPath(value: unknown): value is string {
  return (
    typeof value === "string" &&
    (Boolean(rolesFor(value)) || value === "/appeal")
  );
}

export function returnPath(value: unknown, role: AccountRole) {
  return knownReturnPath(value) &&
    (rolesFor(value)?.includes(role) ||
      (value === "/appeal" && (role === "reporter" || role === "merchant")))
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
