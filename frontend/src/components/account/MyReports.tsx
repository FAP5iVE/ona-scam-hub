"use client";

import {
  type InfiniteData,
  useInfiniteQuery,
  useMutation,
  useQueryClient,
} from "@tanstack/react-query";
import Link from "next/link";
import { useEffect, useState } from "react";
import { z } from "zod";
import { MaskedValue } from "@/components/status/MaskedValue";
import { Button, LoadMore } from "@/components/ui/Actions";
import { Alert, Badge } from "@/components/ui/Feedback";
import { apiRequest, sessionEndedEvent } from "@/lib/api/client";
import { accountReportsCopy, copy, pages } from "@/lib/copy";
import { queryKeys } from "@/lib/query/keys";
import { ReportPage } from "@/lib/schemas/report";

type Reports = InfiniteData<z.infer<typeof ReportPage>, string | null>;

export function MyReports() {
  const cache = useQueryClient();
  const [confirmation, setConfirmation] = useState<string | null>(null);
  const [sessionEnded, setSessionEnded] = useState(false);
  useEffect(() => {
    const endSession = () => setSessionEnded(true);
    window.addEventListener(sessionEndedEvent, endSession);
    return () => window.removeEventListener(sessionEndedEvent, endSession);
  }, []);
  const reports = useInfiniteQuery({
    queryKey: queryKeys.reportsMine,
    enabled: !sessionEnded,
    initialPageParam: null as string | null,
    queryFn: ({ pageParam, signal }) =>
      apiRequest(
        "/reports/mine" +
          (pageParam
            ? "?" + new URLSearchParams({ cursor: pageParam }).toString()
            : ""),
        ReportPage,
        { signal },
      ),
    getNextPageParam: (page, _, __, seen) =>
      page.next_cursor && !seen.includes(page.next_cursor)
        ? page.next_cursor
        : undefined,
  });
  const retract = useMutation({
    mutationFn: (id: string) =>
      apiRequest("/reports/" + id + "/retract", z.undefined(), {
        method: "POST",
      }),
    onMutate: async (id) => {
      await cache.cancelQueries({ queryKey: queryKeys.reportsMine });
      const before = cache.getQueryData<Reports>(queryKeys.reportsMine);
      const optimistic = cache.setQueryData<Reports>(
        queryKeys.reportsMine,
        (cached) =>
          cached && {
            ...cached,
            pages: cached.pages.map((page) => ({
              ...page,
              items: page.items.map((report) =>
                report.id === id
                  ? { ...report, status: "retracted" as const }
                  : report,
              ),
            })),
          },
      );
      return { before, optimistic };
    },
    onError: (_failure, _id, context) => {
      // The session may have ended while the retraction was in flight.
      if (
        context?.before &&
        cache.getQueryData(queryKeys.reportsMine) === context.optimistic
      ) {
        cache.setQueryData(queryKeys.reportsMine, context.before);
      }
    },
    onSettled: () => {
      setConfirmation(null);
      if (cache.getQueryData(queryKeys.reportsMine)) {
        void cache.invalidateQueries({ queryKey: queryKeys.reportsMine });
      }
    },
  });

  if (sessionEnded)
    return (
      <Link className="text-link underline" href="/login?returnTo=%2Faccount">
        {pages.login.title}
      </Link>
    );
  if (reports.isPending)
    return <p role="status">{accountReportsCopy.loading}</p>;
  if (!reports.data)
    return (
      <div className="grid gap-4">
        <Alert error>{copy.error}</Alert>
        <Button onClick={() => void reports.refetch()}>{pages.retry}</Button>
      </div>
    );
  const items = reports.data.pages.flatMap((page) => page.items);
  return (
    <div className="grid gap-4">
      {retract.isError && <Alert error>{accountReportsCopy.failed}</Alert>}
      {reports.isFetchNextPageError && <Alert error>{copy.error}</Alert>}
      {items.length === 0 ? (
        <p>{accountReportsCopy.empty}</p>
      ) : (
        <ul>
          {items.map((report) => (
            <li
              key={report.id}
              className="grid gap-2 border-t border-border py-3"
            >
              <MaskedValue masked={report.masked_identifier} />
              <Badge>{accountReportsCopy.states[report.status]}</Badge>
              {confirmation === report.id && !retract.isPending ? (
                <div className="grid gap-2">
                  <p>{accountReportsCopy.confirm}</p>
                  <Button onClick={() => retract.mutate(report.id)}>
                    {accountReportsCopy.retract}
                  </Button>
                  <Button onClick={() => setConfirmation(null)}>
                    {accountReportsCopy.cancel}
                  </Button>
                </div>
              ) : (
                (report.status === "open" || report.status === "accepted") && (
                  <Button
                    disabled={retract.isPending}
                    onClick={() => {
                      retract.reset();
                      setConfirmation(report.id);
                    }}
                  >
                    {accountReportsCopy.retract}
                  </Button>
                )
              )}
            </li>
          ))}
        </ul>
      )}
      {(items.length > 0 || reports.hasNextPage) && (
        <LoadMore
          state={
            reports.isFetchingNextPage
              ? "loading"
              : reports.hasNextPage
                ? "ready"
                : "end"
          }
          onLoad={() => void reports.fetchNextPage({ cancelRefetch: false })}
        />
      )}
    </div>
  );
}
