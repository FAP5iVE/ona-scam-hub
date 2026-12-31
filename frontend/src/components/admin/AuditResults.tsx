"use client";

import { useInfiniteQuery, useQueryClient } from "@tanstack/react-query";
import { useCallback, useEffect, useRef, useState } from "react";
import { Button, LoadMore } from "@/components/ui/Actions";
import { apiRequest } from "@/lib/api/client";
import { ApiError } from "@/lib/api/errors";
import type { AuditPage as Page } from "@/lib/api/types";
import { adminCopy, copy, pages } from "@/lib/copy";
import { queryKeys } from "@/lib/query/keys";
import { AuditPage } from "@/lib/schemas/moderation";
import { AdminError, AdminWaiting, useAdminRetry } from "./AdminFeedback";
import { AuditTable } from "./AuditTable";

export type AuditFilters = {
  action?: keyof typeof adminCopy.actions;
  target_type?: keyof typeof adminCopy.targets;
};
export type ActorFilters = AuditFilters & { actor_id: string };

function fetchAudit(
  filters: AuditFilters | ActorFilters,
  cursor: string | null,
  signal: AbortSignal,
) {
  const query = new URLSearchParams();
  if (filters.action) query.set("action", filters.action);
  if (filters.target_type) query.set("target_type", filters.target_type);
  if ("actor_id" in filters) query.set("actor_id", filters.actor_id);
  if (cursor) query.set("cursor", cursor);
  const suffix = query.toString();
  return apiRequest("/admin/audit" + (suffix ? "?" + suffix : ""), AuditPage, {
    signal,
  });
}

type ResultsProps = {
  loaded: Page[];
  loading: boolean;
  failure: unknown;
  next: string | null;
  onMore: () => void;
  onRestart: () => void;
};

function Results({
  loaded,
  loading,
  failure,
  next,
  onMore,
  onRestart,
}: ResultsProps) {
  const wait = useAdminRetry(failure);
  const code = failure instanceof ApiError ? failure.code : null;
  const denied = code === "forbidden" || code === "auth_invalid";
  const events = Array.from(
    new Map(
      loaded.flatMap((page) => page.items).map((entry) => [entry.id, entry]),
    ).values(),
  );
  return (
    <section className="grid min-w-0 gap-3">
      {failure != null && <AdminError failure={failure} wait={wait} />}
      {denied ? null : loaded.length ? (
        <>
          {events.length ? (
            <AuditTable events={events} />
          ) : (
            <p>{adminCopy.noAudit}</p>
          )}
          {code === "invalid_cursor" ? (
            <Button onClick={onRestart}>{pages.retry}</Button>
          ) : next && wait > 0 ? (
            <button
              type="button"
              className="min-h-target justify-self-start text-muted underline"
              disabled
            >
              {copy.more}
            </button>
          ) : (
            (events.length > 0 || next) && (
              <LoadMore
                state={loading ? "loading" : next ? "ready" : "end"}
                onLoad={onMore}
              />
            )
          )}
        </>
      ) : loading ? (
        <AdminWaiting />
      ) : failure != null ? (
        <Button disabled={wait > 0} onClick={onRestart}>
          {pages.retry}
        </Button>
      ) : null}
    </section>
  );
}

export function AuditQueryResults({ filters }: { filters: AuditFilters }) {
  const cache = useQueryClient();
  const key = queryKeys.adminAudit(filters);
  const query = useInfiniteQuery({
    queryKey: key,
    queryFn: ({ pageParam, signal }) => fetchAudit(filters, pageParam, signal),
    initialPageParam: null as string | null,
    getNextPageParam: (page, _, __, used) =>
      page.next_cursor && !used.includes(page.next_cursor)
        ? page.next_cursor
        : undefined,
    gcTime: 0,
  });
  return (
    <Results
      loaded={query.data?.pages ?? []}
      loading={query.isFetching}
      failure={query.error}
      next={query.hasNextPage ? query.data!.pages.at(-1)!.next_cursor : null}
      onMore={() => void query.fetchNextPage({ cancelRefetch: false })}
      onRestart={() => void cache.resetQueries({ queryKey: key, exact: true })}
    />
  );
}

export function ActorAuditResults({ filters }: { filters: ActorFilters }) {
  // The actor filter is contract metadata, but it must never enter a query key.
  const [loaded, setLoaded] = useState<Page[]>([]);
  const [used, setUsed] = useState<string[]>([]);
  const [loading, setLoading] = useState(true);
  const [failure, setFailure] = useState<unknown>(null);
  const running = useRef<AbortController | null>(null);
  const load = useCallback(
    async (cursor: string | null) => {
      if (running.current) return;
      const controller = new AbortController();
      running.current = controller;
      setLoading(true);
      setFailure(null);
      if (cursor === null) {
        setLoaded([]);
        setUsed([]);
      }
      try {
        const page = await fetchAudit(filters, cursor, controller.signal);
        if (!controller.signal.aborted) {
          setLoaded((prior) => (cursor ? [...prior, page] : [page]));
          if (cursor) setUsed((prior) => [...prior, cursor]);
        }
      } catch (error) {
        if (!controller.signal.aborted) setFailure(error);
      } finally {
        if (running.current === controller) {
          running.current = null;
          setLoading(false);
        }
      }
    },
    [filters],
  );
  useEffect(() => {
    // Defer initial state changes to the next task and cancel on unmount.
    const start = window.setTimeout(() => void load(null), 0);
    return () => {
      window.clearTimeout(start);
      running.current?.abort();
      running.current = null;
    };
  }, [load]);
  const cursor = loaded.at(-1)?.next_cursor ?? null;
  const next = cursor && !used.includes(cursor) ? cursor : null;
  return (
    <Results
      loaded={loaded}
      loading={loading}
      failure={failure}
      next={next}
      onMore={() => {
        if (next) void load(next);
      }}
      onRestart={() => void load(null)}
    />
  );
}
