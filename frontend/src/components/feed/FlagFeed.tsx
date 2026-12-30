"use client";

import { useInfiniteQuery } from "@tanstack/react-query";
import { MaskedValue } from "@/components/status/MaskedValue";
import { TagChip } from "@/components/status/TagChip";
import { LoadMore } from "@/components/ui/Actions";
import { apiRequest } from "@/lib/api/client";
import { ApiError } from "@/lib/api/errors";
import { copy, feedCopy } from "@/lib/copy";
import { queryKeys } from "@/lib/query/keys";
import { type FeedPage, FeedResponse } from "./schema";
import { FeedError } from "./FeedError";

const flaggedDate = new Intl.DateTimeFormat("en-GB", {
  day: "numeric",
  month: "short",
  year: "numeric",
  timeZone: "Africa/Blantyre",
});
const path = "/feed/recent-flags";

export function FlagFeed({ initialPage }: { initialPage: FeedPage }) {
  const feed = useInfiniteQuery({
    queryKey: queryKeys.feed(),
    queryFn: ({ pageParam, signal }) => {
      const query =
        pageParam === null
          ? ""
          : "?" + new URLSearchParams({ cursor: pageParam });
      return apiRequest(path + query, FeedResponse, { signal });
    },
    initialPageParam: null as string | null,
    initialData: { pages: [initialPage], pageParams: [null] },
    getNextPageParam: (last, _, __, loadedCursors) =>
      last.next_cursor === null || loadedCursors.includes(last.next_cursor)
        ? undefined
        : last.next_cursor,
    refetchOnMount: false,
    refetchOnReconnect: false,
    gcTime: 0,
  });
  const cursorInvalid =
    feed.error instanceof ApiError && feed.error.code === "invalid_cursor";
  const empty = feed.data.pages.every((page) => page.items.length === 0);
  return (
    <div className="space-y-4">
      {empty ? (
        <p>{feedCopy.empty}</p>
      ) : (
        <ul>
          {feed.data.pages.flatMap((page, pageIndex) =>
            page.items.map((flag, flagIndex) => (
              <li
                key={`${pageIndex}-${flagIndex}`}
                className="space-y-1 border-t border-border py-3"
              >
                <p className="font-semibold">
                  <MaskedValue masked={flag.masked_identifier} />
                </p>
                <p className="text-secondary text-muted">
                  {copy.lastFlagged}{" "}
                  <time dateTime={flag.last_flagged_at}>
                    {flaggedDate.format(new Date(flag.last_flagged_at))}
                  </time>
                </p>
                {flag.tags.length > 0 && (
                  <ul className="flex flex-wrap gap-2">
                    {flag.tags.map((tag) => (
                      <li key={tag.id}>
                        <TagChip tag={tag} />
                      </li>
                    ))}
                  </ul>
                )}
              </li>
            )),
          )}
        </ul>
      )}
      {feed.isFetchNextPageError && (
        <FeedError
          code={feed.error instanceof ApiError ? feed.error.code : undefined}
          requestId={
            feed.error instanceof ApiError ? feed.error.requestId : undefined
          }
        />
      )}
      {cursorInvalid ? (
        <a href="/feed">{feedCopy.restart}</a>
      ) : (
        (!empty || feed.hasNextPage) && (
          <LoadMore
            state={
              feed.isFetchingNextPage
                ? "loading"
                : feed.hasNextPage
                  ? "ready"
                  : "end"
            }
            onLoad={() => void feed.fetchNextPage({ cancelRefetch: false })}
          />
        )
      )}
    </div>
  );
}
