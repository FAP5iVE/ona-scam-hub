"use client";

import { useQueryClient } from "@tanstack/react-query";
import { type FormEvent, useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/Actions";
import { Alert } from "@/components/ui/Feedback";
import { FormField, Input, Textarea } from "@/components/ui/Fields";
import { apiRequest, sessionEndedEvent } from "@/lib/api/client";
import { ApiError } from "@/lib/api/errors";
import { appealCopy, authCopy, copy, lookup, reportCopy } from "@/lib/copy";
import { queryKeys } from "@/lib/query/keys";
import { Appeal, AppealCreate } from "@/lib/schemas/appeal";
import { OtpVerify } from "@/lib/schemas/auth";
import { Accepted } from "@/lib/schemas/common";
import { NormalizedIdentifier } from "@/lib/schemas/identifier";

export function AppealForm() {
  const cache = useQueryClient();
  const [step, setStep] = useState<"start" | "code" | "reason" | "submitted">(
    "start",
  );
  const [phone, setPhone] = useState("");
  const [code, setCode] = useState("");
  const [reason, setReason] = useState("");
  const [error, setError] = useState("");
  const [attempt, setAttempt] = useState(0);
  const [fieldError, setFieldError] = useState<string>();
  const [requestId, setRequestId] = useState<string>();
  const [retry, setRetry] = useState(0);
  const [pending, setPending] = useState(false);
  const [ended, setEnded] = useState(false);
  const active = useRef(true);
  const alert = useRef<HTMLDivElement>(null);
  const field = useRef<HTMLInputElement>(null);
  const reasonField = useRef<HTMLTextAreaElement>(null);
  const receipt = useRef<HTMLDivElement>(null);
  const previousStep = useRef(step);
  useEffect(() => {
    active.current = true;
    const end = () => {
      active.current = false;
      setPhone("");
      setCode("");
      setReason("");
      setEnded(true);
    };
    window.addEventListener(sessionEndedEvent, end);
    return () => {
      active.current = false;
      window.removeEventListener(sessionEndedEvent, end);
    };
  }, []);
  useEffect(() => {
    if (error) alert.current?.focus();
    else if (previousStep.current !== step) {
      if (step === "reason") reasonField.current?.focus();
      else if (step === "submitted") receipt.current?.focus();
      else field.current?.focus();
    }
    previousStep.current = step;
  }, [error, step, attempt]);
  useEffect(() => {
    if (!retry) return;
    const timer = window.setTimeout(
      () => setRetry((seconds) => Math.max(0, seconds - 1)),
      1000,
    );
    return () => window.clearTimeout(timer);
  }, [retry]);

  function reset() {
    setPhone("");
    setCode("");
    setReason("");
    setError("");
    setFieldError(undefined);
    setRequestId(undefined);
    setStep("start");
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pending || retry || ended) return;
    setAttempt((previous) => previous + 1);
    setError("");
    setFieldError(undefined);
    setRequestId(undefined);
    const identifier = NormalizedIdentifier.safeParse({
      type: "phone",
      value: phone,
    });
    if (!identifier.success) {
      setFieldError(lookup.phone.error);
      setError(lookup.invalid);
      return;
    }
    if (step === "code") {
      if (!OtpVerify.safeParse({ code }).success) {
        setFieldError(authCopy.codeInvalid);
        setError(lookup.invalid);
        return;
      }
      setStep("reason");
      return;
    }
    setPending(true);
    try {
      if (step === "start") {
        await apiRequest("/appeals/start", Accepted, {
          method: "POST",
          body: { identifier: identifier.data },
        });
        if (active.current) setStep("code");
      } else if (step === "reason") {
        const appeal = AppealCreate.safeParse({
          identifier: identifier.data,
          code,
          reason,
        });
        if (!appeal.success) {
          setFieldError(appealCopy.reasonError);
          setError(lookup.invalid);
          return;
        }
        await apiRequest("/appeals", Appeal, {
          method: "POST",
          body: appeal.data,
        });
        if (!active.current) return;
        reset();
        setStep("submitted");
        void cache.invalidateQueries({ queryKey: queryKeys.appealsMine });
      }
    } catch (failure) {
      if (!active.current) return;
      const kind = failure instanceof ApiError ? failure.code : null;
      if (
        failure instanceof ApiError &&
        /^[a-zA-Z0-9_-]{1,80}$/.test(failure.requestId)
      )
        setRequestId(failure.requestId);
      if (kind && Object.hasOwn(appealCopy.errors, kind)) {
        setError(appealCopy.errors[kind as keyof typeof appealCopy.errors]);
        if (
          kind === "otp_wrong" ||
          kind === "otp_expired" ||
          kind === "otp_locked"
        ) {
          setCode("");
          setStep(kind === "otp_wrong" ? "code" : "start");
        }
      } else {
        setError(copy.error);
      }
      if (
        failure instanceof ApiError &&
        failure.retryAfterSeconds !== undefined
      )
        setRetry(failure.retryAfterSeconds);
    } finally {
      if (active.current) setPending(false);
    }
  }

  if (ended) return null;
  if (step === "submitted")
    return (
      <div className="grid gap-3">
        <Alert ref={receipt}>{appealCopy.submitted}</Alert>
        <Button onClick={reset}>{appealCopy.restart}</Button>
      </div>
    );

  return (
    <form className="grid gap-4" onSubmit={submit} noValidate>
      {step === "start" && (
        <FormField
          id="appeal-phone"
          label={lookup.phone.label}
          hint={lookup.phone.hint}
          error={fieldError}
        >
          {(attributes) => (
            <Input
              {...attributes}
              ref={field}
              type="tel"
              autoComplete="tel"
              value={phone}
              onChange={(event) => setPhone(event.target.value)}
              disabled={pending}
              required
            />
          )}
        </FormField>
      )}
      {step === "code" && (
        <>
          <p role="status">{appealCopy.sent}</p>
          <FormField
            id="appeal-code"
            label={appealCopy.code}
            error={fieldError}
          >
            {(attributes) => (
              <Input
                {...attributes}
                ref={field}
                inputMode="numeric"
                autoComplete="one-time-code"
                value={code}
                maxLength={6}
                onChange={(event) => setCode(event.target.value)}
                required
              />
            )}
          </FormField>
        </>
      )}
      {step === "reason" && (
        <FormField
          id="appeal-reason"
          label={appealCopy.reason}
          hint={appealCopy.reasonHint}
          error={fieldError}
        >
          {(attributes) => (
            <Textarea
              {...attributes}
              ref={reasonField}
              value={reason}
              disabled={pending}
              onChange={(event) => setReason(event.target.value)}
              required
            />
          )}
        </FormField>
      )}
      {step === "reason" && (
        <p className="text-secondary text-muted">
          {reportCopy.count(Array.from(reason).length)}
        </p>
      )}
      {error && (
        <Alert error ref={alert} {...(requestId ? { requestId } : {})}>
          {error}
        </Alert>
      )}
      {retry > 0 && <p aria-live="off">{lookup.retryIn(retry)}</p>}
      <Button type="submit" pending={pending} disabled={retry > 0}>
        {step === "start"
          ? appealCopy.request
          : step === "code"
            ? appealCopy.next
            : appealCopy.submit}
      </Button>
      {step !== "start" && (
        <button
          type="button"
          disabled={pending}
          className="min-h-target text-link underline justify-self-start"
          onClick={reset}
        >
          {appealCopy.changePhone}
        </button>
      )}
    </form>
  );
}
