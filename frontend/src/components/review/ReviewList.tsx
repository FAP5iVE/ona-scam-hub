"use client";

import { useInfiniteQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { TagChip } from "@/components/status/TagChip";
import { LoadMore } from "@/components/ui/Actions";
import { Alert, Skeleton, Spinner } from "@/components/ui/Feedback";
import { apiRequest, sessionEndedEvent } from "@/lib/api/client";
import { ApiError } from "@/lib/api/errors";
import type { ReviewPage as Page } from "@/lib/api/types";
import {
  copy,
  lookup,
  merchantPublicCopy,
  publicCopy,
  reviewCopy,
} from "@/lib/copy";
import { queryKeys } from "@/lib/query/keys";
import { ReviewPage } from "@/lib/schemas/review";
import { ReplyForm } from "./ReplyForm";

const timestamp = new Intl.DateTimeFormat("en-GB", {
  day: "numeric",
  month: "short",
  year: "numeric",
  timeZone: "Africa/Blantyre",
});

export function ReviewList({
  slug,
  initialPage,
  canReply = false,
}: {
  slug: string;
  initialPage?: Page;
  canReply?: boolean;
}) {
  const [sessionEnded, setSessionEnded] = useState(false);
  const [replying, setReplying] = useState<string | null>(null);
  const [sent, setSent] = useState<string[]>([]);
  useEffect(() => {
    const end = () => {
      setSessionEnded(true);
      setReplying(null);
      setSent([]);
    };
    window.addEventListener(sessionEndedEvent, end);
    return () => window.removeEventListener(sessionEndedEvent, end);
  }, []);
  const query = useInfiniteQuery({
    queryKey: queryKeys.reviews(slug),
    queryFn: ({ pageParam, signal }) =>
      apiRequest(
        "/merchants/" +
          slug +
          "/reviews" +
          (pageParam ? "?" + new URLSearchParams({ cursor: pageParam }) : ""),
        ReviewPage,
        { signal },
      ),
    initialPageParam: null as string | null,
    ...(initialPage
      ? { initialData: { pages: [initialPage], pageParams: [null] } }
      : {}),
    getNextPageParam: (page, _, __, cursors) =>
      page.next_cursor && !cursors.includes(page.next_cursor)
        ? page.next_cursor
        : undefined,
    refetchOnMount: false,
    refetchOnReconnect: false,
    gcTime: 0,
  });
  const failure = query.error instanceof ApiError ? query.error : undefined;
  const rate = failure?.retryAfterSeconds ?? 0;
  const [countdown, setCountdown] = useState<{
    failure: unknown;
    seconds: number;
  }>({ failure: null, seconds: 0 });
  useEffect(() => {
    if (!rate) return;
    const until = Date.now() + rate * 1000;
    const timer = window.setInterval(() => {
      const seconds = Math.max(0, Math.ceil((until - Date.now()) / 1000));
      setCountdown({ failure, seconds });
      if (!seconds) window.clearInterval(timer);
    }, 250);
    return () => window.clearInterval(timer);
  }, [failure, rate]);
  const wait = countdown.failure === failure ? countdown.seconds : rate;
  const reviews = Array.from(
    new Map(
      query.data?.pages
        .flatMap((page) => page.items)
        .map((review) => [review.id, review]),
    ).values(),
  );
  const requestId =
    failure && /^[\w-]{1,64}$/.test(failure.requestId)
      ? failure.requestId
      : undefined;
  return (
    <section className="grid gap-3">
      <h2>{merchantPublicCopy.reviews}</h2>
      {query.isPending && (
        <div aria-busy="true">
          <Spinner />
          <Skeleton />
        </div>
      )}
      {query.isError && (
        <Alert error {...(requestId ? { requestId } : {})}>
          <p>
            {failure?.code === "rate_limited"
              ? publicCopy.rate_limit
              : merchantPublicCopy.reviewError}
          </p>
          {wait > 0 && <p>{lookup.retryIn(wait)}</p>}
        </Alert>
      )}
      {query.data && (
        <>
          {!reviews.length && <p>{merchantPublicCopy.noReviews}</p>}
          {reviews.length > 0 && (
            <ul>
              {reviews.map((review) => (
                <li
                  key={review.id}
                  className="grid gap-2 border-t border-border py-3"
                >
                  <p className="font-semibold">
                    {merchantPublicCopy.rating}:{" "}
                    {merchantPublicCopy.ratingValue(String(review.rating))}
                  </p>
                  <time
                    className="text-secondary text-muted"
                    dateTime={review.created_at}
                  >
                    {timestamp.format(new Date(review.created_at))}
                  </time>
                  <ul className="flex flex-wrap gap-2">
                    {review.tags.map((tag) => (
                      <li key={tag.id}>
                        <TagChip tag={tag} />
                      </li>
                    ))}
                  </ul>
                  {review.comment && (
                    <p className="wrap-anywhere">{review.comment}</p>
                  )}
                  {review.reply && (
                    <div className="grid gap-1 border-l-2 border-border pl-3">
                      <p className="font-semibold">
                        {merchantPublicCopy.reviewReply}
                      </p>
                      <p className="wrap-anywhere">{review.reply}</p>
                    </div>
                  )}
                  {canReply &&
                    !sessionEnded &&
                    !review.reply &&
                    (sent.includes(review.id) ? (
                      <Alert
                        ref={(node) => {
                          node?.focus();
                        }}
                      >
                        {reviewCopy.replySent}
                      </Alert>
                    ) : replying === review.id ? (
                      <ReplyForm
                        slug={slug}
                        id={review.id}
                        onCancel={() => {
                          setReplying(null);
                          window.requestAnimationFrame(() =>
                            document
                              .getElementById("reply-" + review.id)
                              ?.focus(),
                          );
                        }}
                        onSent={() => {
                          setSent((prior) => [...prior, review.id]);
                          setReplying(null);
                        }}
                      />
                    ) : replying === null ? (
                      <button
                        type="button"
                        id={"reply-" + review.id}
                        className="min-h-target justify-self-start text-link underline"
                        onClick={() => setReplying(review.id)}
                      >
                        {reviewCopy.reply}
                      </button>
                    ) : null)}
                </li>
              ))}
            </ul>
          )}
        </>
      )}
      {failure?.code === "invalid_cursor" || (!query.data && query.isError) ? (
        <button
          type="button"
          disabled={wait > 0}
          className="min-h-target justify-self-start text-link underline disabled:text-muted"
          onClick={() => window.location.reload()}
        >
          {merchantPublicCopy.restartReviews}
        </button>
      ) : query.hasNextPage && wait > 0 ? (
        <button
          type="button"
          disabled
          className="min-h-target justify-self-start text-muted underline"
        >
          {copy.more}
        </button>
      ) : (
        (reviews.length > 0 || query.hasNextPage) && (
          <LoadMore
            state={
              query.isFetchingNextPage
                ? "loading"
                : query.hasNextPage
                  ? "ready"
                  : "end"
            }
            onLoad={() => void query.fetchNextPage({ cancelRefetch: false })}
          />
        )
      )}
    </section>
  );
}
