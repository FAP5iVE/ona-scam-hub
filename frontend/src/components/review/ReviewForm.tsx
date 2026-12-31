"use client";

import { useRouter } from "next/navigation";
import { useState, useRef, useEffect, type FormEvent } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { TagPicker } from "@/components/report/TagPicker";
import { Button } from "@/components/ui/Actions";
import { Alert, Skeleton, Spinner } from "@/components/ui/Feedback";
import { FormField, Textarea } from "@/components/ui/Fields";
import { apiRequest, sessionEndedEvent } from "@/lib/api/client";
import { lookup, pages, reviewCopy } from "@/lib/copy";
import { queryKeys } from "@/lib/query/keys";
import { TagList } from "@/lib/schemas/common";
import { Review, ReviewCreate } from "@/lib/schemas/review";
import { ReviewFailure } from "./ReviewFeedback";
import { useMerchantRequest } from "@/components/merchant/MerchantFeedback";

export function ReviewForm({ slug }: { slug: string }) {
  const [ended, setEnded] = useState(false);
  useEffect(() => {
    const end = () => setEnded(true);
    window.addEventListener(sessionEndedEvent, end);
    return () => window.removeEventListener(sessionEndedEvent, end);
  }, []);
  return ended ? null : <ReviewComposer slug={slug} />;
}

function ReviewComposer({ slug }: { slug: string }) {
  const [rating, setRating] = useState(0);
  const [selected, setSelected] = useState<string[]>([]);
  const [comment, setComment] = useState("");
  const [attempt, setAttempt] = useState(0);
  const [received, setReceived] = useState<boolean | null>(null);
  const request = useMerchantRequest();
  const summary = useRef<HTMLDivElement>(null);
  const receipt = useRef<HTMLDivElement>(null);
  const cache = useQueryClient();
  const router = useRouter();
  const tagsQuery = useQuery({
    queryKey: queryKeys.tags("review"),
    queryFn: ({ signal }) =>
      apiRequest("/tags?kind=review", TagList, { signal }),
  });
  const tags =
    tagsQuery.data?.items.filter((tag) => tag.kind === "review") ?? [];
  const body = ReviewCreate.safeParse({
    rating,
    tag_ids: selected,
    ...(comment.trim() ? { comment: comment.trim() } : {}),
  });
  const ratingInvalid = rating < 1 || rating > 5;
  const tagsInvalid =
    !selected.length ||
    selected.some((id) => !tags.some((tag) => tag.id === id));
  const length = Array.from(comment).length;
  const commentInvalid = length > 280;
  useEffect(() => {
    if (attempt) summary.current?.focus();
  }, [attempt]);
  useEffect(() => {
    if (request.failure) summary.current?.focus();
  }, [request.failure]);
  useEffect(() => {
    if (received !== null) receipt.current?.focus();
  }, [received]);
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!body.success || tagsInvalid || commentInvalid) {
      setAttempt((count) => count + 1);
      request.clearFailure();
      return;
    }
    setAttempt(0);
    void request.run(
      (signal) =>
        apiRequest("/merchants/" + slug + "/reviews", Review, {
          method: "POST",
          body: body.data,
          signal,
        }),
      () => {
        setReceived(Boolean(body.data.comment));
        setComment("");
        setSelected([]);
        setRating(0);
        void cache.invalidateQueries({ queryKey: queryKeys.reviews(slug) });
        router.refresh();
      },
    );
  }
  if (received !== null)
    return (
      <Alert ref={receipt}>
        <p>{reviewCopy.received}</p>
        {received && <p>{reviewCopy.pendingComment}</p>}
      </Alert>
    );
  return (
    <section className="grid gap-3 border-t border-border pt-4">
      <h2>{reviewCopy.heading}</h2>
      {tagsQuery.isPending ? (
        <div aria-busy="true">
          <Spinner />
          <Skeleton />
        </div>
      ) : tagsQuery.isError ? (
        <>
          <Alert error>{reviewCopy.tagsError}</Alert>
          <Button onClick={() => void tagsQuery.refetch()}>
            {pages.retry}
          </Button>
        </>
      ) : !tags.length ? (
        <p>{reviewCopy.tagsEmpty}</p>
      ) : (
        <form noValidate onSubmit={submit} className="grid gap-3">
          {attempt > 0 && (ratingInvalid || tagsInvalid || commentInvalid) && (
            <Alert error ref={summary}>
              {reviewCopy.invalid}
            </Alert>
          )}
          {request.failure != null && (
            <ReviewFailure
              failure={request.failure}
              seconds={request.seconds}
              ref={summary}
            />
          )}
          {request.failure == null && request.seconds > 0 && (
            <p>{lookup.retryIn(request.seconds)}</p>
          )}
          <fieldset
            className="grid gap-1"
            disabled={request.pending}
            aria-describedby={
              attempt > 0 && ratingInvalid ? "merchant-rating-error" : undefined
            }
          >
            <legend className="font-semibold">{reviewCopy.rating}</legend>
            {[1, 2, 3, 4, 5].map((value) => (
              <label
                key={value}
                className="flex min-h-target items-center gap-2"
              >
                <input
                  type="radio"
                  name="merchant-rating"
                  value={value}
                  checked={rating === value}
                  onChange={() => {
                    setRating(value);
                    request.clearFailure();
                  }}
                />
                {reviewCopy.ratingOption(value)}
              </label>
            ))}
            {attempt > 0 && ratingInvalid && (
              <p id="merchant-rating-error" className="text-risk">
                {reviewCopy.ratingError}
              </p>
            )}
          </fieldset>
          <TagPicker
            disabled={request.pending}
            tags={tags}
            selected={selected}
            legend={reviewCopy.tags}
            errorId="merchant-review-tags-error"
            onChange={(ids) => {
              if (!request.pending) setSelected(ids);
              request.clearFailure();
            }}
            {...(attempt > 0 && tagsInvalid
              ? { error: reviewCopy.tagError }
              : {})}
          />
          <FormField
            id="merchant-review-comment"
            label={reviewCopy.comment}
            hint={reviewCopy.commentHint}
            error={commentInvalid ? reviewCopy.commentError : undefined}
          >
            {(attributes) => (
              <Textarea
                {...attributes}
                aria-describedby={[
                  attributes["aria-describedby"],
                  "merchant-review-counter",
                ]
                  .filter(Boolean)
                  .join(" ")}
                value={comment}
                disabled={request.pending}
                onChange={(event) => {
                  setComment(event.target.value);
                  request.clearFailure();
                }}
              />
            )}
          </FormField>
          <p id="merchant-review-counter" className="text-secondary">
            {reviewCopy.count(length)}
          </p>
          <Button
            type="submit"
            pending={request.pending}
            disabled={request.seconds > 0}
          >
            {reviewCopy.send}
          </Button>
        </form>
      )}
    </section>
  );
}
