"use client";

import { type FormEvent, useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/Actions";
import { Alert } from "@/components/ui/Feedback";
import { FormField, Textarea } from "@/components/ui/Fields";
import { apiRequest } from "@/lib/api/client";
import { lookup, merchantCopy } from "@/lib/copy";
import { Pending } from "@/lib/schemas/common";
import { Note } from "@/lib/schemas/moderation";
import { MerchantFailure, useMerchantRequest } from "./MerchantFeedback";

export function VerificationForm({ onSubmitted }: { onSubmitted: () => void }) {
  const [note, setNote] = useState("");
  const [invalid, setInvalid] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const request = useMerchantRequest();
  const summary = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (attempt) summary.current?.focus();
  }, [attempt]);
  useEffect(() => {
    if (request.failure) summary.current?.focus();
  }, [request.failure]);

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const parsed = Note.safeParse({ note: note.trim() });
    setInvalid(!parsed.success);
    setAttempt((count) => (parsed.success ? 0 : count + 1));
    if (!parsed.success) {
      request.clearFailure();
      return;
    }
    void request.run(
      (signal) =>
        apiRequest("/merchants/me/verification", Pending, {
          method: "POST",
          body: parsed.data,
          signal,
        }),
      () => {
        setNote("");
        onSubmitted();
      },
    );
  }

  return (
    <form className="grid gap-3" noValidate onSubmit={submit}>
      {invalid && attempt > 0 && (
        <Alert error ref={summary}>
          {merchantCopy.verificationNoteError}
        </Alert>
      )}
      {request.failure != null && (
        <MerchantFailure
          failure={request.failure}
          seconds={request.seconds}
          ref={summary}
        />
      )}
      {request.failure == null && request.seconds > 0 && (
        <p>{lookup.retryIn(request.seconds)}</p>
      )}
      <FormField
        id="merchant-verification-note"
        label={merchantCopy.verificationNote}
        hint={merchantCopy.verificationHint}
        error={invalid ? merchantCopy.verificationNoteError : undefined}
      >
        {(attributes) => (
          <Textarea
            {...attributes}
            required
            maxLength={1000}
            value={note}
            disabled={request.pending}
            onBlur={() =>
              setInvalid(!Note.safeParse({ note: note.trim() }).success)
            }
            onChange={(event) => {
              setNote(event.target.value);
              setInvalid(false);
              setAttempt(0);
              request.clearFailure();
            }}
          />
        )}
      </FormField>
      <Button
        type="submit"
        pending={request.pending}
        disabled={request.seconds > 0}
      >
        {merchantCopy.submitVerification}
      </Button>
    </form>
  );
}
