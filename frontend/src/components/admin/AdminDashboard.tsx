"use client";

import Link from "next/link";
import { useState } from "react";
import { adminCopy, pages } from "@/lib/copy";
import { AdminSummary } from "./AdminSummary";
import { RoleChangeForm } from "./RoleChangeForm";
import { useAdminSessionEnded } from "./adminSession";

export function AdminDashboard() {
  const ended = useAdminSessionEnded();
  const [revision, setRevision] = useState(0);
  if (ended)
    return (
      <Link prefetch={false} href="/login?returnTo=%2Fadmin">
        {pages.login.title}
      </Link>
    );
  return (
    <div className="grid gap-4">
      <AdminSummary key={revision} />
      <Link prefetch={false} href="/admin/audit">
        {adminCopy.auditLink}
      </Link>
      <RoleChangeForm onChanged={() => setRevision((value) => value + 1)} />
    </div>
  );
}
