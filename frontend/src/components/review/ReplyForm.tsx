"use client";

import { type FormEvent, useEffect, useRef, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { z } from "zod";
import { Button } from "@/components/ui/Actions";
import { Alert } from "@/components/ui/Feedback";
import { FormField, Textarea } from "@/components/ui/Fields";
import { apiRequest } from "@/lib/api/client";
import { lookup, reviewCopy } from "@/lib/copy";
import { queryKeys } from "@/lib/query/keys";
import { ReviewReply } from "@/lib/schemas/review";
import { ReviewFailure } from "./ReviewFeedback";
import { useMerchantRequest } from "@/components/merchant/MerchantFeedback";

export function ReplyForm({
  slug,
  id,
  onCancel,
  onSent,
}: {
  slug: string;
  id: string;
  onCancel: () => void;
  onSent: () => void;
}) {
  const [text, setText] = useState("");
  const [attempt, setAttempt] = useState(0);
  const request = useMerchantRequest();
  const summary = useRef<HTMLDivElement>(null);
  const cache = useQueryClient();
  const valid = ReviewReply.safeParse({ text: text.trim() });
  const length = Array.from(text).length;
  useEffect(() => {
    document.getElementById("merchant-review-reply-" + id)?.focus();
  }, [id]);
  useEffect(() => {
    if (attempt) summary.current?.focus();
  }, [attempt]);
  useEffect(() => {
    if (request.failure) summary.current?.focus();
  }, [request.failure]);
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!valid.success || length > 280) {
      setAttempt((n) => n + 1);
      request.clearFailure();
      return;
    }
    setAttempt(0);
    void request.run(
      (signal) =>
        apiRequest("/reviews/" + id + "/reply", z.undefined(), {
          method: "POST",
          body: valid.data,
          signal,
        }),
      () => {
        setText("");
        void cache.invalidateQueries({ queryKey: queryKeys.reviews(slug) });
        onSent();
      },
    );
  }
  return (
    <form className="grid gap-3" noValidate onSubmit={submit}>
      {attempt > 0 && (!valid.success || length > 280) && (
        <Alert error ref={summary}>
          {reviewCopy.replyError}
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
      <FormField
        id={"merchant-review-reply-" + id}
        label={reviewCopy.replyLabel}
        hint={reviewCopy.replyHint}
        error={
          (attempt > 0 && !valid.success) || length > 280
            ? reviewCopy.replyError
            : undefined
        }
      >
        {(attributes) => (
          <Textarea
            {...attributes}
            value={text}
            disabled={request.pending}
            onChange={(event) => {
              setText(event.target.value);
              request.clearFailure();
            }}
          />
        )}
      </FormField>
      <p className="text-secondary">{reviewCopy.count(length)}</p>
      <Button
        type="submit"
        pending={request.pending}
        disabled={request.seconds > 0}
      >
        {reviewCopy.sendReply}
      </Button>
      <button
        type="button"
        disabled={request.pending}
        className="min-h-target justify-self-start text-link underline disabled:text-muted"
        onClick={onCancel}
      >
        {reviewCopy.cancelReply}
      </button>
    </form>
  );
}
