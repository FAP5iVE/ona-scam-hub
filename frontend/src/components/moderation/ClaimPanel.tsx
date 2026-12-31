"use client";

import { type FormEvent, useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/Actions";
import { Alert } from "@/components/ui/Feedback";
import { FormField, Textarea } from "@/components/ui/Fields";
import type { QueueClaim, Decision as DecisionBody } from "@/lib/api/types";
import { moderationCopy, reportCopy } from "@/lib/copy";
import { Decision } from "@/lib/schemas/moderation";
import { CaseDetails } from "./CaseDetails";

const expiryFormat = new Intl.DateTimeFormat("en-GB", {
  timeZone: "Africa/Blantyre",
  hour: "2-digit",
  minute: "2-digit",
  day: "numeric",
  month: "short",
});

export function ClaimPanel({
  claim,
  busy,
  onDecision,
  onRelease,
}: {
  claim: QueueClaim;
  busy: boolean;
  onDecision: (decision: DecisionBody) => void;
  onRelease: () => void;
}) {
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => heading.current?.focus(), []);
  return (
    <section className="grid gap-4 rounded-control border border-border p-4">
      <h2 tabIndex={-1} ref={heading}>
        {moderationCopy.cases[claim.kind]}
      </h2>
      <p className="wrap-anywhere">{claim.summary}</p>
      <CaseDetails details={claim.details} />
      <p className="text-secondary text-muted">
        {moderationCopy.expiry}{" "}
        <time dateTime={claim.claim_expires_at}>
          {expiryFormat.format(new Date(claim.claim_expires_at))}
        </time>
      </p>
      <DecisionForm
        busy={busy}
        onDecision={onDecision}
        claimToken={claim.claim_token}
      />
      <button
        type="button"
        disabled={busy}
        className="min-h-target text-link underline justify-self-start"
        onClick={onRelease}
      >
        {moderationCopy.release}
      </button>
    </section>
  );
}

function DecisionForm({
  claimToken,
  busy,
  onDecision,
}: {
  claimToken: string;
  busy: boolean;
  onDecision: (body: DecisionBody) => void;
}) {
  const [decision, setDecision] = useState<"accept" | "reject" | "">("");
  const [note, setNote] = useState("");
  const [invalid, setInvalid] = useState(false);
  const decisionInvalid = invalid && !decision;
  const noteInvalid =
    invalid && (!note.trim() || Array.from(note).length > 1000);
  const error = useRef<HTMLDivElement>(null);
  function submit(event: FormEvent) {
    event.preventDefault();
    const parsed = Decision.safeParse({
      decision,
      note,
      claim_token: claimToken,
    });
    setInvalid(!parsed.success);
    if (!parsed.success) {
      requestAnimationFrame(() => error.current?.focus());
      return;
    }
    if (!busy) onDecision(parsed.data);
  }
  return (
    <form className="grid gap-3" onSubmit={submit} noValidate>
      <fieldset
        className="grid gap-2"
        disabled={busy}
        aria-describedby={decisionInvalid ? "decision-choice-error" : undefined}
      >
        <legend className="font-semibold">{moderationCopy.decision}</legend>
        {(["accept", "reject"] as const).map((choice) => (
          <label key={choice} className="flex min-h-target items-center gap-2">
            <input
              type="radio"
              name="moderation-decision"
              value={choice}
              checked={decision === choice}
              onChange={() => setDecision(choice)}
              required
              aria-describedby={
                decisionInvalid ? "decision-choice-error" : undefined
              }
            />
            {moderationCopy[choice]}
          </label>
        ))}
        {decisionInvalid && (
          <p id="decision-choice-error" className="text-secondary text-risk">
            {moderationCopy.decisionError}
          </p>
        )}
      </fieldset>
      <FormField
        id="decision-note"
        label={moderationCopy.note}
        hint={moderationCopy.noteHint}
        error={noteInvalid ? moderationCopy.noteError : undefined}
      >
        {(attributes) => (
          <Textarea
            {...attributes}
            value={note}
            disabled={busy}
            onChange={(event) => setNote(event.target.value)}
            required
          />
        )}
      </FormField>
      <p className="text-secondary text-muted">
        {reportCopy.count(Array.from(note).length)}
      </p>
      {invalid && (
        <Alert error ref={error}>
          {moderationCopy.invalid}
        </Alert>
      )}
      <Button type="submit" pending={busy}>
        {moderationCopy.save}
      </Button>
    </form>
  );
}
