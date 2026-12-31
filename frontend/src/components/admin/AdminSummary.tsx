"use client";

import { useQuery } from "@tanstack/react-query";
import { Button } from "@/components/ui/Actions";
import { apiRequest } from "@/lib/api/client";
import { ApiError } from "@/lib/api/errors";
import { adminCopy, pages } from "@/lib/copy";
import { queryKeys } from "@/lib/query/keys";
import { Analytics } from "@/lib/schemas/moderation";
import { AdminError, AdminWaiting, useAdminRetry } from "./AdminFeedback";
import { BarList } from "./BarList";
import { measures, SummaryCards } from "./SummaryCards";
import { TrendTable } from "./TrendTable";

export function AdminSummary() {
  const query = useQuery({
    queryKey: queryKeys.adminSummary,
    queryFn: ({ signal }) =>
      apiRequest("/admin/analytics/summary", Analytics, { signal }),
    gcTime: 0,
  });
  const wait = useAdminRetry(query.error);
  if (query.isPending) return <AdminWaiting />;
  if (query.isError || !query.data) {
    return (
      <section className="grid gap-3">
        <AdminError failure={query.error} wait={wait} />
        {!(
          query.error instanceof ApiError && query.error.code === "forbidden"
        ) && (
          <Button disabled={wait > 0} onClick={() => void query.refetch()}>
            {pages.retry}
          </Button>
        )}
      </section>
    );
  }
  const summary = query.data;
  return (
    <section className="grid gap-4">
      <h2>{adminCopy.totals}</h2>
      <SummaryCards summary={summary} />
      {measures.every((measure) => summary[measure] === 0) ? (
        <p>{adminCopy.emptySummary}</p>
      ) : (
        <BarList summary={summary} />
      )}
      <TrendTable summary={summary} />
    </section>
  );
}
