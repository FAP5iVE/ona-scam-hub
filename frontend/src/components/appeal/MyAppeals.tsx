"use client";

import {
  useInfiniteQuery,
  useMutation,
  useQueryClient,
} from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { z } from "zod";
import { MaskedValue } from "@/components/status/MaskedValue";
import { LoadMore } from "@/components/ui/Actions";
import { Alert, Badge } from "@/components/ui/Feedback";
import { apiRequest, sessionEndedEvent } from "@/lib/api/client";
import { ApiError } from "@/lib/api/errors";
import { appealCopy, copy, pages } from "@/lib/copy";
import { queryKeys } from "@/lib/query/keys";
import { AppealPage } from "@/lib/schemas/appeal";

function safeRequestId(error: unknown) {
  return error instanceof ApiError &&
    /^[a-zA-Z0-9_-]{1,80}$/.test(error.requestId)
    ? { requestId: error.requestId }
    : {};
}

export function MyAppeals() {
  const cache = useQueryClient();
  const [ended, setEnded] = useState(false);
  const [confirm, setConfirm] = useState<string | null>(null);
  const errorRef = useRef<HTMLDivElement>(null);
  const confirmRef = useRef<HTMLButtonElement>(null);
  const heading = useRef<HTMLHeadingElement>(null);
  const restoreId = useRef<string | null>(null);
  useEffect(() => {
    const end = () => {
      setEnded(true);
      setConfirm(null);
    };
    window.addEventListener(sessionEndedEvent, end);
    return () => window.removeEventListener(sessionEndedEvent, end);
  }, []);
  const appeals = useInfiniteQuery({
    queryKey: queryKeys.appealsMine,
    enabled: !ended,
    initialPageParam: null as string | null,
    queryFn: ({ pageParam, signal }) =>
      apiRequest(
        "/appeals/mine" +
          (pageParam
            ? "?" + new URLSearchParams({ cursor: pageParam }).toString()
            : ""),
        AppealPage,
        { signal },
      ),
    getNextPageParam: (page, _, __, seen) =>
      page.next_cursor && !seen.includes(page.next_cursor)
        ? page.next_cursor
        : undefined,
  });
  const withdraw = useMutation({
    mutationFn: (id: string) =>
      apiRequest("/appeals/" + id + "/withdraw", z.undefined(), {
        method: "POST",
      }),
    onSuccess: () => {
      setConfirm(null);
      heading.current?.focus();
      void cache.invalidateQueries({ queryKey: queryKeys.appealsMine });
    },
  });
  useEffect(() => {
    if (appeals.isError || withdraw.isError) errorRef.current?.focus();
  }, [appeals.isError, withdraw.isError]);
  useEffect(() => {
    if (confirm) confirmRef.current?.focus();
    else if (restoreId.current) {
      document.getElementById("withdraw-" + restoreId.current)?.focus();
      restoreId.current = null;
    }
  }, [confirm]);
  if (ended) return null;
  return (
    <section className="grid gap-3 border-t border-rule pt-4">
      <h2 ref={heading} tabIndex={-1}>
        {appealCopy.history}
      </h2>
      {appeals.isPending && <p role="status">{appealCopy.loading}</p>}
      {appeals.isError && (
        <>
          <Alert error ref={errorRef} {...safeRequestId(appeals.error)}>
            {copy.error}
          </Alert>
          <button
            type="button"
            className="min-h-target text-link underline justify-self-start"
            onClick={() => void appeals.refetch()}
          >
            {pages.retry}
          </button>
        </>
      )}
      {withdraw.isError && (
        <Alert error ref={errorRef} {...safeRequestId(withdraw.error)}>
          {copy.error}
        </Alert>
      )}
      {appeals.data && (
        <>
          {appeals.data.pages.flatMap((page) => page.items).length === 0 && (
            <p>{appealCopy.empty}</p>
          )}
          <ul className="grid">
            {appeals.data.pages
              .flatMap((page) => page.items)
              .map((appeal) => (
                <li
                  key={appeal.id}
                  className="grid gap-2 border-t border-border py-3"
                >
                  <MaskedValue masked={appeal.masked_identifier} />
                  <div>
                    <Badge>{appealCopy.states[appeal.status]}</Badge>
                  </div>
                  {appeal.status === "open" &&
                    (confirm === appeal.id ? (
                      <>
                        <p>{appealCopy.confirm}</p>
                        <button
                          type="button"
                          ref={confirmRef}
                          disabled={withdraw.isPending}
                          className="min-h-target text-link underline justify-self-start"
                          onClick={() => withdraw.mutate(appeal.id)}
                        >
                          {appealCopy.withdraw}
                        </button>
                        <button
                          className="min-h-target text-link underline justify-self-start"
                          onClick={() => {
                            restoreId.current = appeal.id;
                            setConfirm(null);
                          }}
                          disabled={withdraw.isPending}
                        >
                          {appealCopy.cancel}
                        </button>
                      </>
                    ) : (
                      <button
                        className="min-h-target text-link underline justify-self-start"
                        id={"withdraw-" + appeal.id}
                        onClick={() => setConfirm(appeal.id)}
                      >
                        {appealCopy.withdraw}
                      </button>
                    ))}
                </li>
              ))}
          </ul>
          {appeals.hasNextPage && (
            <LoadMore
              state={appeals.isFetchingNextPage ? "loading" : "ready"}
              onLoad={() => void appeals.fetchNextPage()}
            />
          )}
        </>
      )}
    </section>
  );
}
