"use client";

import Link from "next/link";
import { type FormEvent, useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/Actions";
import { Spinner } from "@/components/ui/Feedback";
import { FormField, Input } from "@/components/ui/Fields";
import { apiRequest } from "@/lib/api/client";
import { ApiError } from "@/lib/api/errors";
import { authCopy, copy, pages } from "@/lib/copy";
import { OtpVerify, Phone, User } from "@/lib/schemas/auth";
import { Accepted } from "@/lib/schemas/common";

export function VerifyPhoneForm() {
  const [pending, setPending] = useState<"request" | "verify" | null>(null);
  const [requestError, setRequestError] = useState("");
  const [verifyError, setVerifyError] = useState("");
  const [codeError, setCodeError] = useState(false);
  const [sent, setSent] = useState(false);
  const [verified, setVerified] = useState(false);
  const [retryAt, setRetryAt] = useState(0);
  const [seconds, setSeconds] = useState(0);
  const [phoneInput, setPhoneInput] = useState("");
  const [codeInput, setCodeInput] = useState("");
  const requestSummary = useRef<HTMLParagraphElement>(null);
  const verifySummary = useRef<HTMLParagraphElement>(null);
  const codeField = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (requestError) requestSummary.current?.focus();
  }, [requestError]);

  useEffect(() => {
    if (verifyError) verifySummary.current?.focus();
  }, [verifyError]);

  useEffect(() => {
    if (!retryAt) return;
    const timer = window.setInterval(() => {
      const remaining = Math.max(0, Math.ceil((retryAt - Date.now()) / 1000));
      setSeconds(remaining);
      if (!remaining) window.clearInterval(timer);
    }, 250);
    return () => window.clearInterval(timer);
  }, [retryAt]);

  function cooldown(wait: number) {
    setSeconds(wait);
    setRetryAt(Date.now() + wait * 1000);
  }

  async function request(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pending || seconds) return;
    const phone = Phone.safeParse({ phone: phoneInput.trim() });
    if (!phone.success) {
      setRequestError(authCopy.phoneInvalid);
      return;
    }
    setPending("request");
    setRequestError("");
    try {
      await apiRequest("/auth/otp/request", Accepted, {
        method: "POST",
        body: phone.data,
      });
      setSent(true);
      setVerifyError("");
      cooldown(30);
    } catch (error) {
      setRequestError(authCopy.requestFailed);
      if (error instanceof ApiError && error.retryAfterSeconds !== undefined)
        cooldown(error.retryAfterSeconds);
    } finally {
      setPending(null);
    }
  }

  async function verify(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pending) return;
    const code = OtpVerify.safeParse({ code: codeInput });
    setCodeError(!code.success);
    if (!code.success) {
      codeField.current?.focus();
      return;
    }
    setPending("verify");
    setVerifyError("");
    try {
      const user = await apiRequest("/auth/otp/verify", User, {
        method: "POST",
        body: code.data,
      });
      if (!user.phone_verified)
        throw new Error("Phone verification incomplete");
      setCodeInput("");
      setPhoneInput("");
      setVerified(true);
    } catch (error) {
      const kind = error instanceof ApiError ? error.code : null;
      setVerifyError(
        kind === "otp_wrong" || kind === "otp_expired" || kind === "otp_locked"
          ? authCopy[kind]
          : copy.error,
      );
    } finally {
      setPending(null);
    }
  }

  return (
    <section className="grid max-w-lg gap-4">
      <h1>{pages.verifyPhone.title}</h1>
      {verified ? (
        <>
          <p role="status">{authCopy.verified}</p>
          <Link className="text-link underline" href="/account">
            {pages.account.title}
          </Link>
        </>
      ) : (
        <>
          <p>{pages.verifyPhone.note}</p>
          <form className="grid gap-4" onSubmit={request}>
            <FormField id="verify-phone" label={authCopy.phone}>
              {(attributes) => (
                <Input
                  {...attributes}
                  name="phone"
                  type="tel"
                  autoComplete="tel"
                  value={phoneInput}
                  onChange={(event) => setPhoneInput(event.target.value)}
                  required
                />
              )}
            </FormField>
            <button
              className="inline-flex min-h-target items-center justify-self-start text-link underline disabled:text-muted"
              type="submit"
              disabled={seconds > 0 || pending !== null}
              aria-busy={pending === "request"}
              aria-label={sent ? authCopy.resend : authCopy.request}
              aria-describedby={seconds > 0 ? "resend-wait" : undefined}
            >
              {pending === "request" ? (
                <Spinner />
              ) : sent ? (
                authCopy.resend
              ) : (
                authCopy.request
              )}
            </button>
            {seconds > 0 && (
              <p id="resend-wait" className="text-muted">
                {authCopy.retryIn(seconds)}
              </p>
            )}
            {requestError && (
              <p
                ref={requestSummary}
                role="alert"
                tabIndex={-1}
                className="text-risk"
              >
                {requestError}
              </p>
            )}
            {sent && <p role="status">{authCopy.sent}</p>}
          </form>
          <form className="grid gap-4" onSubmit={verify}>
            <FormField
              id="verify-code"
              label={authCopy.code}
              error={codeError ? authCopy.codeInvalid : undefined}
            >
              {(attributes) => (
                <Input
                  {...attributes}
                  ref={codeField}
                  name="code"
                  inputMode="numeric"
                  autoComplete="one-time-code"
                  maxLength={6}
                  value={codeInput}
                  onChange={(event) => setCodeInput(event.target.value)}
                  required
                />
              )}
            </FormField>
            <Button
              type="submit"
              pending={pending === "verify"}
              disabled={pending === "request"}
              aria-label={authCopy.verify}
            >
              {authCopy.verify}
            </Button>
            {verifyError && (
              <p
                ref={verifySummary}
                role="alert"
                tabIndex={-1}
                className="text-risk"
              >
                {verifyError}
              </p>
            )}
          </form>
        </>
      )}
    </section>
  );
}
